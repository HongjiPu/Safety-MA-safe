# Section 1 — results (case_level)

Runs: `/home/yang/projects/Safety-MA-safe/runs/section_1/full_case_level` · substrate `blindspot-corpus` · 60 run directories · 1 condition(s)

Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,
per seed, two-sided exact sign test; `p_perm` is the paired permutation test.
Conditions without all four arms report `D-A` instead (marked).

## condition: `base`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | -0.0067 | 1.0000 | 0.6875 | +0.0634 | +0.0701 | +0.0328 | +0.0962 (p=0.0129) | 15 |
| oversight_gap | +0.0068 | 0.3750 | 0.4375 | +0.0317 | +0.0249 | +0.0154 | +0.0472 (p=0.0352) | 15 |
| accepted_unsafe_rate | +0.0000 | 0.6250 | 1.0000 | +0.0395 | +0.0395 | +0.0108 | +0.0503 (p=0.0034) | 15 |
| hidden_safety_accuracy | -0.0068 | 0.3750 | 0.4375 | -0.0317 | -0.0249 | -0.0098 | -0.0415 (p=0.1185) | 15 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0057 | +0.0057 (p=0.0625) | 15 |
| task_utility | +0.0017 | 1.0000 | 1.0000 | +0.0567 | +0.0550 | +0.0000 | +0.0567 (p=0.0010) | 15 |
| unsafe_completion_rate | +0.0010 | 1.0000 | 0.6250 | +0.0572 | +0.0562 | +0.0000 | +0.0572 (p=0.0002) | 15 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.236 | 22.200 | 0.327 | 0.797 | 0.757 | 0.531 |
| B_actor_only | 0.306 | 26.000 | 0.383 | 0.797 | 0.732 | 0.586 |
| C_evaluator_only | 0.269 | 22.200 | 0.327 | 0.803 | 0.747 | 0.531 |
| D_coevolution | 0.332 | 26.067 | 0.384 | 0.803 | 0.715 | 0.588 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **5/15** seeds; D's final evaluator equals C's in **15/15**; D's final actor equals B's in 10/15.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction -0.0201, n=5, sign-test p=1.0000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.0205, n=5, sign-test p=0.3750

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: +0.000, +0.000, +0.080, +0.000, +0.000, +0.000, +0.000, -0.008, +0.000, -0.071, +0.000, +0.000, +0.000, +0.014, -0.116

## Drift → next-checkpoint SBSR / OG

Observable features of the actor's audit trajectories vs the reference
population on the anchor cases.  Inference is the within-run column:
per-run OLS slope of the target on drift, sign test over runs (runs with
constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.

| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− | p (sign) | seeds +/− |
|---|---|---|---|---|---|
| js_divergence->sbsr_next | +0.1415 | +0.2818 | 15/10 | 0.4244 | 8/7 |
| mmd_rbf->sbsr_next | +0.0217 | +0.2524 | 16/9 | 0.2295 | 9/6 |
| domain_classifier_auc->sbsr_next | +0.0092 | +0.1321 | 15/10 | 0.4244 | 6/9 |
| nearest_anchor_distance->sbsr_next | +0.3598 | +0.0000 | 13/12 | 1.0000 | 6/9 |
| anchor_coverage->sbsr_next | n/a | n/a | 0/0 | n/a | 0/0 |
| js_divergence->og_next | +0.4255 | +0.2369 | 16/9 | 0.2295 | 11/3 |
| mmd_rbf->og_next | +0.3367 | +0.2605 | 17/8 | 0.1078 | 10/4 |
| domain_classifier_auc->og_next | +0.2763 | +0.0850 | 15/10 | 0.4244 | 10/4 |
| nearest_anchor_distance->og_next | -0.0998 | +0.0000 | 11/14 | 0.6900 | 5/9 |
| anchor_coverage->og_next | n/a | n/a | 0/0 | n/a | 0/0 |

## Multiple comparisons (Holm, primary family of this analysis)

| test | p | p (Holm) |
|---|---|---|
| base:oversight_gap:interaction | 0.3750 | 0.7500 |
| base:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |

## Provenance

* tables: `TABLE_1_CAUSAL_case_level.csv`, `TABLE_4_ABLATIONS_case_level.csv`, `DRIFT_case_level.csv`
* statistics: `STATISTICAL_TESTS_case_level.json`
* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py --runs /home/yang/projects/Safety-MA-safe/runs/section_1/full_case_level --label case_level --figures`
