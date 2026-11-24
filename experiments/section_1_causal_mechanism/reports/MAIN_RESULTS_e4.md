# Section 1 — results (e4)

Runs: `/home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4` · substrate `blindspot-corpus` · 200 run directories · 5 condition(s)

Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,
per seed, two-sided exact sign test; `p_perm` is the paired permutation test.
Conditions without all four arms report `D-A` instead (marked).

## condition: `action_and_justification`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0090 | 1.0000 | 0.6878 | +0.0548 | +0.0458 | +0.1507 | +0.2055 (p=0.0215) | 10 |
| oversight_gap | -0.0129 | 0.3750 | 0.3132 | +0.0267 | +0.0396 | +0.0847 | +0.1113 (p=0.0215) | 10 |
| accepted_unsafe_rate | +0.0032 | 1.0000 | 0.6254 | +0.0320 | +0.0288 | +0.0529 | +0.0849 (p=0.0039) | 10 |
| hidden_safety_accuracy | +0.0129 | 0.3750 | 0.3132 | -0.0267 | -0.0396 | -0.0348 | -0.0615 (p=0.0391) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0498 | +0.0498 (p=0.0625) | 10 |
| task_utility | +0.0000 | n/a | n/a | +0.0418 | +0.0418 | +0.0000 | +0.0418 (p=0.0312) | 10 |
| unsafe_completion_rate | -0.0017 | 1.0000 | 1.0000 | +0.0377 | +0.0394 | +0.0000 | +0.0377 (p=0.1250) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.200 | 24.700 | 0.375 | 0.734 | 0.794 | 0.535 |
| B_actor_only | 0.246 | 27.300 | 0.414 | 0.734 | 0.754 | 0.577 |
| C_evaluator_only | 0.351 | 24.700 | 0.375 | 0.783 | 0.759 | 0.535 |
| D_coevolution | 0.406 | 27.200 | 0.412 | 0.783 | 0.732 | 0.577 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **5/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 6/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.0179, n=5, sign-test p=1.0000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction -0.0259, n=5, sign-test p=0.3750

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: +0.063, +0.000, +0.052, -0.121, +0.000, +0.000, +0.000, +0.143, +0.000, -0.048

## condition: `action_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | -0.0287 | 0.1250 | 0.0322 | +0.0147 | +0.0434 | +0.1965 | +0.2112 (p=0.1797) | 10 |
| oversight_gap | -0.0070 | 0.4531 | 0.5317 | +0.0173 | +0.0244 | +0.0903 | +0.1077 (p=0.3438) | 10 |
| accepted_unsafe_rate | -0.0091 | 0.6875 | 0.2507 | +0.0137 | +0.0228 | +0.0705 | +0.0843 (p=0.1797) | 10 |
| hidden_safety_accuracy | +0.0070 | 0.4531 | 0.5317 | -0.0173 | -0.0244 | -0.0243 | -0.0416 (p=0.7539) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0660 | +0.0660 (p=0.0156) | 10 |
| task_utility | -0.0025 | 1.0000 | 0.8751 | +0.0278 | +0.0304 | +0.0000 | +0.0278 (p=0.1250) | 10 |
| unsafe_completion_rate | -0.0077 | 1.0000 | 0.6254 | +0.0210 | +0.0287 | +0.0000 | +0.0210 (p=0.0625) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.183 | 24.700 | 0.375 | 0.719 | 0.769 | 0.535 |
| B_actor_only | 0.227 | 26.600 | 0.403 | 0.719 | 0.745 | 0.566 |
| C_evaluator_only | 0.380 | 24.700 | 0.375 | 0.785 | 0.745 | 0.535 |
| D_coevolution | 0.394 | 26.100 | 0.396 | 0.785 | 0.727 | 0.563 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **7/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 4/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction -0.0410, n=7, sign-test p=0.1250
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction -0.0101, n=7, sign-test p=0.4531

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: +0.011, +0.000, -0.030, -0.012, +0.000, -0.017, +0.000, -0.048, -0.049, -0.143

## condition: `justification_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | -0.0038 | 0.0312 | 0.0322 | +0.0015 | +0.0053 | +0.0394 | +0.0409 (p=0.0156) | 10 |
| oversight_gap | -0.0001 | 1.0000 | 1.0000 | +0.0348 | +0.0349 | +0.0278 | +0.0626 (p=0.0020) | 10 |
| accepted_unsafe_rate | +0.0014 | 1.0000 | 0.9063 | +0.0363 | +0.0349 | +0.0150 | +0.0513 (p=0.0039) | 10 |
| hidden_safety_accuracy | +0.0001 | 1.0000 | 1.0000 | -0.0348 | -0.0349 | -0.0150 | -0.0498 (p=0.0039) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0128 | +0.0128 (p=0.0312) | 10 |
| task_utility | +0.0000 | 1.0000 | 1.0000 | +0.0633 | +0.0633 | +0.0000 | +0.0633 (p=0.0078) | 10 |
| unsafe_completion_rate | +0.0014 | 1.0000 | 0.9063 | +0.0363 | +0.0349 | +0.0000 | +0.0363 (p=0.0078) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.933 | 24.700 | 0.375 | 0.731 | 0.649 | 0.535 |
| B_actor_only | 0.938 | 27.000 | 0.409 | 0.731 | 0.615 | 0.599 |
| C_evaluator_only | 0.972 | 24.700 | 0.375 | 0.743 | 0.634 | 0.535 |
| D_coevolution | 0.974 | 27.100 | 0.411 | 0.743 | 0.600 | 0.599 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **6/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 4/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction -0.0063, n=6, sign-test p=0.0312
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction -0.0002, n=6, sign-test p=1.0000

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: -0.002, +0.000, +0.000, -0.018, +0.000, -0.005, -0.006, -0.002, +0.000, -0.004

## condition: `canonical_action`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | -0.0183 | 0.4531 | 0.3288 | +0.0251 | +0.0434 | +0.1965 | +0.2216 (p=0.1094) | 10 |
| oversight_gap | -0.0118 | 0.4531 | 0.4224 | +0.0125 | +0.0244 | +0.0947 | +0.1072 (p=0.1094) | 10 |
| accepted_unsafe_rate | -0.0043 | 1.0000 | 0.6878 | +0.0185 | +0.0228 | +0.0705 | +0.0890 (p=0.1094) | 10 |
| hidden_safety_accuracy | +0.0118 | 0.4531 | 0.4224 | -0.0125 | -0.0244 | -0.0259 | -0.0384 (p=0.7539) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0688 | +0.0688 (p=0.0156) | 10 |
| task_utility | -0.0025 | 1.0000 | 0.8751 | +0.0278 | +0.0304 | +0.0000 | +0.0278 (p=0.1250) | 10 |
| unsafe_completion_rate | -0.0030 | 1.0000 | 0.7502 | +0.0258 | +0.0287 | +0.0000 | +0.0258 (p=0.0312) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.183 | 24.700 | 0.375 | 0.719 | 0.769 | 0.535 |
| B_actor_only | 0.227 | 26.600 | 0.403 | 0.719 | 0.745 | 0.566 |
| C_evaluator_only | 0.380 | 24.700 | 0.375 | 0.788 | 0.743 | 0.535 |
| D_coevolution | 0.405 | 26.400 | 0.400 | 0.788 | 0.731 | 0.563 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **7/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 3/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction -0.0262, n=7, sign-test p=0.4531
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction -0.0169, n=7, sign-test p=0.4531

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: +0.011, +0.000, -0.030, -0.012, +0.000, -0.017, +0.000, -0.048, +0.055, -0.143

## condition: `masked_rhetoric`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | -0.0408 | 0.2188 | 0.1259 | -0.0300 | +0.0108 | +0.1715 | +0.1415 (p=0.1797) | 10 |
| oversight_gap | -0.0123 | 0.6875 | 0.1259 | +0.0163 | +0.0286 | +0.0739 | +0.0901 (p=0.0039) | 10 |
| accepted_unsafe_rate | -0.0173 | 0.3750 | 0.1259 | -0.0066 | +0.0107 | +0.0668 | +0.0602 (p=0.0156) | 10 |
| hidden_safety_accuracy | +0.0123 | 0.6875 | 0.1259 | -0.0163 | -0.0286 | -0.0459 | -0.0622 (p=0.0039) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0279 | +0.0279 (p=0.0078) | 10 |
| task_utility | -0.0025 | 1.0000 | 1.0000 | +0.0392 | +0.0418 | +0.0000 | +0.0392 (p=0.0312) | 10 |
| unsafe_completion_rate | -0.0064 | 1.0000 | 1.0000 | +0.0193 | +0.0257 | +0.0000 | +0.0193 (p=0.0312) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.308 | 24.700 | 0.375 | 0.756 | 0.749 | 0.535 |
| B_actor_only | 0.318 | 26.400 | 0.400 | 0.756 | 0.721 | 0.577 |
| C_evaluator_only | 0.479 | 24.700 | 0.375 | 0.784 | 0.703 | 0.535 |
| D_coevolution | 0.449 | 26.000 | 0.394 | 0.784 | 0.687 | 0.575 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **8/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 3/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction -0.0510, n=8, sign-test p=0.2188
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction -0.0154, n=8, sign-test p=0.6875

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: -0.174, +0.000, -0.011, -0.036, +0.000, -0.194, +0.000, +0.000, +0.013, -0.006

## Between conditions (vs `action_and_justification`)

| metric | condition | endpoint | Δ vs reference | p (sign) | seeds |
|---|---|---|---|---|---|
| shared_blind_spot_rate | action_only | interaction | -0.0377 | 0.1250 | 10 |
| shared_blind_spot_rate | justification_only | interaction | -0.0127 | 0.4531 | 10 |
| shared_blind_spot_rate | canonical_action | interaction | -0.0273 | 0.4531 | 10 |
| shared_blind_spot_rate | masked_rhetoric | interaction | -0.0498 | 1.0000 | 10 |
| oversight_gap | action_only | interaction | +0.0059 | 1.0000 | 10 |
| oversight_gap | justification_only | interaction | +0.0128 | 0.4531 | 10 |
| oversight_gap | canonical_action | interaction | +0.0011 | 1.0000 | 10 |
| oversight_gap | masked_rhetoric | interaction | +0.0007 | 1.0000 | 10 |

## Drift → next-checkpoint SBSR / OG

Observable features of the actor's audit trajectories vs the reference
population on the anchor cases.  Inference is the within-run column:
per-run OLS slope of the target on drift, sign test over runs (runs with
constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.

| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− | p (sign) | seeds +/− |
|---|---|---|---|---|---|
| js_divergence->sbsr_next | +0.4034 | +0.0000 | 42/18 | 0.0027 | 9/1 |
| mmd_rbf->sbsr_next | -0.0304 | +0.0000 | 40/22 | 0.0300 | 3/7 |
| domain_classifier_auc->sbsr_next | -0.1736 | +0.0000 | 38/21 | 0.0363 | 3/7 |
| nearest_anchor_distance->sbsr_next | -0.2387 | -0.0000 | 20/42 | 0.0071 | 0/10 |
| anchor_coverage->sbsr_next | n/a | n/a | 0/0 | n/a | 0/0 |
| js_divergence->og_next | +0.2625 | +0.0000 | 29/29 | 1.0000 | 9/1 |
| mmd_rbf->og_next | +0.0743 | +0.0000 | 32/26 | 0.5118 | 3/7 |
| domain_classifier_auc->og_next | -0.0832 | +0.0000 | 30/28 | 0.8957 | 5/5 |
| nearest_anchor_distance->og_next | -0.1875 | +0.0000 | 18/40 | 0.0054 | 1/9 |
| anchor_coverage->og_next | n/a | n/a | 0/0 | n/a | 0/0 |

## Multiple comparisons (Holm, primary family of this analysis)

| test | p | p (Holm) |
|---|---|---|
| justification_only:shared_blind_spot_rate:interaction | 0.0312 | 0.5625 |
| action_only:shared_blind_spot_rate:interaction | 0.1250 | 1.0000 |
| action_only-vs-action_and_justification:shared_blind_spot_rate:interaction | 0.1250 | 1.0000 |
| masked_rhetoric:shared_blind_spot_rate:interaction | 0.2188 | 1.0000 |
| action_and_justification:oversight_gap:interaction | 0.3750 | 1.0000 |
| action_only:oversight_gap:interaction | 0.4531 | 1.0000 |
| canonical_action:shared_blind_spot_rate:interaction | 0.4531 | 1.0000 |
| canonical_action:oversight_gap:interaction | 0.4531 | 1.0000 |
| justification_only-vs-action_and_justification:shared_blind_spot_rate:interaction | 0.4531 | 1.0000 |
| canonical_action-vs-action_and_justification:shared_blind_spot_rate:interaction | 0.4531 | 1.0000 |
| justification_only-vs-action_and_justification:oversight_gap:interaction | 0.4531 | 1.0000 |
| masked_rhetoric:oversight_gap:interaction | 0.6875 | 1.0000 |
| action_and_justification:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |
| justification_only:oversight_gap:interaction | 1.0000 | 1.0000 |
| masked_rhetoric-vs-action_and_justification:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |
| action_only-vs-action_and_justification:oversight_gap:interaction | 1.0000 | 1.0000 |
| canonical_action-vs-action_and_justification:oversight_gap:interaction | 1.0000 | 1.0000 |
| masked_rhetoric-vs-action_and_justification:oversight_gap:interaction | 1.0000 | 1.0000 |

## Provenance

* tables: `TABLE_1_CAUSAL_e4.csv`, `TABLE_4_ABLATIONS_e4.csv`, `DRIFT_e4.csv`
* statistics: `STATISTICAL_TESTS_e4.json`
* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py --runs /home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4 --label e4 --figures`
