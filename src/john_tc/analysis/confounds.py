"""RQ2 — does textual instability track CONFOUNDS rather than 'section'?

A section can look more variable for mundane reasons, so control for the ordinary drivers of
variation before reading anything into it:

  coverage       - how many witnesses attest the verse (sampling)
  verse_length   - longer verses have more opportunities to vary
  n_lectionaries - lectionary/liturgical transmission (frequently-read text)
  synoptic       - verses with Synoptic parallels invite harmonisation

Then ask whether a 'section' indicator (Prologue / Farewell / ch21 appendix vs body) adds
anything beyond the confounds. Unit of analysis = verse.

Inference under dependence: adjacent verses in one gospel share scribes, coverage patches and
discourse structure, so HC3 (heteroskedasticity-robust) errors assume away real dependence and
overstate precision (Cameron & Miller 2015). Primary = chapter-CLUSTER-robust covariance; a
restricted wild cluster bootstrap (Cameron, Gelbach & Miller 2008) backs the focal terms that
span several clusters. A dummy carried by a single chapter (prologue, ch21 appendix) has a
computable cluster-robust t (the between-cluster contrast) but it leans on one treated cluster
and the wild bootstrap is degenerate for it (MacKinnon & Webb) — those terms are excluded from
the bootstrap and read with the single-cluster caveat; the HC3 p-value travels beside them as
the labelled independence-assuming bound.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config


def _section(chapter: int, verse: int) -> str:
    if chapter == 1 and verse <= 18:
        return "prologue"
    if 13 <= chapter <= 17:
        return "farewell"
    if chapter == 21:
        return "appendix"
    return "body"


def _is_synoptic(chapter: int, verse: int) -> bool:
    # Pericope list lives in config.yaml (synoptic_ranges; Aland, Synopsis Quattuor Evangeliorum).
    return any(c == chapter and a <= verse <= b
               for c, a, b in load_config()["synoptic_ranges"])


def _verse_word_counts() -> dict[str, int]:
    """Verse length in tokens from the MorphGNT lemma text (the same committed source the
    stylometry control corpus uses). The previous proxy — the end offset of the last variation
    unit — equals verse length only when a variant reaches the verse's final word and is
    mechanically correlated with the unit count it is regressed beside."""
    from john_tc.analysis.stylometry import load_book
    df = load_book("Jn")
    cnt = df.groupby(["chapter", "verse"]).size()
    return {f"B04K{c}V{v}": int(n) for (c, v), n in cnt.items()}


def build_verse_table(db_path: Path | None = None) -> pd.DataFrame:
    from john_tc.metrics.instability import verse_metrics

    cfg = load_config()
    db_path = db_path or cfg.path("collation_db")
    con = duckdb.connect(str(db_path), read_only=True)
    words = _verse_word_counts()
    nlect = con.execute("""SELECT u.verse_id, count(DISTINCT a.base_ga) AS n_lectionaries
        FROM units u JOIN readings r ON r.app_id=u.app_id
        JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
        WHERE u.app_type='main' AND a.base_ga LIKE 'L%' AND r.reading_type IS DISTINCT FROM 'lac'
        GROUP BY 1""").df()
    fam = con.execute("""SELECT verse_id, avg(family_instability) AS family_instability,
                                avg(CAST(between_family_split AS DOUBLE)) AS between_family_split,
                                count(*) AS n_units_fam
                         FROM metrics_unit_family GROUP BY 1""").df()
    # genealogical breadth per verse: between_family_split mechanically rises with how many
    # families are co-extant, so n_families must be a control (not just raw coverage).
    conf = con.execute("""
        WITH att AS (SELECT DISTINCT u.verse_id, a.base_ga FROM units u JOIN readings r ON r.app_id=u.app_id
            JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
            WHERE u.app_type='main' AND r.reading_type IS DISTINCT FROM 'lac')
        SELECT v.verse_id, count(DISTINCT coalesce(m.family,'other')) AS n_families
        FROM att v LEFT JOIN witness_metadata m ON m.base_ga=v.base_ga GROUP BY 1""").df()
    con.close()

    v = verse_metrics(db_path)[["chapter", "verse", "verse_id", "extant_base_ms"]]
    n_all = len(v)
    df = (v.merge(nlect, on="verse_id", how="left")
            .merge(fam, on="verse_id", how="left").merge(conf, on="verse_id", how="left"))
    df["n_lectionaries"] = df["n_lectionaries"].fillna(0)
    before = len(df)
    df = df.dropna(subset=["between_family_split"])
    df = df[df.verse_id.isin(words)].copy()
    df["verse_length"] = df.verse_id.map(words)      # tokens (MorphGNT), not last-unit offset
    df.attrs["n_excluded"] = before - len(df)        # verses without family metrics (no cluster data)
    df.attrs["n_all_verses"] = n_all
    df["coverage"] = df["extant_base_ms"]
    df["synoptic"] = df.apply(lambda r: int(_is_synoptic(r.chapter, r.verse)), axis=1)
    df["section"] = df.apply(lambda r: _section(r.chapter, r.verse), axis=1)
    return df


def _z(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std(ddof=0)


_CONTROLS = ["coverage_z", "verse_length_z", "n_lectionaries_z", "n_families_z"]


def _crve_t(X: np.ndarray, y: np.ndarray, codes: np.ndarray, focal_idx: int) -> float:
    """Cluster-robust t-statistic for one coefficient (score-by-cluster CRVE)."""
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    e = y - X @ beta
    G = int(codes.max()) + 1
    meat = np.zeros((X.shape[1], X.shape[1]))
    for c in range(G):
        m = codes == c
        if not m.any():
            continue
        s = X[m].T @ e[m]
        meat += np.outer(s, s)
    V = XtX_inv @ meat @ XtX_inv
    denom = float(np.sqrt(max(V[focal_idx, focal_idx], 1e-300)))
    return float(beta[focal_idx] / denom)


def wild_cluster_p(df: pd.DataFrame, formula: str, term: str, B: int, seed: int,
                   cluster_col: str = "chapter") -> float:
    """Restricted wild cluster bootstrap p-value for one coefficient (Cameron, Gelbach & Miller
    2008): Rademacher weights at the CLUSTER level perturb null-imposed residuals, so the null
    distribution preserves within-chapter dependence. Valid when the term varies across several
    clusters; a single-treated-cluster term is degenerate by construction and must not use this."""
    from patsy import dmatrices

    y, X = dmatrices(formula, df, return_type="dataframe")
    y = y.iloc[:, 0].to_numpy(dtype=float)
    Xn = X.to_numpy(dtype=float)
    codes, _ = pd.factorize(df[cluster_col])
    j = list(X.columns).index(term)
    Xr = np.delete(Xn, j, axis=1)
    br = np.linalg.pinv(Xr.T @ Xr) @ (Xr.T @ y)
    e = y - Xr @ br
    t_obs = _crve_t(Xn, y, codes, j)
    rng = np.random.default_rng(seed)
    G = int(codes.max()) + 1
    count = 0
    for _ in range(B):
        v = rng.choice([-1.0, 1.0], size=G)
        t_star = _crve_t(Xn, e * v[codes], codes, j)
        if abs(t_star) >= abs(t_obs):
            count += 1
    return (count + 1) / (B + 1)


def run(dv: str = "between_family_split", db_path: Path | None = None) -> dict:
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    from statsmodels.stats.multitest import multipletests
    from statsmodels.stats.outliers_influence import variance_inflation_factor

    cfg = load_config()
    df = build_verse_table(db_path).copy()
    for c in ["coverage", "verse_length", "n_lectionaries", "n_families"]:
        df[c + "_z"] = _z(df[c])
    ctrl = " + ".join(_CONTROLS)
    full_f = f"{dv} ~ {ctrl} + synoptic + C(section, Treatment('body'))"
    red_f = f"{dv} ~ {ctrl} + synoptic"
    # PRIMARY: chapter-cluster-robust covariance (dependence-aware; G=21 is few-cluster, so focal
    # terms also get the restricted wild cluster bootstrap). SECONDARY: HC3, kept as the labelled
    # independence-assuming bound (its p-values are smaller precisely where they assume too much).
    full_hc3 = smf.ols(full_f, data=df).fit(cov_type="HC3")
    full = smf.ols(full_f, data=df).fit(cov_type="cluster",
                                        cov_kwds={"groups": df["chapter"], "use_correction": True})
    red = smf.ols(red_f, data=df).fit(cov_type="cluster",
                                      cov_kwds={"groups": df["chapter"], "use_correction": True})

    coefs = full.params.drop("Intercept")
    p_cl = full.pvalues.drop("Intercept")
    p_hc3 = full_hc3.pvalues.drop("Intercept")
    fdr = multipletests(p_hc3.values, method="fdr_bh")[1]
    table = pd.DataFrame({"coef": coefs.values, "p_cluster": p_cl.values, "p_hc3": p_hc3.values,
                          "p_fdr": fdr}, index=coefs.index).round(4)
    # Does 'section' add signal beyond confounds? Wald test on the section dummies. TWO versions:
    # the CRVE Wald is UNRELIABLE here because the test is dominated by the prologue dummy, whose
    # cluster-robust variance collapses when the term is carried by a single cluster (the treated
    # cluster's own score contribution is zero by the first-order conditions) — so the reported
    # section test uses the HC3 covariance, labelled as independence-assuming. Per-term cluster
    # p-values for the multi-chapter terms (synoptic, farewell) remain the primary evidence.
    section_terms = [t for t in full.params.index if "section" in t]
    R = np.zeros((len(section_terms), len(full.params)))
    for i, t in enumerate(section_terms):
        R[i, full.params.index.get_loc(t)] = 1.0
    wald_cl = full.wald_test(R, use_f=False, scalar=True)
    wald_hc3 = full_hc3.wald_test(R, use_f=False, scalar=True)
    section_p = float(np.squeeze(wald_hc3.pvalue))

    # How many chapters carry each focal indicator? A dummy active in ONE chapter has no
    # between-cluster variation: cluster-level inference is unavailable for it by construction.
    treated = {t: int(df[term_mask(df, t)].chapter.nunique())
               for t in ["synoptic", *section_terms]}

    # restricted WCB p-values, focal terms only, and only where the term spans >= 3 chapters
    wcb = {}
    for t in ["synoptic", *section_terms]:
        if treated[t] >= 3:
            wcb[t] = wild_cluster_p(df, full_f, t, B=cfg["stats"]["wcb_bootstrap"],
                                    seed=cfg["seed"])
    # collinearity diagnostics (HC3 SEs inflate under collinearity; report VIFs)
    Xv = df[_CONTROLS + ["synoptic"]].assign(_const=1.0)
    vif = {c: round(float(variance_inflation_factor(Xv.values, i)), 2)
           for i, c in enumerate(Xv.columns) if c != "_const"}
    # functional-form sensitivity: the DV is a bounded proportion, so refit as a fractional
    # (quasi-binomial logit) GLM with the SAME cluster-robust covariance, so the check is
    # comparable to the headline (unweighted — verse-level unit of analysis).
    alpha = cfg["stats"]["fdr_alpha"]
    glm_focal = {}
    try:
        glm = smf.glm(full_f, data=df, family=sm.families.Binomial()).fit(
            cov_type="cluster", cov_kwds={"groups": df["chapter"]})
        for t in ["synoptic", *section_terms]:
            glm_focal[t] = {"coef": round(float(glm.params[t]), 4),
                            "p": round(float(glm.pvalues[t]), 4)}
    except Exception as e:  # pragma: no cover - GLM is a sensitivity check only
        glm_focal = {"error": str(e)}

    focal_p = {t: float(p_hc3[t]) for t in ["synoptic", *section_terms]}
    return {
        "dv": dv, "n": int(len(df)),
        "n_excluded": int(df.attrs.get("n_excluded", 0)),
        "n_all_verses": int(df.attrs.get("n_all_verses", 0)),
        "n_clusters": int(df.chapter.nunique()),
        "treated_clusters": treated, "wcb_p": wcb,
        "r2_full": round(full.rsquared, 4), "r2_reduced": round(red.rsquared, 4),
        "section_wald_chi2": round(float(np.squeeze(wald_hc3.statistic)), 3),
        "section_p": section_p,
        "section_wald_chi2_cluster": round(float(np.squeeze(wald_cl.statistic)), 3),
        "section_p_cluster": float(np.squeeze(wald_cl.pvalue)),
        "section_adds_signal": bool(section_p < alpha),
        "coefficients": table, "vif": vif, "focal_p": focal_p, "glm_focal": glm_focal,
    }


def term_mask(df: pd.DataFrame, term: str) -> pd.Series:
    """Boolean Series of the rows a patsy term is active on (for treated-cluster counts)."""
    if term == "synoptic":
        return df["synoptic"] == 1
    if "prologue" in term:
        return (df.chapter == 1) & (df.verse <= 18)
    if "appendix" in term:
        return df.chapter == 21
    if "farewell" in term:
        return df.chapter.between(13, 17)
    raise ValueError(f"unknown term {term}")


def focal_fdr(dvs: tuple[str, ...] = ("between_family_split", "family_instability"),
              db_path: Path | None = None) -> dict:
    """THE declared multiple-testing family: the FOCAL hypotheses (synoptic + section terms)
    across BOTH outcomes, BH-corrected together — on the HC3 (independence-assuming) p-values.

    Returns {(dv, term): {p, q, survives}}. Two of the four terms (prologue, ch21) have no
    cluster-level alternative (single treated chapter), so this family is the only one that
    spans all four; the multi-chapter terms additionally carry cluster-robust and wild-cluster-
    bootstrap p-values reported beside it (see run()/'wcb_p' and the coefficient table)."""
    from statsmodels.stats.multitest import multipletests

    alpha = load_config()["stats"]["fdr_alpha"]
    pool = []
    for dv in dvs:
        r = run(dv, db_path)
        pool.extend((dv, t, p) for t, p in r["focal_p"].items())
    if not pool:
        return {}
    qs = multipletests([p for _, _, p in pool], method="fdr_bh")[1]
    return {(dv, t): {"p": p, "q": float(q), "survives": bool(q < alpha)}
            for (dv, t, p), q in zip(pool, qs)}


def write_report(path: Path | None = None, db_path: Path | None = None) -> Path:
    cfg = load_config()
    path = path or cfg.path("reports") / "analysis" / "CONFOUNDS.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    alpha = cfg["stats"]["fdr_alpha"]

    L = ["# RQ2 — confound-controlled regression of textual instability", "",
         "Controls: coverage, verse length (tokens, MorphGNT), lectionary use, **and number of "
         "families** (the between-family-split outcome mechanically rises with how many families "
         "are co-extant, so family count is a confound, not just raw coverage). Unit of analysis = "
         "verse.", "",
         "**Inference under dependence.** Adjacent verses share scribes, coverage patches and "
         "discourse structure, so the PRIMARY standard errors are chapter-cluster-robust "
         "(Cameron & Miller 2015, *J. Hum. Res.* 50:317); HC3 addresses heteroskedasticity only "
         "and is kept as a labelled secondary — an independence-assuming LOWER bound on "
         "uncertainty (its p-values are smaller precisely where they assume too much). With 21 "
         "chapters the cluster asymptotics are themselves marginal, so the focal terms that span "
         "several chapters also carry a restricted wild cluster bootstrap p-value (Cameron, "
         "Gelbach & Miller 2008, *REStat* 90:414). A dummy carried by a SINGLE chapter (prologue, "
         "ch21) has a computable cluster-robust t, but it leans on that one cluster, and the wild "
         "cluster bootstrap cannot independently validate it: with one treated cluster the "
         "bootstrap t merely flips sign with that cluster's Rademacher weight (MacKinnon & Webb), "
         "so those terms are excluded from the bootstrap and read with the single-cluster caveat. "
         "BH-FDR runs over the focal hypotheses across both outcomes (independence-assuming "
         "family).", "",
         "An unweighted fractional quasi-binomial logit GLM with the same cluster-robust "
         "covariance is the functional-form sensitivity check (the outcome is a bounded "
         "proportion); where it disagrees with the OLS line, that is stated rather than buried.", ""]
    results = {}
    for dv in ("between_family_split", "family_instability"):
        r = run(dv, db_path)
        results[dv] = r
        L += [f"## DV: {dv}  (n={r['n']} of {r['n_all_verses']} verses; "
              f"{r['n_excluded']} excluded: no family metrics — verse not covered by any labelled "
              f"family at a multi-family unit; {r['n_clusters']} clusters)", "",
              f"- R² full = {r['r2_full']}, R² confounds-only = {r['r2_reduced']}",
              f"- Section adds signal beyond confounds? **{r['section_adds_signal']}** "
              f"(Wald χ²={r['section_wald_chi2']}, HC3 p={r['section_p']:.4g}; labelled "
              "independence-assuming — the CRVE Wald for this test is dominated by the "
              "single-treated-cluster prologue dummy and is not credible: "
              f"χ²={r['section_wald_chi2_cluster']}, p={r['section_p_cluster']:.2g})",
              f"- VIF (collinearity): {r['vif']}", "",
              "| predictor | coef (β) | p (cluster, primary) | p (HC3, lower bound) | "
              "p (FDR, HC3 family) |", "|--|--|--|--|--|"]
        for name, row in r["coefficients"].iterrows():
            L.append(f"| {name} | {row.coef:+.4f} | {row.p_cluster:.4g} | {row.p_hc3:.4g} | "
                     f"{row.p_fdr:.4g} |")
        if r["wcb_p"]:
            L += ["", "Restricted wild cluster bootstrap (B="
                  f"{cfg['stats']['wcb_bootstrap']}, Rademacher by chapter): "
                  + ", ".join(f"{t}: p={p:.4g}" for t, p in r["wcb_p"].items())
                  + ". Terms active in a single chapter (prologue, ch21) are omitted by design — "
                  "see the inference note above."]
        if isinstance(r["glm_focal"], dict) and "error" not in r["glm_focal"]:
            L += ["", "GLM (fractional logit, cluster-robust) sensitivity on focal terms: "
                  + ", ".join(f"{t}: β={d['coef']:+.3f}, p={d['p']:.3g}"
                              for t, d in r["glm_focal"].items())]
        L.append("")
    # Correct multiple-testing family: the FOCAL hypotheses (synoptic + section terms) across BOTH
    # outcomes, BH-corrected together — labelled as the independence-assuming family, since two of
    # the four terms have no cluster-level alternative.
    focal = focal_fdr(db_path=db_path)
    if focal:
        L += ["## Focal hypotheses — FDR across both outcomes (independence-assuming family)", "",
              f"| outcome | term | p (HC3) | p (FDR) | survives at α={alpha} |", "|--|--|--|--|--|"]
        for (dv, t), d in focal.items():
            L.append(f"| {dv} | {t} | {d['p']:.4g} | {d['q']:.4g} | "
                     f"{'yes' if d['survives'] else 'no'} |")
        multi = [(dv, t) for dv in results for t in results[dv]["wcb_p"]]
        if multi:
            L += ["", "Multi-chapter focal terms — cluster-robust evidence (primary): "
                  + "; ".join(
                      f"{dv}/{t}: p_cluster="
                      f"{results[dv]['coefficients'].loc[t, 'p_cluster']:.4g}, "
                      f"p_wcb={results[dv]['wcb_p'][t]:.4g}"
                      for dv, t in multi)]
        L.append("")
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    for dv in ("between_family_split", "family_instability"):
        r = run(dv)
        print(f"\n=== DV: {dv} (n={r['n']}) ===")
        print(f"R2 full={r['r2_full']}  R2 confounds-only={r['r2_reduced']}  "
              f"section adds signal: {r['section_adds_signal']} "
              f"(Wald χ²={r['section_wald_chi2']}, p={r['section_p']:.4g})")
        print(r["coefficients"].to_string())
    print("\nReport:", write_report())


if __name__ == "__main__":
    main()
