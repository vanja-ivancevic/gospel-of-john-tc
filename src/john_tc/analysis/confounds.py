"""RQ2 — does textual instability track CONFOUNDS rather than 'section'?

A section can look more variable for mundane reasons, so control for the ordinary drivers of
variation before reading anything into it:

  coverage       - how many witnesses attest the verse (sampling)
  verse_length   - longer verses have more opportunities to vary
  n_lectionaries - lectionary/liturgical transmission (frequently-read text)
  synoptic       - verses with Synoptic parallels invite harmonisation

Then ask whether a 'section' indicator (Prologue / Farewell / ch21 appendix vs body) adds
anything beyond the confounds. Unit of analysis = verse (no per-unit pseudo-replication),
OLS with HC3 robust SE, Benjamini-Hochberg FDR, and a robust Wald test for section's joint effect.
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
    full = smf.ols(full_f, data=df).fit(cov_type="HC3")
    red = smf.ols(red_f, data=df).fit(cov_type="HC3")

    coefs = full.params.drop("Intercept")
    pvals = full.pvalues.drop("Intercept")
    fdr = multipletests(pvals.values, method="fdr_bh")[1]
    table = pd.DataFrame({"coef": coefs.values, "p": pvals.values, "p_fdr": fdr},
                         index=coefs.index).round(4)
    # Does 'section' add signal beyond confounds? Robust Wald test on the section dummies
    # (valid under HC3, unlike an F-test on nested models).
    section_terms = [t for t in full.params.index if "section" in t]
    R = np.zeros((len(section_terms), len(full.params)))
    for i, t in enumerate(section_terms):
        R[i, full.params.index.get_loc(t)] = 1.0
    wald = full.wald_test(R, use_f=False, scalar=True)
    section_p = float(np.squeeze(wald.pvalue))

    # collinearity diagnostics (HC3 SEs inflate under collinearity; report VIFs)
    Xv = df[_CONTROLS + ["synoptic"]].assign(_const=1.0)
    vif = {c: round(float(variance_inflation_factor(Xv.values, i)), 2)
           for i, c in enumerate(Xv.columns) if c != "_const"}
    # functional-form sensitivity: the DV is a bounded proportion, so refit as a fractional
    # (quasi-binomial logit) GLM on the same verse-level unit of analysis (unweighted — weighting
    # by units/verse would re-import the per-unit pseudo-replication the verse-level design rules
    # out) and confirm the focal signs/significance survive. (OLS+HC3 stays the headline.)
    alpha = cfg["stats"]["fdr_alpha"]
    glm_focal = {}
    try:
        glm = smf.glm(full_f, data=df, family=sm.families.Binomial()).fit()
        for t in ["synoptic", *section_terms]:
            glm_focal[t] = {"coef": round(float(glm.params[t]), 4),
                            "p": round(float(glm.pvalues[t]), 4)}
    except Exception as e:  # pragma: no cover - GLM is a sensitivity check only
        glm_focal = {"error": str(e)}

    focal_p = {t: float(pvals[t]) for t in ["synoptic", *section_terms]}
    return {
        "dv": dv, "n": int(len(df)),
        "n_excluded": int(df.attrs.get("n_excluded", 0)),
        "n_all_verses": int(df.attrs.get("n_all_verses", 0)),
        "r2_full": round(full.rsquared, 4), "r2_reduced": round(red.rsquared, 4),
        "section_wald_chi2": round(float(np.squeeze(wald.statistic)), 3), "section_p": section_p,
        "section_adds_signal": bool(section_p < alpha),
        "coefficients": table, "vif": vif, "focal_p": focal_p, "glm_focal": glm_focal,
    }


def focal_fdr(dvs: tuple[str, ...] = ("between_family_split", "family_instability"),
              db_path: Path | None = None) -> dict:
    """THE declared multiple-testing family: the FOCAL hypotheses (synoptic + section terms)
    across BOTH outcomes, BH-corrected together — not per-coefficient within one model.

    Returns {(dv, term): {p, q, survives}}; report.py and CONFOUNDS.md both consume this, so the
    headline claims and the detailed table can never cite different corrections."""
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
         "verse. OLS with HC3 robust SEs is the headline; an unweighted fractional quasi-binomial "
         "logit GLM is reported as a functional-form sensitivity check (the outcome is a bounded "
         "proportion).", ""]
    results = {}
    for dv in ("between_family_split", "family_instability"):
        r = run(dv, db_path)
        results[dv] = r
        L += [f"## DV: {dv}  (n={r['n']} of {r['n_all_verses']} verses; "
              f"{r['n_excluded']} excluded: no family metrics — verse not covered by any labelled "
              f"family at a multi-family unit)", "",
              f"- R² full = {r['r2_full']}, R² confounds-only = {r['r2_reduced']}",
              f"- Section adds signal beyond confounds? **{r['section_adds_signal']}** "
              f"(Wald χ²={r['section_wald_chi2']}, p={r['section_p']:.4g})",
              f"- VIF (collinearity): {r['vif']}", "",
              "| predictor | coef (β) | p | p (FDR, within model) |", "|--|--|--|--|"]
        for name, row in r["coefficients"].iterrows():
            L.append(f"| {name} | {row.coef:+.4f} | {row.p:.4g} | {row.p_fdr:.4g} |")
        if isinstance(r["glm_focal"], dict) and "error" not in r["glm_focal"]:
            L += ["", "GLM (fractional logit) sensitivity on focal terms: "
                  + ", ".join(f"{t}: β={d['coef']:+.3f}, p={d['p']:.3g}"
                              for t, d in r["glm_focal"].items())]
        L.append("")
    # Correct multiple-testing family: the FOCAL hypotheses (synoptic + section terms) across BOTH
    # outcomes, BH-corrected together — not per-coefficient within a single model.
    focal = focal_fdr(db_path=db_path)
    if focal:
        L += ["## Focal hypotheses — FDR across both outcomes (the correct test family)", "",
              f"| outcome | term | p | p (FDR) | survives at α={alpha} |", "|--|--|--|--|--|"]
        for (dv, t), d in focal.items():
            L.append(f"| {dv} | {t} | {d['p']:.4g} | {d['q']:.4g} | "
                     f"{'yes' if d['survives'] else 'no'} |")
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
