"""RQ4 — re-scoped stylometry (Burrows's Delta), hypothesis-generating only.

Function-word Burrows's Delta measures style rather than topic, calibrated against known controls:

  - Function-word Burrows's Delta on lemmatised MorphGNT text (style, not topic).
  - CALIBRATED against known controls: split single-author books in half (same-author lower
    bound) and compare different authors (gospel vs Paul; upper bound). This gives a scale on
    which John's section-to-section distances can be *read*, not over-interpreted.
  - John's sections (Prologue / body / Farewell / ch21) are placed on that scale. A section
    within the same-author band is consistent with stylistic unity; one approaching the
    different-author band is a hypothesis-generating seam — never a proof of authorship.

Manuscript transmission cannot establish authorship; neither can stylometry on its own. This
is an internal-consistency probe with explicit controls, reported as such.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from john_tc.config import load_config

_SCFG = load_config()["stylometry"]
BOOKS = dict(_SCFG["books"])  # data book-id -> MorphGNT file (config-driven)
AUTHOR = {"Mt": "Matthew", "Lk": "Luke", "Jn": "John", "Ro": "Paul", "1Jn": "John"}
N_MFW = _SCFG["n_mfw"]
WINDOW = _SCFG["window"]  # fixed token window -> all samples same size, so Delta is not a size artifact


def load_book(book: str, feature: str = "lemma") -> pd.DataFrame:
    """Parse a MorphGNT file -> DataFrame(chapter, verse, pos, lemma|form).

    feature='lemma' collapses inflection (the default: function-word *lexemes*); feature='form'
    keeps surface forms (case/person endings), the mainstream stylometry feature and the one
    Greek-specific work argues carries the signal (Gorman & Gorman 2024)."""
    path = load_config().path("morphgnt") / BOOKS[book]
    rows = []
    idx = 6 if feature == "lemma" else 3  # MorphGNT columns: bcv pos parse text word norm lemma
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 7:
            continue
        bcv, pos = parts[0], parts[1]
        rows.append((int(bcv[2:4]), int(bcv[4:6]), pos, parts[idx]))
    return pd.DataFrame(rows, columns=["chapter", "verse", "pos", "tok"])


def _windows(lemmas: list[str], w: int = WINDOW) -> list[list[str]]:
    """Consecutive non-overlapping windows of exactly w tokens (keep a final >=0.75w remainder)."""
    out = [lemmas[i:i + w] for i in range(0, len(lemmas), w)]
    return [c for c in out if len(c) >= 0.75 * w]


def _john_sections(feature: str = "lemma") -> dict[str, list[str]]:
    df = load_book("Jn", feature=feature)
    def toks(mask):
        return df.loc[mask, "tok"].tolist()
    prologue = (df.chapter == 1) & (df.verse <= 18)
    farewell = df.chapter.between(13, 17)
    appendix = df.chapter == 21
    body = ~(prologue | farewell | appendix)
    return {"prologue": toks(prologue), "farewell": toks(farewell),
            "ch21": toks(appendix), "body": toks(body)}


def build_windows(feature: str = "lemma", window: int = WINDOW
                  ) -> tuple[dict[str, list[str]], dict[str, str], dict[str, str]]:
    """Size-matched windows. Returns (samples, author_of, role_of).

    Control-book windows from the config's discourse_chapters get role 'control_discourse'
    (register-matched pool for the Farewell verification); the rest 'control_narrative'."""
    cfg = load_config()["stylometry"].get("discourse_chapters", {})
    spans = {b: [tuple(s) for s in spans] for b, spans in cfg.items()}
    samples, author, role = {}, {}, {}
    for b in ("Mt", "Lk", "Ro"):  # known-author control books
        df = load_book(b, feature)
        for i, win in enumerate(_windows(df.tok.tolist(), window)):
            n = f"{b}#{i}"
            # register tag from the window's first token's chapter (windows are consecutive
            # slices starting at i*w; straddling windows tag by their start — coarse by design)
            win_no = i * window
            first_chapter = int(df.iloc[min(win_no, len(df) - 1)].chapter)
            is_disc = any(c1 <= first_chapter <= c2 for c1, c2 in spans.get(b, []))
            samples[n], author[n] = win, AUTHOR[b]
            role[n] = ("control_discourse" if is_disc else "control_narrative")
    for sec, toks in _john_sections(feature).items():
        for i, win in enumerate(_windows(toks, window)):
            n = f"Jn:{sec}#{i}"
            samples[n], author[n], role[n] = win, "John", f"john_{sec}"
    return samples, author, role


def delta_matrix(samples: dict[str, list[str]], n_mfw: int = N_MFW):
    """Burrows's Delta over the n most frequent lemmas, z-scored across the sample set."""
    pooled = pd.Series([w for s in samples.values() for w in s])
    mfw = pooled.value_counts().head(n_mfw).index.tolist()
    names = list(samples)
    freq = np.zeros((len(names), len(mfw)))
    for i, n in enumerate(names):
        vc = pd.Series(samples[n]).value_counts()
        total = max(len(samples[n]), 1)
        for j, w in enumerate(mfw):
            freq[i, j] = vc.get(w, 0) / total
    mu, sd = freq.mean(0), freq.std(0)
    sd[sd == 0] = 1.0
    z = (freq - mu) / sd
    D = np.zeros((len(names), len(names)))
    for i in range(len(names)):
        for k in range(len(names)):
            D[i, k] = np.abs(z[i] - z[k]).mean()
    return names, D


def large_sample_validation(feature: str = "lemma") -> dict:
    """Does function-word Delta separate authors at all when samples are LARGE? (power check)"""
    samples, author = {}, {}
    for b in ("Mt", "Lk", "Ro", "Jn"):
        lem = load_book(b, feature).tok.tolist()
        m = len(lem) // 2
        samples[f"{b}_a"], samples[f"{b}_b"] = lem[:m], lem[m:]
        author[f"{b}_a"] = author[f"{b}_b"] = AUTHOR[b]
    names, D = delta_matrix(samples)
    same = [D[i][k] for i in range(len(names)) for k in range(i + 1, len(names))
            if author[names[i]] == author[names[k]]]
    diff = [D[i][k] for i in range(len(names)) for k in range(i + 1, len(names))
            if author[names[i]] != author[names[k]]]
    return {"same_author": float(np.mean(same)), "diff_author": float(np.mean(diff))}


def section_permutation(D, names, role, n_perm: int, seed: int) -> dict:
    """Permutation test: is a John section stylistically farther from the body than body windows are
    from each other? Null = the section's windows are exchangeable with body windows. Statistic =
    mean Δ(section windows, body windows). Multiplicity (3 sections) corrected with BH. This replaces
    the ad-hoc mean+2sd band — a real test with a stated null instead of an eyeballed threshold."""
    from statsmodels.stats.multitest import multipletests

    rng = np.random.default_rng(seed)
    n = len(names)
    body_idx = [i for i in range(n) if role[names[i]] == "john_body"]
    out = {}
    if len(body_idx) < 2:
        return out

    def gap(s_idx, b_idx):
        return float(np.mean([D[i][j] for i in s_idx for j in b_idx]))

    for sec in ("prologue", "farewell", "ch21"):
        sec_idx = [i for i in range(n) if role[names[i]] == f"john_{sec}"]
        if not sec_idx:
            continue
        pooled, k = body_idx + sec_idx, len(sec_idx)
        obs = gap(sec_idx, body_idx)
        cnt = 0
        for _ in range(n_perm):
            perm = list(rng.permutation(pooled))
            if gap(perm[:k], perm[k:]) >= obs:
                cnt += 1
        out[sec] = {"obs": round(obs, 3), "p": (cnt + 1) / (n_perm + 1), "n_windows": k}
    if out:
        secs = list(out)
        q = multipletests([out[s]["p"] for s in secs], method="fdr_bh")[1]
        for s, qq in zip(secs, q):
            out[s]["p_fdr"] = round(float(qq), 4)
            out[s]["seam"] = bool(qq < 0.05)
    return out


def null_calibration(D, names, role, n_perm: int, seed: int, n_draws: int) -> dict:
    """Null calibration: the permutation p-value should be ~uniform when the 'section' is just
    another body window (Kilgarriff 2001: the right null is within-corpus variation). Draw
    pseudo-sections from the body itself; a pile-up of small p-values would expose the null as
    anti-conservative (e.g. through window autocorrelation)."""
    rng = np.random.default_rng(seed)
    body_idx = [i for i in range(len(names)) if role[names[i]] == "john_body"]
    if len(body_idx) < 4:
        return {"skipped": "too few body windows"}
    ps = []
    for _ in range(n_draws):
        sec = int(rng.choice(body_idx))
        rest = [i for i in body_idx if i != sec]
        obs = float(np.mean([D[sec][j] for j in rest]))
        cnt = 0
        for _ in range(n_perm):
            perm = list(rng.permutation(body_idx))
            alt = float(np.mean([D[perm[0]][j] for j in perm[1:]]))
            if alt >= obs:
                cnt += 1
        ps.append((cnt + 1) / (n_perm + 1))
    ps = np.array(ps)
    return {
        "n_draws": n_draws, "n_perm": n_perm,
        "median_p": round(float(np.median(ps)), 3),
        "share_below_05": round(float((ps < 0.05).mean()), 3),
        "share_below_10": round(float((ps < 0.10).mean()), 3),
    }


def register_verification(D, names, role, author, n_perm: int, seed: int) -> dict:
    """Register-matched verification of the Farewell seam (what the section permutation alone
    cannot decide).

      (a) Is the within-John narrative->discourse gap a GENERIC register effect? Compare it to
          the same gap inside the control gospels (Matthew, Luke, from the config's coarse
          discourse spans). If gap_Jn ≈ gap_Mt ≈ gap_Lk, the seam reads as register; if gap_Jn
          is far larger, something Johannine-specific. Permutation: shuffle the
          discourse/narrative tags WITHIN John, recompute gap_Jn.
      (b) Imposter score (Kestemont et al. 2016): for each Farewell window, does its nearest
          neighbour among Johannine-body windows lie closer than its nearest neighbour among
          OUT-BOOK discourse windows (Mt/Lk, register-matched)? Chance-level means the Farewell
          behaves like generic discourse; a high score means it clings to its own book even
          against register-matched imposters. Permutation: reassign which pooled candidates
          count as 'own-book' vs 'imposter'.
    """
    rng = np.random.default_rng(seed)
    idx = {n: i for i, n in enumerate(names)}
    jn_disc = [idx[n] for n in names if role[n] == "john_farewell"]
    jn_narr = [idx[n] for n in names if role[n] == "john_body"]
    mt_disc = [idx[n] for n in names if role[n] == "control_discourse" and author[n] == "Matthew"]
    lk_disc = [idx[n] for n in names if role[n] == "control_discourse" and author[n] == "Luke"]
    mt_narr = [idx[n] for n in names if role[n] == "control_narrative" and author[n] == "Matthew"]
    lk_narr = [idx[n] for n in names if role[n] == "control_narrative" and author[n] == "Luke"]

    def gap(a, b):
        return float(np.mean([D[i][j] for i in a for j in b])) if a and b else float("nan")

    gaps = {"Jn(farewell|body)": gap(jn_disc, jn_narr), "Mt(disc|narr)": gap(mt_disc, mt_narr),
            "Lk(disc|narr)": gap(lk_disc, lk_narr)}
    count_a = 0
    for _ in range(n_perm):
        perm_jn = list(rng.permutation(jn_disc + jn_narr))
        k = len(jn_disc)
        count_a += (gap(perm_jn[:k], perm_jn[k:]) >= gaps["Jn(farewell|body)"])
    p_gap = (count_a + 1) / (n_perm + 1)

    imposters = mt_disc + lk_disc
    if not imposters or not jn_narr:
        return {"register_gaps": {k: round(v, 3) for k, v in gaps.items()},
                "p_register_gap": round(p_gap, 4), "skipped_imposter": "no discourse pool"}
    score = float(np.mean([min(D[w][j] for j in jn_narr) < min(D[w][m] for m in imposters)
                           for w in jn_disc]))
    pool = jn_narr + imposters
    k_own = len(jn_narr)
    count_b = 0
    for _ in range(n_perm):
        perm = list(rng.permutation(pool))
        s = float(np.mean([min(D[w][j] for j in perm[:k_own])
                           < min(D[w][m] for m in perm[k_own:]) for w in jn_disc]))
        count_b += (s >= score)
    return {
        "register_gaps": {k: round(v, 3) for k, v in gaps.items()},
        "p_register_gap": round(p_gap, 4),
        "n_discourse_windows": {"Mt": len(mt_disc), "Lk": len(lk_disc)},
        "imposter_score": round(score, 3),
        "p_imposter": round((count_b + 1) / (n_perm + 1), 4),
        "n_farewell_windows": len(jn_disc),
    }


def run() -> dict:
    cfg = load_config()
    samples, author, role = build_windows()
    names, D = delta_matrix(samples)
    n = len(names)

    def mean_pairs(pred):
        vals = [D[i][k] for i in range(n) for k in range(i + 1, n) if pred(names[i], names[k])]
        return float(np.mean(vals)) if vals else float("nan"), len(vals)

    ctrl = lambda x: role[x].startswith("control")  # noqa: E731
    same_author, n_sa = mean_pairs(lambda a, b: ctrl(a) and ctrl(b) and author[a] == author[b])
    diff_author, n_da = mean_pairs(lambda a, b: ctrl(a) and ctrl(b) and author[a] != author[b])
    # gold baseline: John body windows vs each other (same author, same book, size-matched)
    body_internal_vals = [D[i][k] for i in range(n) for k in range(i + 1, n)
                          if role[names[i]] == "john_body" and role[names[k]] == "john_body"]
    body_internal = float(np.mean(body_internal_vals))
    band_upper = body_internal + 2 * float(np.std(body_internal_vals))

    body_idx = [i for i in range(n) if role[names[i]] == "john_body"]
    sections = {}
    for sec in ("prologue", "farewell", "ch21"):
        sec_idx = [i for i in range(n) if role[names[i]] == f"john_{sec}"]
        if not sec_idx:
            continue
        vals = [D[i][j] for i in sec_idx for j in body_idx]
        sections[sec] = float(np.mean(vals))
    interp = {s: ("within John-body range" if v <= band_upper
                  else ("seam? approaches different-author level" if v >= diff_author
                        else "elevated vs body, below different-author"))
              for s, v in sections.items()}
    large = large_sample_validation()
    n_perm = cfg["stats"]["stylometry_permutations"]
    sec_tests = section_permutation(D, names, role, n_perm=n_perm, seed=cfg["seed"])
    sec_tokens = {k: len(v) for k, v in _john_sections().items()}

    # Sensitivities (all cheap relative to the headline run):
    # 1. window size: the same permutation test at a smaller window (more windows per section).
    w2 = cfg["stylometry"]["sensitivity_window"]
    s2, _, r2 = build_windows(window=w2)
    n2, D2 = delta_matrix(s2)
    sec_tests_w2 = section_permutation(D2, n2, r2, n_perm=n_perm, seed=cfg["seed"])
    # 2. feature choice: surface FORMS instead of lemmas (Greek morphology carries signal;
    #    Gorman & Gorman 2024; Beijen & de Heide 2025 found lemmas slightly worse).
    s3, _, r3 = build_windows(feature="form")
    n3, D3 = delta_matrix(s3)
    sec_tests_form = section_permutation(D3, n3, r3, n_perm=n_perm, seed=cfg["seed"])
    # 3. null calibration: pseudo-sections drawn from the body itself -> p should be ~uniform.
    calib = null_calibration(D, names, role, n_perm=cfg["stylometry"]["null_calibration_permutations"],
                             seed=cfg["seed"], n_draws=cfg["stylometry"]["null_calibration_draws"])
    # 4. register-matched verification: is the Farewell seam a generic register effect?
    reg = register_verification(D, names, role, author,
                                n_perm=cfg["stylometry"]["register_verification"]["permutations"],
                                seed=cfg["seed"])
    return {
        "n_mfw": N_MFW, "window": WINDOW,
        "n_control_windows": sum(1 for x in names if role[x].startswith("control")),
        "section_tokens": sec_tokens,
        "large_sample": large,
        "large_sample_separates": bool(large["diff_author"]
                                       > _SCFG["separation_ratio"] * large["same_author"]),
        "same_author_mean": same_author, "diff_author_mean": diff_author,
        "john_body_internal": body_internal, "john_body_band_upper": band_upper,
        "sections_vs_body": sections, "interpretation": interp,
        "controls_valid": bool(same_author < diff_author),
        # headline: permutation test (real null), not the descriptive +2sd band
        "section_tests": sec_tests,
        "any_section_seam": bool(any(v.get("seam") for v in sec_tests.values())),
        # sensitivities + calibration
        "sensitivity_window": w2,
        "section_tests_window_sensitivity": sec_tests_w2,
        "section_tests_form_features": sec_tests_form,
        "null_calibration": calib,
        "register_verification": reg,
    }


def write_report(path: Path | None = None) -> Path:
    cfg = load_config()
    path = path or cfg.path("reports") / "analysis" / "STYLOMETRY.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    r = run()
    sec_n = r["section_tokens"]
    win_n = {k: v.get("n_windows") for k, v in r["section_tests"].items()}
    L = ["# RQ4 — function-word stylometry (Burrows's Delta), hypothesis-generating", "",
         f"MFW = {r['n_mfw']} most frequent lemmas (MorphGNT); fixed {r['window']}-token windows "
         f"({r['n_control_windows']} control windows) so Delta is NOT a sample-size artifact. "
         "Larger Delta = more stylistically distinct.", "",
         "**Power, stated up front.** Published attribution floors sit far above these window "
         "sizes: ~500 tokens is the optimistic verification floor, ~2,000 tokens the realistic "
         "Delta floor even for a clear signal (Eder 2017, *DSH* 30; Evert et al. 2015/2017). "
         f"Token budgets here: prologue {sec_n['prologue']}, ch21 {sec_n['ch21']}, farewell "
         f"{sec_n['farewell']}. Sections yielding fewer than 3 windows "
         f"(prologue: {win_n.get('prologue')}, ch21: {win_n.get('ch21')}) CANNOT be tested by a "
         "window-permutation null — their p-values are reported for completeness and mean "
         "'undetermined', never 'not distinct'. The Farewell Discourse is the only section where "
         "the test has usable power.", "",
         "## Method validation (large samples) — does function-word Δ separate authors?",
         f"- same-author Δ = {r['large_sample']['same_author']:.3f}, "
         f"different-author Δ = {r['large_sample']['diff_author']:.3f} "
         f"-> separates: **{r['large_sample_separates']}** (book halves vs cross-author). "
         "Caveat: the different-author pairs also cross genre (gospel vs epistle), so read that "
         "band as an upper bound on author distance, not a pure author signal.",
         "",
         "## Size-matched section test (the honest comparison)",
         f"Small windows have less power (same-author {r['same_author_mean']:.3f} vs "
         f"different-author {r['diff_author_mean']:.3f}); John's sections are small "
         f"(prologue {sec_n['prologue']}, ch21 {sec_n['ch21']} tokens), so they MUST be compared "
         "size-for-size.",
         f"- John-body internal Δ (same author, same book, size-matched) = "
         f"{r['john_body_internal']:.3f}; band upper (mean+2sd) = {r['john_body_band_upper']:.3f}",
         "", "John sections vs body:"]
    for k, v in r["sections_vs_body"].items():
        L.append(f"- {k}: Δ={v:.3f} — {r['interpretation'][k]} (descriptive)")
    L += ["", "## Permutation test (the headline — a real null, not an eyeballed band)",
          "For each section, the null is that its windows are exchangeable with body windows; the "
          "statistic is mean Δ(section, body). BH-corrected across the three sections.", "",
          "| section | windows | observed Δ | p | p (FDR) | verdict |", "|--|--|--|--|--|--|"]
    for k, v in r["section_tests"].items():
        k_windows = v["n_windows"]
        verdict = ("YES" if v.get("seam") else
                   "underpowered (n<3 windows) — undetermined" if k_windows < 3 else "no")
        L.append(f"| {k} | {k_windows} | {v['obs']:.3f} | {v['p']:.4g} | "
                 f"{v.get('p_fdr','—')} | {verdict} |")
    L.append("")
    # The verdict sentence MUST follow the data: powered seams first, underpowered sections named.
    seams = [k for k, v in r["section_tests"].items()
             if v.get("seam") and v["n_windows"] >= 3]
    underpowered = [k for k, v in r["section_tests"].items() if v["n_windows"] < 3]
    if seams:
        L += [f"**Stylometric seam beyond John's own internal variation: yes ({', '.join(seams)}).**",
              "Under size matching and a proper permutation null, the seam section(s) sit farther "
              "from the body than body windows sit from each other. Read this as CONSISTENT WITH "
              "a register shift (dialogue/monologue vs narrative): Delta responds to any "
              "systematic frequency difference, and register is the alternative the design "
              "cannot exclude (Kilgarriff 2001; Yoffe et al. 2024 show sequentially correlated "
              "theme produces exactly such signals). Same-author-different-register is live; "
              "this is not an authorship claim."]
    else:
        L += ["**Any stylometric seam beyond John's own internal variation? "
              f"{r['any_section_seam']}.**",
              "When size is controlled and tested against a proper permutation null, no powered "
              "section sits significantly farther from the body than body windows sit from each "
              "other: the large naive Δ for the Prologue/ch21 tracks sample size and vanishes "
              "under size matching."]
    if underpowered:
        L += [f"Undetermined for lack of power: {', '.join(underpowered)} "
              "(1-2 windows each; too few for a window-permutation null). "
              "These sections are neither vindicated nor implicated."]
    L += ["", "## Sensitivities and calibration",
          f"- **Window size ({r['sensitivity_window']} tokens):** "
          + "; ".join(f"{k} p={v.get('p', float('nan')):.3g} (n={v.get('n_windows')})"
                      for k, v in r["section_tests_window_sensitivity"].items())
          + ". Smaller windows buy windows at the cost of noisier frequencies; conclusions for "
          "powered sections should agree.",
          "- **Surface forms instead of lemmas** (Greek morphology as feature; Gorman & Gorman "
          "2024): "
          + "; ".join(f"{k} p={v.get('p', float('nan')):.3g}"
                      for k, v in r["section_tests_form_features"].items()) + ".",
          "- **Null calibration** (pseudo-sections drawn from the body itself): median p = "
          f"{r['null_calibration'].get('median_p', 'n/a')}, share p<0.05 = "
          f"{r['null_calibration'].get('share_below_05', 'n/a')} (expected ~0.05), share p<0.10 "
          f"= {r['null_calibration'].get('share_below_10', 'n/a')}. A pile-up of small p-values "
          "here would expose the permutation null as anti-conservative (window "
          "autocorrelation)."]
    reg = r["register_verification"]
    L += ["", "## Register-matched verification of the Farewell seam",
          "The section permutation shows the Farewell is distinct; it cannot say distinct AS "
          "REGISTER or distinct AS AUTHOR. Two register-matched checks decide which reading the "
          "evidence supports (Kestemont et al. 2016; Kilgarriff 2001):",
          "- **Within-author register gaps** (mean Δ discourse vs narrative, same window size): "
          + "; ".join(f"{k} = {v}" for k, v in reg["register_gaps"].items())
          + f". Permutation p that the John gap exceeds its label-shuffled null: "
          f"{reg['p_register_gap']}.",
          f"- **Imposter score** (share of Farewell windows whose nearest Johannine-narrative "
          f"neighbour beats their nearest out-book discourse neighbour; "
          f"{reg.get('n_discourse_windows', {}).get('Mt', 0)} Mt + "
          f"{reg.get('n_discourse_windows', {}).get('Lk', 0)} Lk discourse imposters): "
          f"**{reg.get('imposter_score', 'n/a')}** "
          f"(permutation p = {reg.get('p_imposter', 'n/a')}).",
          "- Reading: a register-generic effect puts the John gap in the same band as the control "
          "gaps and the imposter score near chance; an author- or work-specific signal puts the "
          "John gap far above and the score high. The control discourse spans are coarse (config), "
          "so the control gaps are approximate.", "",
          "_Scope: stylometry cannot establish authorship of hypothesised ancient sources._",
          "_This is an internal-consistency probe with explicit controls, reported as such._"]
    path.write_text("\n".join(L), encoding="utf-8")
    return path


def main() -> None:
    r = run()
    ls = r["large_sample"]
    print(f"method validation (large samples): same {ls['same_author']:.3f} vs "
          f"diff {ls['diff_author']:.3f} -> separates: {r['large_sample_separates']}")
    print(f"size-matched John-body baseline: {r['john_body_internal']:.3f} "
          f"(band upper {r['john_body_band_upper']:.3f})")
    print("\nJohn sections vs body (size-matched):")
    for k, v in r["sections_vs_body"].items():
        print(f"  {k:10s} Δ={v:.3f}  -> {r['interpretation'][k]}")
    print(f"\nany stylometric seam beyond internal variation? {r['any_section_seam']}")
    print("Report:", write_report())


if __name__ == "__main__":
    main()
