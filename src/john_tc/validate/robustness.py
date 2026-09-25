"""Stress-test the headline findings — do they survive resampling and perturbation?

The pre-rebuild project's claims were artifacts that collapsed under scrutiny. Before trusting
ours, we check:

  1. Bootstrap CIs on chapter instability — are the rankings (ch21 low, passion high) stable?
  2. Leave-one-family-out — is the instability map driven by a single family (e.g. Byzantine)?
  3. Confound-coefficient bootstrap — are the Prologue-stable and Synoptic-harmonisation
     effects robustly non-zero?

All seeded from config.yaml.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from john_tc.config import load_config
from john_tc.metrics.weighted_instability import _LONG_SQL, family_plurality


def _rng():
    return np.random.default_rng(load_config()["seed"])


def _chapter_family_instability(long: pd.DataFrame) -> pd.Series:
    """Per-chapter family-vote instability from a (possibly family-filtered) long table.

    Uses the SAME plurality rule as the headline metric (shared family_plurality), so a
    leave-one-family-out run can never re-pick family readings under different tie rules."""
    plur = family_plurality(long)
    unit = plur.groupby(["app_id", "chapter"]).agg(
        n_fam=("family", "count"),
        n_div=("is_lemma", lambda s: int((~s.astype(bool)).sum()))).reset_index()
    unit["fi"] = unit.n_div / unit.n_fam
    return unit.groupby("chapter")["fi"].mean()


def bootstrap_chapter_ci(B: int | None = None, db_path: Path | None = None) -> pd.DataFrame:
    """Resample units WITHIN each chapter; 95% CI of chapter family-instability + between-family
    split. The resample stays inside the chapter, preserving its identity (the quantity being
    intervalled is that chapter's mean)."""
    B = B or load_config()["stats"]["n_bootstrap"]
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    u = con.execute("""SELECT chapter, family_instability,
                              CAST(between_family_split AS DOUBLE) AS bfs
                       FROM metrics_unit_family""").df()
    con.close()
    rng = _rng()
    chapters = sorted(u.chapter.unique())
    by_chapter = {c: g.reset_index(drop=True) for c, g in u.groupby("chapter")}
    rows = []
    for c in chapters:
        g = by_chapter[c]
        n = len(g)
        fi_b, bfs_b = [], []
        for _ in range(B):
            samp = g.iloc[rng.integers(0, n, n)]
            fi_b.append(samp.family_instability.mean())
            bfs_b.append(samp.bfs.mean())
        fi, bfs = np.array(fi_b), np.array(bfs_b)
        rows.append(dict(chapter=c,
                         fi_lo=np.percentile(fi, 2.5), fi_med=np.median(fi), fi_hi=np.percentile(fi, 97.5),
                         bfs_lo=np.percentile(bfs, 2.5), bfs_med=np.median(bfs), bfs_hi=np.percentile(bfs, 97.5)))
    return pd.DataFrame(rows)


def leave_one_family_out(db_path: Path | None = None) -> dict:
    """Drop each family; does the chapter instability map hold (Spearman vs full)?"""
    con = duckdb.connect(str(db_path or load_config().path("collation_db")), read_only=True)
    long = con.execute(_LONG_SQL).df()
    con.close()
    full = _chapter_family_instability(long)
    out = {}
    for fam in ("Byz", "f1", "f13", "Alexandrian", "other"):
        loo = _chapter_family_instability(long[long.family != fam])
        joined = pd.concat([full.rename("full"), loo.rename("loo")], axis=1).dropna()
        rho = joined["full"].corr(joined["loo"], method="spearman")
        out[fam] = round(float(rho), 3)
    # do the qualitative claims survive? ch21 stays low (bottom third), passion stays high (top third)
    ranks = full.rank()
    n = len(full)
    out["ch21_stays_low"] = bool(ranks.get(21, n) <= n / 3)
    out["ch19_stays_high"] = bool(ranks.get(19, 0) >= 2 * n / 3)
    out["min_spearman"] = min(v for k, v in out.items() if isinstance(v, float))
    return out


def bootstrap_confounds(B: int | None = None, dv: str = "between_family_split",
                        db_path: Path | None = None) -> dict:
    """Bootstrap 95% CI on the Synoptic coefficient via an UNRESTRICTED wild CLUSTER bootstrap
    (y* = fitted + v*resid with Rademacher v drawn at the CHAPTER level, so the resampled
    coefficient distribution is centred on the estimate and preserves within-chapter
    dependence). The previous cross-chapter case resample had a fatal flaw for single-chapter
    indicators: whenever chapter 1 was not drawn (~1/e of draws) the prologue column vanished
    and the draw was discarded — 180/500, a selected subset — and with one treated chapter the
    case-resample distribution is degenerate regardless (MacKinnon & Webb).

    The Prologue coefficient therefore gets NO bootstrap CI here: with a single treated cluster
    the residual-perturbation CI is degenerate-tight around the point estimate (within-cluster
    residual means are identically zero by the first-order conditions), i.e. it would
    manufacture false precision in BOTH directions. Its support is the effect size, the
    cluster-robust t (labelled single-cluster), and the leave-one-family map stability. The
    synoptic indicator spans 8+ chapters, where this design is sound."""
    import statsmodels.formula.api as smf

    from john_tc.analysis.confounds import build_verse_table

    B = B or load_config()["stats"]["n_bootstrap"]
    df = build_verse_table(db_path).copy()
    for c in ["coverage", "verse_length", "n_lectionaries", "n_families"]:
        df[c + "_z"] = (df[c] - df[c].mean()) / df[c].std(ddof=0)
    formula = (f"{dv} ~ coverage_z + verse_length_z + n_lectionaries_z + n_families_z + synoptic "
               "+ C(section, Treatment('body'))")
    fit = smf.ols(formula, data=df).fit()
    fitted = fit.fittedvalues.to_numpy()
    resid = df[dv].to_numpy(dtype=float) - fitted
    codes, _ = pd.factorize(df["chapter"])
    G = int(codes.max()) + 1
    rng = _rng()
    syn, n_failed = [], 0
    for _ in range(B):
        v = rng.choice([-1.0, 1.0], size=G)
        s = df.assign(_y=fitted + resid * v[codes])
        try:
            bfit = smf.ols(formula.replace(dv, "_y"), data=s).fit()
        except Exception:
            n_failed += 1
            continue
        if "synoptic" in bfit.params.index:
            syn.append(float(bfit.params["synoptic"]))
    syn = np.array(syn)
    syn_ci = (round(float(np.percentile(syn, 2.5)), 4), round(float(np.percentile(syn, 97.5)), 4))
    return {
        "prologue_ci": None, "prologue_robust_negative": None,
        "synoptic_ci": syn_ci, "synoptic_robust_positive": bool(syn_ci[0] > 0),
        # every draw yields a synoptic estimate under residual perturbation; failures should be 0
        "n_success": int(len(syn)), "n_failed_refits": int(n_failed),
        "single_treated_cluster": True,  # records why no prologue CI is published
    }


def confidence_flag_stability(B: int | None = None, rate: float | None = None) -> dict:
    """Membership-perturbation sensitivity of the confidence flags (the 'weighed, not counted'
    inputs). The inverse-Simpson effective-family count and the low-confidence flag depend on
    family labels, and the 'Byz' label is partly computed (the non-outlier mass, only partly
    verified). Each draw reclassifies every Byz-labelled witness to 'other' (and each 'other'
    witness to Byz) independently with probability `rate`, recomputes the per-verse effective
    family count and the config-driven flag, and reports how much moves. The published labels
    (f1/f13/Alexandrian) are held fixed — their provenance is scholarly, not computed."""
    cfg = load_config()
    B = B or cfg["stats"]["flag_perturbation_draws"]
    rate = rate if rate is not None else cfg["stats"]["flag_perturbation_rate"]
    dash = cfg["dashboard"]
    con = duckdb.connect(str(load_config().path("collation_db")), read_only=True)
    rows = con.execute("""
        WITH att AS (SELECT DISTINCT u.verse_id, a.base_ga FROM units u
            JOIN readings r ON r.app_id=u.app_id
            JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
            WHERE u.app_type='main' AND r.reading_type IS DISTINCT FROM 'lac')
        SELECT v.verse_id, coalesce(m.family,'other') AS family, count(*) AS n
        FROM att v LEFT JOIN witness_metadata m ON m.base_ga=v.base_ga GROUP BY 1,2
    """).fetchall()
    early = {vid: int(n) for vid, n in con.execute("""
        SELECT a.verse_id, count(*) FROM
          (SELECT DISTINCT u.verse_id, a.base_ga FROM units u
           JOIN readings r ON r.app_id=u.app_id
           JOIN attestation a ON a.app_id=r.app_id AND a.reading_id=r.reading_id
           WHERE u.app_type='main' AND r.reading_type IS DISTINCT FROM 'lac') a
        JOIN witness_metadata m ON m.base_ga=a.base_ga
        WHERE m.date_mid IS NOT NULL AND m.date_mid<=500 GROUP BY 1""").fetchall()}
    con.close()
    fam_df = pd.DataFrame(rows, columns=["verse_id", "family", "n"])
    pv = fam_df.pivot_table(index="verse_id", columns="family", values="n",
                            fill_value=0, aggfunc="sum")
    fams = [f for f in ("Byz", "f1", "f13", "Alexandrian", "other") if f in pv.columns]
    counts = pv[fams].to_numpy(dtype=float)
    vids = list(pv.index)
    n_early = np.array([early.get(v, 0) for v in vids], dtype=float)

    def flags(cnt: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        tot = cnt.sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            p = np.where(tot[:, None] > 0, cnt / np.maximum(tot, 1)[:, None], 0.0)
        eff = 1.0 / np.maximum((p * p).sum(1), 1e-12)
        n_fam = (cnt > 0).sum(1)
        low = (n_early <= dash["low_confidence_max_early"]) | \
              (n_fam < dash["low_confidence_min_families"]) | \
              (eff < dash["low_confidence_min_eff_families"])
        return eff, low

    eff0, low0 = flags(counts)
    rng = np.random.default_rng(load_config()["seed"])
    ib, io = fams.index("Byz"), fams.index("other")
    nb, no = counts[:, ib].astype(int), counts[:, io].astype(int)
    flips = np.zeros(len(vids))
    eff_draws = np.zeros((B, len(vids)))
    for b in range(B):
        moved_b = rng.binomial(nb, rate)   # Byz -> other (per witness, independently)
        moved_o = rng.binomial(no, rate)   # other -> Byz
        c = counts.copy()
        c[:, ib] = nb - moved_b + moved_o
        c[:, io] = no - moved_o + moved_b
        eff_b, low_b = flags(c)
        eff_draws[b] = eff_b
        flips += (low_b != low0)
    return {
        "n_verses": len(vids), "B": B, "rate": rate,
        "baseline_flagged": int(low0.sum()),
        "mean_flagged_under_perturbation": round(float((flips + low0).mean()), 1),
        "verses_flipping_flag_pct": round(float((flips > 0).mean() * 100), 2),
        "median_abs_delta_eff": round(float(np.median(np.abs(eff_draws - eff0))), 3),
        "p95_abs_delta_eff": round(float(np.percentile(np.abs(eff_draws - eff0), 95)), 3),
    }


def run(B: int | None = None, db_path: Path | None = None) -> dict:
    B = B or load_config()["stats"]["n_bootstrap"]
    ci = bootstrap_chapter_ci(B, db_path)
    loo = leave_one_family_out(db_path)
    conf = bootstrap_confounds(B, "between_family_split", db_path)
    flag = confidence_flag_stability()
    # ch21 reliably below gospel-median family-instability? Two distinct statements:
    #  (a) CI test (strict): ch21's resampled 95% CI upper bound below the gospel median;
    #  (b) rank test (weaker): ch21 in the bottom third of chapters under every family drop.
    med = ci.fi_med.median()
    ch21 = ci.loc[ci.chapter == 21].iloc[0]
    ch21_low = bool(ch21.fi_hi < med)
    # The overall verdict uses only claims with a valid resampling design: map stability under
    # family drops, the ch21 rank claim, and the synoptic CI (8+ treated chapters). The prologue
    # coefficient has no valid cluster resample (single treated chapter) and is deliberately
    # excluded from the conjunction — its support is stated in the report instead.
    verdict = bool(loo["min_spearman"] >= 0.8 and loo["ch21_stays_low"]
                   and conf["synoptic_robust_positive"])
    return {
        "B": B, "chapter_ci": ci, "leave_one_family_out": loo, "confounds": conf,
        "flag_stability": flag,
        "ch21_below_median_robust": ch21_low, "all_robust": verdict,
    }


def write_report(path: Path | None = None, B: int | None = None, db_path: Path | None = None) -> Path:
    cfg = load_config()
    B = B or cfg["stats"]["n_bootstrap"]
    path = path or cfg.path("reports") / "analysis" / "ROBUSTNESS.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    r = run(B, db_path)
    loo, conf, flag = r["leave_one_family_out"], r["confounds"], r["flag_stability"]
    # One reconciled ch21 statement (the two tests answer different questions; say both):
    # (a) strict CI test: ch21's 95% CI upper bound vs the gospel median of chapter medians;
    # (b) weaker rank test: bottom third of chapters under every family drop.
    ci_note = ("ch21's 95% CI upper bound sits BELOW the gospel median (the chapter is "
               "statistically separated from mid-gospel instability)" if r["ch21_below_median_robust"]
               else "ch21's 95% CI upper bound reaches the gospel median (ch21 is low on average "
               "but not statistically separated from mid-gospel chapters under within-chapter "
               "resampling)")
    L = ["# Robustness / stability of the findings", "",
         f"Bootstrap B={r['B']} (seeded). **Overall robust: {r['all_robust']}**", "",
         "## 1. Bootstrap CIs on chapter instability (within-chapter unit resampling)",
         f"- {ci_note}.",
         f"- Reconciling the two ch21 statements: the CI test is the strict one "
         f"({'passes' if r['ch21_below_median_robust'] else 'fails'}: upper bound vs median); the "
         f"rank test (section 2) only asks whether ch21 sits in the bottom third under each "
         f"family drop ({'holds' if loo['ch21_stays_low'] else 'fails'}). The reportable claim is "
         "therefore: ch21 is among the most stable chapters on the point estimate, low in rank "
         f"under every family drop, and {'separated from' if r['ch21_below_median_robust'] else 'not statistically separated from'} "
         "the mid-gospel level under resampling.", "",
         "## 2. Leave-one-family-out (Spearman of chapter map vs full)"]
    for fam in ("Byz", "f1", "f13", "Alexandrian", "other"):
        L.append(f"- drop {fam}: ρ={loo[fam]}")
    L += [f"- min ρ = {loo['min_spearman']} (≥0.8 ⇒ not driven by any single family); "
          f"ch21 stays low: {loo['ch21_stays_low']}; ch19 stays high: {loo['ch19_stays_high']}", "",
          "## 3. Confound coefficients (unrestricted wild cluster bootstrap, 95% CI)",
          "y* = fitted + v·resid with Rademacher v at the CHAPTER level: the resampled "
          "coefficient distribution is centred on the estimate and preserves within-chapter "
          "dependence; every draw yields an estimate (the previous cross-chapter case resample "
          "discarded every draw that missed chapter 1 — a selected subset).",
          f"- Synoptic parallels: CI {conf['synoptic_ci']} — robustly positive: "
          f"{conf['synoptic_robust_positive']} (the indicator spans 8+ chapters, where the "
          "design is sound).",
          "- Prologue: NO bootstrap CI is published. With a single treated chapter the residual-"
          "perturbation CI is degenerate-tight around the point estimate (within-cluster residual "
          "means are identically zero by the first-order conditions), i.e. it would manufacture "
          "false precision in either direction. The Prologue claim rests on the effect size "
          "(β≈-0.09), the cluster-robust t (itself leaning on one cluster — read with the "
          "single-cluster caveat), and the leave-one-family map stability above.",
          f"- refits: {conf['n_success']} succeeded, {conf['n_failed_refits']} failed and were "
          f"dropped from the CI (a high failure count would make the CI a selected subset).", "",
          "## 4. Confidence-flag stability under membership perturbation",
          "The 'weighed' inputs depend on family labels, and the 'Byz' label is the computed "
          "non-outlier mass (only partly verified). Each draw reclassifies individual Byz / "
          f"'other' witnesses into the other bucket with probability {flag['rate']} "
          f"(B={flag['B']}, labels of published provenance held fixed) and recomputes the "
          "effective-family count and the low-confidence flag.",
          f"- verses flagged at baseline: {flag['baseline_flagged']} of {flag['n_verses']}; "
          f"mean flagged under perturbation: {flag['mean_flagged_under_perturbation']}",
          f"- verses whose flag EVER flips: {flag['verses_flipping_flag_pct']}%",
          f"- median |Δ effective families| = {flag['median_abs_delta_eff']} "
          f"(95th pct {flag['p95_abs_delta_eff']})"]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    import sys
    B = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    r = run(B)
    loo, conf = r["leave_one_family_out"], r["confounds"]
    print(f"ch21 below-median robust: {r['ch21_below_median_robust']}")
    print(f"leave-one-family min Spearman: {loo['min_spearman']} "
          f"(ch21 low {loo['ch21_stays_low']}, ch19 high {loo['ch19_stays_high']})")
    print(f"prologue CI {conf['prologue_ci']} robust-neg {conf['prologue_robust_negative']}")
    print(f"synoptic CI {conf['synoptic_ci']} robust-pos {conf['synoptic_robust_positive']}")
    print(f"\nALL ROBUST: {r['all_robust']}")
    print("report:", write_report(B=B))


if __name__ == "__main__":
    main()
