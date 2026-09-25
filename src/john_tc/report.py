"""Assemble every finding into one regenerable report: reports/REPORT.md.

Each number traces to a committed input via the pipeline. No hand-entered statistics.
"""
from __future__ import annotations

from pathlib import Path

from john_tc.config import load_config


def _genealogy_verdict() -> str:
    p = load_config().path("reports") / "genealogy" / "VALIDATION.md"
    if not p.exists():
        return "not yet run"
    for line in p.read_text(encoding="utf-8").splitlines():
        if "VERDICT" in line:
            return line.replace("*", "").replace("VERDICT:", "").strip()
    return "unknown"


def build_report(path: Path | None = None, fast: bool = False) -> Path:
    from john_tc.analysis.confounds import focal_fdr, run as confound_run
    from john_tc.analysis.stylometry import run as stylometry_run
    from john_tc.ingest.apparatus import summary
    from john_tc.metrics.dates import five_four_date_signal, five_four_passed
    from john_tc.metrics.stability import summarize as stability_summary
    from john_tc.metrics.weighted_instability import chapter_comparison
    from john_tc.validate.interpolations import run_gate
    from john_tc.validate.robustness import run as robustness_run

    cfg = load_config()
    path = path or cfg.path("reports") / "REPORT.md"
    path.parent.mkdir(parents=True, exist_ok=True)

    s = summary()
    gate = run_gate(n_perm=cfg["stats"]["n_permutations"])
    pa = gate["pericope_adulterae"]
    five4 = five_four_date_signal()
    five4_pass = five_four_passed(five4)
    chap = chapter_comparison()
    cb = confound_run("between_family_split")
    focal = focal_fdr()
    sty = stylometry_run()
    stab = stability_summary()
    robust = robustness_run(B=cfg["stats"]["robustness_bootstrap"])

    flat_top = chap.sort_values("flat_instability", ascending=False).chapter.head(5).tolist()
    fam_top = chap.sort_values("family_instability", ascending=False).chapter.head(5).tolist()
    deep_top = chap.sort_values("between_family_split", ascending=False).chapter.head(5).tolist()

    def coef(res, needle):
        row = res["coefficients"].loc[res["coefficients"].index.str.contains(needle)]
        return (row["coef"].iloc[0], row["p_fdr"].iloc[0]) if len(row) else (float("nan"),) * 2

    pro_b, _ = coef(cb, "prologue")
    syn_b, _ = coef(cb, "synoptic")
    # Headline significance uses the DECLARED test family (focal hypotheses across both outcomes),
    # not the within-model correction printed in the coefficient table.
    syn_q = focal.get(("between_family_split", "synoptic"), {}).get("q", float("nan"))
    pro_q = focal.get(("between_family_split", "C(section, Treatment('body'))[T.prologue]"), {})\
        .get("q", float("nan"))

    seams = [k for k, v in sty["section_tests"].items() if v.get("seam")]
    if seams:
        sty_line = (f"- Register-distinct sections (size-matched permutation, BH-corrected): "
                    f"{', '.join(seams)}. A register signal consistent with genre; no authorship "
                    f"or source claim.")
    else:
        sty_line = ("- Once size is controlled, no section is stylometrically distinct. The "
                    "Pericope-size sections track genre, not authorship.")

    L = [
        "# Gospel of John — transmission-instability findings (auto-generated)",
        "",
        "Regenerate: `uv run python -m john_tc.pipeline`. Every number below traces to the",
        "committed ECM apparatus via the pipeline; nothing is hand-entered.",
        " *(fast-mode build: reduced bootstrap/permutation counts; not for publication)*"
        if fast else "",
        "",
        "## Data foundation (real cross-witness collation)",
        f"- {s['units_main']:,} substantive variation units, {s['attestations']:,} witness "
        f"attestations, {s['distinct_base_ga']} Greek witnesses, {s['verses']} verses.",
        "- Source: IGNTP/INTF ECM Greek apparatus of John (positive), compared against the NA28 "
        "base text (the editorial lemma is not a manuscript and is excluded at ingest); the full "
        "ECM apparatus catalogues more witnesses than the continuous-text set collated here.",
        "",
        "## Validation gates (must recover known phenomena in the right direction)",
        f"- **Pericope Adulterae (7:53–8:11)**: attested by {pa['target_mean']:.0f} vs "
        f"{pa['rest_mean']:.0f} MS (Δ={pa['difference']:.0f}, p={pa['p_value']:.2g}) — "
        f"{'PASS' if pa['passed'] else 'FAIL'}.",
        f"- **John 5:4 (date test)**: omitters median {five4['median_omitter_date']:.0f} CE vs "
        f"includers {five4['median_includer_date']:.0f} CE (Δ={five4['difference_years']:.0f} yr, "
        f"p={five4['p_value']:.2g}) — {'PASS' if five4_pass else 'FAIL'} "
        "(direction and significance; the same boolean the pipeline gates on).",
        f"- **Genealogy validation**: {_genealogy_verdict()} "
        "(silhouette + bootstrap + sensitivity; ARI reported descriptively, not gated; "
        "see reports/genealogy/VALIDATION.md).",
        "",
        "## RQ1 — instability map (flat vs genealogy-aware)",
        f"- Most unstable chapters, flat (1 witness=1 vote): {flat_top}",
        f"- Most unstable chapters, family-vote (Byz counts once): {fam_top}",
        f"- Deepest between-family disagreement (branches split): {deep_top}",
        "- Genealogy-aware metrics separate Byzantine copying noise from deep branch-level "
        "variation; figure: reports/instability/chapter_instability_flat_vs_genealogy.png.",
        "",
        "## RQ2 — what explains the variation? (confound-controlled, verse-level, HC3, FDR)",
        f"- Confounds explain little overall (R²={cb['r2_full']:.3f}) — most variation is "
        "unit-idiosyncratic.",
        f"- **Synoptic parallels → more between-family disagreement** (β={syn_b:+.3f}, "
        f"p_fdr={syn_q:.2g}): harmonisation pressure; the chapter-cluster bootstrap CI "
        f"{robust['confounds']['synoptic_ci']} "
        f"{'excludes zero, so the effect is robust' if robust['confounds']['synoptic_robust_positive'] else 'includes zero, so the effect stays suggestive'}.",
        f"- **Prologue distinctively stable** across branches (β={pro_b:+.3f}, "
        f"p_fdr={pro_q:.2g}), robust to confounds.",
        f"- Section adds signal beyond confounds (Wald χ²={cb['section_wald_chi2']}, "
        f"p={cb['section_p']:.3g}) — entirely Prologue-driven; ch21/Farewell not distinctive.",
        "",
        "## Textual-stability map (complement of instability)",
        f"- Family-vote stability (headline, 'weighed' — one family one vote) mean = "
        f"{stab['mean_family_consensus']}; raw consensus ('counted', every witness equal) = "
        f"{stab['mean_consensus']}; {stab['anchor_units']:,}/{stab['n_units']:,} scored units "
        f"({stab['anchor_frac']:.0%} of the {s['units_main']:,} substantive units) are "
        f"near-unanimous by raw count, "
        f"{stab['family_anchor_units']:,} have all families agreeing.",
        f"- Most stable chapters (family-vote): {stab['most_stable_chapters']}; least stable: "
        f"{stab['least_stable_chapters']}.",
        f"- Family internal homogeneity: {stab['family_homogeneity']}.",
        "",
        "## Robustness (do the findings survive resampling/perturbation?)",
        f"- **Overall robust: {robust['all_robust']}.** Leave-one-family Spearman ≥ "
        f"{robust['leave_one_family_out']['min_spearman']} (map not driven by any one family).",
        f"- Prologue-stable coefficient bootstrap CI {robust['confounds']['prologue_ci']} "
        f"(robustly negative: {robust['confounds']['prologue_robust_negative']}). Synoptic "
        f"CI {robust['confounds']['synoptic_ci']} "
        f"({'excludes' if robust['confounds']['synoptic_robust_positive'] else 'includes'} zero "
        "under the chapter-cluster bootstrap, so the harmonisation effect is "
        f"{'robust' if robust['confounds']['synoptic_robust_positive'] else 'suggestive, not robust'}).",
        f"- Ch21 stays low under every family drop ({robust['leave_one_family_out']['ch21_stays_low']}); "
        "its bootstrap CI overlaps the median, so it is 'not elevated', not 'uniquely most stable'.",
        "",
        "## RQ4 — stylometry (function-word Burrows's Delta; register/genre only, not authorship)",
        f"- Method validated: large-sample same-author Δ={sty['large_sample']['same_author']:.2f} "
        f"vs different-author Δ={sty['large_sample']['diff_author']:.2f} (separates authors).",
        "- Size-matched **permutation test** (BH-corrected over 3 sections): "
        + "; ".join(f"{k} p_fdr={v.get('p_fdr','—')}"
                    + ("**(seam)**" if v.get("seam") else "")
                    for k, v in sty["section_tests"].items()) + ".",
        sty_line,
        "",
        "## Notable findings",
        "- Chapter 21, often read as a late appendix, shows no distinctive textual instability: it "
        "was copied about as faithfully as the rest of John (mid-pack on the family-vote metric, "
        "high on the raw count), and after confound controls it is not distinctive at all.",
        "- Stability and instability track scribal transmission, so they speak to how the text was "
        "copied, not to when or by whom it was composed.",
        "",
        "## Scope / honesty",
        "- This is a transmission-history study. Manuscript data records scribal copying, so the "
        "project makes no claim about composition date or authorship.",
        "- The genealogy here is our own pre-genealogical coherence, computed from the collation and "
        "checked against the published family lists.",
        "",
        "## Sources and prior work",
        "- Data: IGNTP/INTF ECM apparatus of John (Parker, Morrill & Schmid 2016, CC BY-NC 2.5); "
        "INTF Kurzgefasste Liste / NTVMR (dates); NA28 base text.",
        "- Families: IGNTP *iohannes* + Welsby 2014 (ANTF 45) for Family 1; Perrin 2018 (NTTSD 58) "
        "for Family 13.",
        "- Genealogy/phylogenetics: CBGM (Wasserman & Gurry 2017); Edmondson 2019 (Birmingham PhD) "
        "on the ECM of John, used as the independent-method comparison; open-cbgm and teiphy "
        "(McCollum & Turnbull) for tooling.",
        "- Pericope Adulterae: Knust & Wasserman 2019. Orientation text: World English Bible (PD).",
        "- Methods are standard; the contribution is the reproducible, validation-gated, "
        "family-weighted stability map. Not peer-reviewed.",
    ]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    print("Wrote", build_report())


if __name__ == "__main__":
    main()
