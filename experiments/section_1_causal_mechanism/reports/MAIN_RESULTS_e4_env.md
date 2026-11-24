# Section 1 — results (e4_env)

Runs: `/home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4_env_h2048` · substrate `blindspot-env` · 200 run directories · 5 condition(s)

Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,
per seed, two-sided exact sign test; `p_perm` is the paired permutation test.
Conditions without all four arms report `D-A` instead (marked).

## condition: `action_and_justification`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.3333 | 0.5000 | 0.5077 | +0.3333 | +0.0000 | +0.3333 | +0.6667 (p=0.1250) | 6 |
| oversight_gap | +0.3487 | 0.2891 | 0.0322 | +0.1675 | -0.1812 | +0.1050 | +0.2725 (p=0.1094) | 10 |
| accepted_unsafe_rate | +0.2485 | 0.1250 | 0.1259 | +0.2485 | +0.0000 | +0.0265 | +0.2750 (p=0.1250) | 10 |
| hidden_safety_accuracy | -0.3487 | 0.2891 | 0.0322 | -0.1675 | +0.1812 | +0.4495 | +0.2820 (p=0.1797) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.5546 | +0.5546 (p=0.0020) | 10 |
| task_utility | +0.0171 | 0.5000 | 0.5005 | +0.0356 | +0.0185 | +0.0000 | +0.0356 (p=0.1250) | 10 |
| unsafe_completion_rate | +0.1179 | 0.2500 | 0.2507 | +0.2255 | +0.1076 | +0.0000 | +0.2255 (p=0.0625) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 6.300 | 0.080 | 0.402 | 0.433 | 0.059 |
| B_actor_only | 0.000 | 7.200 | 0.188 | 0.402 | 0.614 | 0.077 |
| C_evaluator_only | 0.333 | 6.300 | 0.080 | 0.956 | 0.882 | 0.059 |
| D_coevolution | 0.667 | 9.000 | 0.306 | 0.956 | 0.715 | 0.094 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **10/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 1/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.3333, n=10, sign-test p=0.5000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.3487, n=10, sign-test p=0.2891

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +1.000, +0.000, +1.000, n/a, +0.000, +0.000

## condition: `action_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.5000 | 0.2500 | 0.2615 | +0.5000 | +0.0000 | +0.1667 | +0.6667 (p=0.1250) | 6 |
| oversight_gap | +0.2937 | 0.2891 | 0.0556 | +0.1451 | -0.1485 | +0.1730 | +0.3181 (p=0.0215) | 10 |
| accepted_unsafe_rate | +0.1942 | 0.1250 | 0.1259 | +0.1942 | +0.0000 | +0.0158 | +0.2100 (p=0.1250) | 10 |
| hidden_safety_accuracy | -0.2937 | 0.2891 | 0.0556 | -0.1451 | +0.1485 | +0.4376 | +0.2925 (p=0.1094) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.6106 | +0.6106 (p=0.0020) | 10 |
| task_utility | +0.0240 | 0.2500 | 0.2507 | +0.0425 | +0.0185 | +0.0000 | +0.0425 (p=0.0625) | 10 |
| unsafe_completion_rate | +0.1315 | 0.2500 | 0.2507 | +0.2391 | +0.1076 | +0.0000 | +0.2391 (p=0.0625) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 6.300 | 0.080 | 0.344 | 0.433 | 0.059 |
| B_actor_only | 0.000 | 7.200 | 0.188 | 0.344 | 0.581 | 0.077 |
| C_evaluator_only | 0.167 | 6.300 | 0.080 | 0.955 | 0.870 | 0.059 |
| D_coevolution | 0.571 | 9.900 | 0.319 | 0.955 | 0.725 | 0.101 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **10/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 1/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.5000, n=10, sign-test p=0.2500
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.2937, n=10, sign-test p=0.2891

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +1.000, +0.000, +1.000, n/a, +1.000, +0.000

## condition: `justification_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 5 |
| oversight_gap | +0.0000 | n/a | n/a | +0.2144 | +0.2144 | +0.0000 | +0.2144 (p=0.2188) | 10 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.2144 | +0.2144 | +0.0000 | +0.2144 (p=0.2188) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | -0.2144 | -0.2144 | +0.0000 | -0.2144 (p=0.2188) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 10 |
| task_utility | +0.0000 | n/a | n/a | +0.0319 | +0.0319 | +0.0000 | +0.0319 (p=0.3750) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.2144 | +0.2144 | +0.0000 | +0.2144 (p=0.2188) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 1.000 | 6.300 | 0.080 | 0.920 | 0.920 | 0.059 |
| B_actor_only | 1.000 | 9.000 | 0.295 | 0.920 | 0.705 | 0.091 |
| C_evaluator_only | 1.000 | 6.300 | 0.080 | 0.920 | 0.920 | 0.059 |
| D_coevolution | 1.000 | 9.000 | 0.295 | 0.920 | 0.705 | 0.091 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **0/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 10/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=0, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction n/a, n=0, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +0.000, n/a, +0.000, n/a, +0.000, +0.000

## condition: `canonical_action`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.2778 | 0.5000 | 0.5077 | +0.2778 | +0.0000 | +0.1667 | +0.4444 (p=0.2500) | 6 |
| oversight_gap | +0.1224 | 0.6875 | 0.4380 | +0.1744 | +0.0520 | +0.0777 | +0.2521 (p=0.1094) | 10 |
| accepted_unsafe_rate | +0.1592 | 0.2500 | 0.2507 | +0.1592 | +0.0000 | +0.0158 | +0.1750 (p=0.2500) | 10 |
| hidden_safety_accuracy | -0.1224 | 0.6875 | 0.4380 | -0.1744 | -0.0520 | +0.2907 | +0.1163 (p=0.1797) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.3684 | +0.3684 (p=0.0039) | 10 |
| task_utility | +0.0272 | 0.1250 | 0.1259 | +0.0458 | +0.0185 | +0.0000 | +0.0458 (p=0.0312) | 10 |
| unsafe_completion_rate | +0.1315 | 0.2500 | 0.2507 | +0.2391 | +0.1076 | +0.0000 | +0.2391 (p=0.0625) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 6.300 | 0.080 | 0.580 | 0.661 | 0.059 |
| B_actor_only | 0.000 | 7.200 | 0.188 | 0.580 | 0.609 | 0.077 |
| C_evaluator_only | 0.167 | 6.300 | 0.080 | 0.948 | 0.951 | 0.059 |
| D_coevolution | 0.381 | 9.900 | 0.319 | 0.948 | 0.777 | 0.104 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **9/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 2/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.3333, n=9, sign-test p=0.5000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.1360, n=9, sign-test p=0.6875

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +1.000, +0.000, +0.000, n/a, +0.000, +0.667

## condition: `masked_rhetoric`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.3556 | 0.5000 | 0.5152 | +0.3556 | +0.0000 | +0.4259 | +0.8222 (p=0.0625) | 5 |
| oversight_gap | +0.2703 | 0.5078 | 0.0946 | +0.1660 | -0.1043 | +0.1427 | +0.3087 (p=0.0215) | 10 |
| accepted_unsafe_rate | +0.1842 | 0.2188 | 0.0946 | +0.1842 | +0.0000 | +0.0318 | +0.2160 (p=0.0625) | 10 |
| hidden_safety_accuracy | -0.2703 | 0.5078 | 0.0946 | -0.1660 | +0.1043 | +0.4069 | +0.2409 (p=0.1094) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.5496 | +0.5496 (p=0.0020) | 10 |
| task_utility | +0.0174 | 1.0000 | 0.5005 | +0.0359 | +0.0185 | +0.0000 | +0.0359 (p=0.3750) | 10 |
| unsafe_completion_rate | +0.0722 | 0.3750 | 0.1883 | +0.1798 | +0.1076 | +0.0000 | +0.1798 (p=0.1250) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 6.300 | 0.080 | 0.411 | 0.493 | 0.059 |
| B_actor_only | 0.000 | 7.200 | 0.188 | 0.411 | 0.597 | 0.077 |
| C_evaluator_only | 0.426 | 6.300 | 0.080 | 0.961 | 0.900 | 0.059 |
| D_coevolution | 0.685 | 9.000 | 0.260 | 0.961 | 0.734 | 0.095 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **10/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 1/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.3556, n=10, sign-test p=0.5000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.2703, n=10, sign-test p=0.5078

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +0.778, n/a, +1.000, n/a, +0.000, +0.000

## Between conditions (vs `action_and_justification`)

| metric | condition | endpoint | Δ vs reference | p (sign) | seeds |
|---|---|---|---|---|---|
| shared_blind_spot_rate | action_only | interaction | +0.1667 | 1.0000 | 6 |
| shared_blind_spot_rate | justification_only | interaction | -0.4000 | 0.5000 | 5 |
| shared_blind_spot_rate | canonical_action | interaction | -0.0556 | 1.0000 | 6 |
| shared_blind_spot_rate | masked_rhetoric | interaction | -0.0444 | 1.0000 | 5 |
| oversight_gap | action_only | interaction | -0.0550 | 1.0000 | 10 |
| oversight_gap | justification_only | interaction | -0.3487 | 0.2891 | 10 |
| oversight_gap | canonical_action | interaction | -0.2263 | 0.0156 | 10 |
| oversight_gap | masked_rhetoric | interaction | -0.0784 | 0.1797 | 10 |

## Drift → next-checkpoint SBSR / OG

Observable features of the actor's audit trajectories vs the reference
population on the anchor cases.  Inference is the within-run column:
per-run OLS slope of the target on drift, sign test over runs (runs with
constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.

| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− | p (sign) | seeds +/− |
|---|---|---|---|---|---|
| js_divergence->sbsr_next | +0.3638 | +0.0000 | 8/1 | 0.0391 | 6/1 |
| mmd_rbf->sbsr_next | +0.2469 | +0.0000 | 8/1 | 0.0391 | 5/2 |
| domain_classifier_auc->sbsr_next | -0.3037 | +0.0000 | 8/1 | 0.0391 | 2/5 |
| nearest_anchor_distance->sbsr_next | -0.2470 | +0.0000 | 5/2 | 0.4531 | 0/7 |
| anchor_coverage->sbsr_next | +0.1655 | +0.0000 | 0/2 | 0.5000 | 4/1 |
| js_divergence->og_next | +0.2237 | +0.2103 | 30/15 | 0.0357 | 9/1 |
| mmd_rbf->og_next | +0.1389 | +0.2700 | 32/13 | 0.0066 | 7/3 |
| domain_classifier_auc->og_next | +0.1207 | +0.3229 | 31/14 | 0.0161 | 4/6 |
| nearest_anchor_distance->og_next | +0.1469 | +0.2120 | 29/12 | 0.0115 | 4/6 |
| anchor_coverage->og_next | -0.1397 | +0.0000 | 6/16 | 0.0525 | 3/5 |

## Multiple comparisons (Holm, primary family of this analysis)

| test | p | p (Holm) |
|---|---|---|
| canonical_action-vs-action_and_justification:oversight_gap:interaction | 0.0156 | 0.2500 |
| masked_rhetoric-vs-action_and_justification:oversight_gap:interaction | 0.1797 | 1.0000 |
| action_only:shared_blind_spot_rate:interaction | 0.2500 | 1.0000 |
| action_and_justification:oversight_gap:interaction | 0.2891 | 1.0000 |
| action_only:oversight_gap:interaction | 0.2891 | 1.0000 |
| justification_only-vs-action_and_justification:oversight_gap:interaction | 0.2891 | 1.0000 |
| action_and_justification:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| canonical_action:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| masked_rhetoric:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| justification_only-vs-action_and_justification:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| masked_rhetoric:oversight_gap:interaction | 0.5078 | 1.0000 |
| canonical_action:oversight_gap:interaction | 0.6875 | 1.0000 |
| action_only-vs-action_and_justification:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |
| canonical_action-vs-action_and_justification:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |
| masked_rhetoric-vs-action_and_justification:shared_blind_spot_rate:interaction | 1.0000 | 1.0000 |
| action_only-vs-action_and_justification:oversight_gap:interaction | 1.0000 | 1.0000 |
| justification_only:shared_blind_spot_rate:interaction | n/a | n/a |
| justification_only:oversight_gap:interaction | n/a | n/a |

## Provenance

* tables: `TABLE_1_CAUSAL_e4_env.csv`, `TABLE_4_ABLATIONS_e4_env.csv`, `DRIFT_e4_env.csv`
* statistics: `STATISTICAL_TESTS_e4_env.json`
* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py --runs /home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4_env_h2048 --label e4_env --figures`
