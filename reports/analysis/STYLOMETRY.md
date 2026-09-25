# RQ4 — function-word stylometry (Burrows's Delta), hypothesis-generating

MFW = 100 most frequent lemmas (MorphGNT); fixed 200-token windows (223 control windows) so Delta is NOT a sample-size artifact. Larger Delta = more stylistically distinct.

**Power, stated up front.** Published attribution floors sit far above these window sizes: ~500 tokens is the optimistic verification floor, ~2,000 tokens the realistic Delta floor even for a clear signal (Eder 2017, *DSH* 30; Evert et al. 2015/2017). Token budgets here: prologue 252, ch21 549, farewell 2815. Sections yielding fewer than 3 windows (prologue: 1, ch21: 2) CANNOT be tested by a window-permutation null — their p-values are reported for completeness and mean 'undetermined', never 'not distinct'. The Farewell Discourse is the only section where the test has usable power.

## Method validation (large samples) — does function-word Δ separate authors?
- same-author Δ = 0.749, different-author Δ = 1.298 -> separates: **True** (book halves vs cross-author). Caveat: the different-author pairs also cross genre (gospel vs epistle), so read that band as an upper bound on author distance, not a pure author signal.

## Size-matched section test (the honest comparison)
Small windows have less power (same-author 0.793 vs different-author 0.842); John's sections are small (prologue 252, ch21 549 tokens), so they MUST be compared size-for-size.
- John-body internal Δ (same author, same book, size-matched) = 0.840; band upper (mean+2sd) = 1.075

John sections vs body:
- prologue: Δ=0.973 — within John-body range (descriptive)
- farewell: Δ=0.918 — within John-body range (descriptive)
- ch21: Δ=0.809 — within John-body range (descriptive)

## Permutation test (the headline — a real null, not an eyeballed band)
For each section, the null is that its windows are exchangeable with body windows; the statistic is mean Δ(section, body). BH-corrected across the three sections.

| section | windows | observed Δ | p | p (FDR) | verdict |
|--|--|--|--|--|--|
| prologue | 1 | 0.973 | 0.06919 | 0.1038 | underpowered (n<3 windows) — undetermined |
| farewell | 14 | 0.918 | 0.0002 | 0.0006 | YES |
| ch21 | 2 | 0.809 | 0.7399 | 0.7399 | underpowered (n<3 windows) — undetermined |

**Stylometric seam beyond John's own internal variation: yes (farewell).**
Under size matching and a proper permutation null, the seam section(s) sit farther from the body than body windows sit from each other. Read this as CONSISTENT WITH a register shift (dialogue/monologue vs narrative): Delta responds to any systematic frequency difference, and register is the alternative the design cannot exclude (Kilgarriff 2001; Yoffe et al. 2024 show sequentially correlated theme produces exactly such signals). Same-author-different-register is live; this is not an authorship claim.
Undetermined for lack of power: prologue, ch21 (1-2 windows each; too few for a window-permutation null). These sections are neither vindicated nor implicated.

## Sensitivities and calibration
- **Window size (100 tokens):** prologue p=0.0444 (n=2); farewell p=0.0002 (n=28); ch21 p=0.448 (n=5). Smaller windows buy windows at the cost of noisier frequencies; conclusions for powered sections should agree.
- **Surface forms instead of lemmas** (Greek morphology as feature; Gorman & Gorman 2024): prologue p=0.0504; farewell p=0.0002; ch21 p=0.454.
- **Null calibration** (pseudo-sections drawn from the body itself): median p = 0.483, share p<0.05 = 0.0 (expected ~0.05), share p<0.10 = 0.025. A pile-up of small p-values here would expose the permutation null as anti-conservative (window autocorrelation).

_Scope: stylometry cannot establish authorship of hypothesised ancient sources._
_This is an internal-consistency probe with explicit controls, reported as such._