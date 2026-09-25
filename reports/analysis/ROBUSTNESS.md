# Robustness / stability of the findings

Bootstrap B=500 (seeded). **Overall robust: True**

## 1. Bootstrap CIs on chapter instability (within-chapter unit resampling)
- ch21's 95% CI upper bound reaches the gospel median (ch21 is low on average but not statistically separated from mid-gospel chapters under within-chapter resampling).
- Reconciling the two ch21 statements: the CI test is the strict one (fails: upper bound vs median); the rank test (section 2) only asks whether ch21 sits in the bottom third under each family drop (holds). The reportable claim is therefore: ch21 is among the most stable chapters on the point estimate, low in rank under every family drop, and not statistically separated from the mid-gospel level under resampling.

## 2. Leave-one-family-out (Spearman of chapter map vs full)
- drop Byz: ρ=0.884
- drop f1: ρ=0.991
- drop f13: ρ=0.986
- drop Alexandrian: ρ=0.983
- drop other: ρ=0.994
- min ρ = 0.884 (≥0.8 ⇒ not driven by any single family); ch21 stays low: True; ch19 stays high: True

## 3. Confound coefficients (unrestricted wild cluster bootstrap, 95% CI)
y* = fitted + v·resid with Rademacher v at the CHAPTER level: the resampled coefficient distribution is centred on the estimate and preserves within-chapter dependence; every draw yields an estimate (the previous cross-chapter case resample discarded every draw that missed chapter 1 — a selected subset).
- Synoptic parallels: CI (0.0129, 0.0488) — robustly positive: True (the indicator spans 8+ chapters, where the design is sound).
- Prologue: NO bootstrap CI is published. With a single treated chapter the residual-perturbation CI is degenerate-tight around the point estimate (within-cluster residual means are identically zero by the first-order conditions), i.e. it would manufacture false precision in either direction. The Prologue claim rests on the effect size (β≈-0.09), the cluster-robust t (itself leaning on one cluster — read with the single-cluster caveat), and the leave-one-family map stability above.
- refits: 500 succeeded, 0 failed and were dropped from the CI (a high failure count would make the CI a selected subset).

## 4. Confidence-flag stability under membership perturbation
The 'weighed' inputs depend on family labels, and the 'Byz' label is the computed non-outlier mass (only partly verified). Each draw reclassifies individual Byz / 'other' witnesses into the other bucket with probability 0.05 (B=2000, labels of published provenance held fixed) and recomputes the effective-family count and the low-confidence flag.
- verses flagged at baseline: 63 of 879; mean flagged under perturbation: 42.3
- verses whose flag EVER flips: 3.19%
- median |Δ effective families| = 0.157 (95th pct 0.302)