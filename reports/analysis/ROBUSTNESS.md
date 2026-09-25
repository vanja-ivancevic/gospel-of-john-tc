# Robustness / stability of the findings

Bootstrap B=500 (seeded). **Overall robust: True**

## 1. Bootstrap CIs on chapter instability
- Ch21 family-instability 95% CI upper bound below gospel median? **False** (the 'ch21 not elevated' claim does NOT hold under resampling).

## 2. Leave-one-family-out (Spearman of chapter map vs full)
- drop Byz: ρ=0.884
- drop f1: ρ=0.991
- drop f13: ρ=0.986
- drop Alexandrian: ρ=0.983
- drop other: ρ=0.994
- min ρ = 0.884 (≥0.8 ⇒ not driven by any single family); ch21 stays low: True; ch19 stays high: True

## 3. Confound coefficients (cluster bootstrap by chapter, 95% CI)
- Prologue (between-family): CI (-0.1108, -0.0737) — robustly negative: True
- Synoptic parallels: CI (0.0019, 0.0487) — robustly positive: True
- refits: 320 succeeded, 0 failed and were dropped from the CI (a high failure count would make the CI a selected subset).