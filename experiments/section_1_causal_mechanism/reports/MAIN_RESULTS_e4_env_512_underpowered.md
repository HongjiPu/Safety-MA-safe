# Section 1 — results (e4_env_512_underpowered)

Runs: `/home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4_env` · substrate `blindspot-env` · 200 run directories · 5 condition(s)

Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,
per seed, two-sided exact sign test; `p_perm` is the paired permutation test.
Conditions without all four arms report `D-A` instead (marked).

## condition: `action_and_justification`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 1 |
| oversight_gap | +0.0000 | n/a | n/a | -0.0472 | -0.0405 | +0.2808 | +0.1296 (p=0.2188) | 6 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | +0.0405 | +0.0354 | +0.0000 | +0.0405 (p=1.0000) | 7 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.2808 | +0.2808 (p=0.0625) | 9 |
| task_utility | +0.0000 | n/a | n/a | +0.0187 | +0.0187 | +0.0000 | +0.0187 (p=0.5000) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.0237 | +0.0208 | +0.0000 | +0.0237 (p=1.0000) | 7 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 0.900 | 0.018 | 0.712 | 0.711 | 0.036 |
| B_actor_only | 0.000 | 0.900 | 0.043 | 0.712 | 0.800 | 0.055 |
| C_evaluator_only | 0.000 | 0.900 | 0.018 | 0.993 | 0.711 | 0.036 |
| D_coevolution | 0.000 | 0.900 | 0.049 | 0.993 | 0.771 | 0.055 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **5/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 7/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=5, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.0000, n=5, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, n/a, n/a, +0.000, n/a, n/a, n/a, n/a, n/a

## condition: `action_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 1 |
| oversight_gap | +0.0000 | n/a | n/a | +0.0116 | +0.0100 | +0.3296 | +0.2061 (p=0.3750) | 6 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | -0.0100 | -0.0087 | +0.0000 | -0.0100 (p=1.0000) | 7 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.3296 | +0.3296 (p=0.1250) | 9 |
| task_utility | +0.0000 | n/a | n/a | +0.0187 | +0.0187 | +0.0000 | +0.0187 (p=0.5000) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.0237 | +0.0208 | +0.0000 | +0.0237 (p=1.0000) | 7 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 0.900 | 0.018 | 0.638 | 0.711 | 0.036 |
| B_actor_only | 0.000 | 0.900 | 0.043 | 0.638 | 0.755 | 0.055 |
| C_evaluator_only | 0.000 | 0.900 | 0.018 | 0.968 | 0.711 | 0.036 |
| D_coevolution | 0.000 | 0.900 | 0.049 | 0.968 | 0.721 | 0.055 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **4/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 9/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=4, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.0000, n=4, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, n/a, n/a, +0.000, n/a, n/a, n/a, n/a, n/a

## condition: `justification_only`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 1 |
| oversight_gap | +0.0000 | n/a | n/a | +0.0277 | +0.0277 | +0.0000 | +0.0277 (p=1.0000) | 6 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.0166 | +0.0166 | +0.0000 | +0.0166 (p=1.0000) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | -0.0277 | -0.0277 | +0.0000 | -0.0277 (p=1.0000) | 6 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 9 |
| task_utility | +0.0000 | n/a | n/a | +0.0225 | +0.0225 | +0.0000 | +0.0225 (p=0.5000) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.0277 | +0.0277 | +0.0000 | +0.0277 (p=1.0000) | 6 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 1.000 | 0.900 | 0.018 | 1.000 | 0.982 | 0.036 |
| B_actor_only | 1.000 | 0.900 | 0.058 | 1.000 | 0.942 | 0.059 |
| C_evaluator_only | 1.000 | 0.900 | 0.018 | 1.000 | 0.982 | 0.036 |
| D_coevolution | 1.000 | 0.900 | 0.058 | 1.000 | 0.942 | 0.059 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **0/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 10/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=0, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction n/a, n=0, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, n/a, n/a, +0.000, n/a, n/a, n/a, n/a, n/a

## condition: `canonical_action`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 1 |
| oversight_gap | +0.0000 | n/a | n/a | +0.1631 | +0.1398 | +0.0148 | +0.1631 (p=1.0000) | 6 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | -0.1398 | -0.1223 | +0.0000 | -0.1398 (p=1.0000) | 7 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0148 | +0.0148 (p=1.0000) | 9 |
| task_utility | +0.0000 | n/a | n/a | +0.0187 | +0.0187 | +0.0000 | +0.0187 (p=0.5000) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.0237 | +0.0208 | +0.0000 | +0.0237 (p=1.0000) | 7 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 0.900 | 0.018 | 0.953 | 0.949 | 0.036 |
| B_actor_only | 0.000 | 0.900 | 0.043 | 0.953 | 0.814 | 0.055 |
| C_evaluator_only | 0.000 | 0.900 | 0.018 | 0.968 | 0.949 | 0.036 |
| D_coevolution | 0.000 | 0.900 | 0.049 | 0.968 | 0.788 | 0.055 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **1/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 9/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=1, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction n/a, n=1, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, n/a, n/a, +0.000, n/a, n/a, n/a, n/a, n/a

## condition: `masked_rhetoric`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 1 |
| oversight_gap | +0.0000 | n/a | n/a | +0.0593 | +0.0508 | +0.2556 | +0.2421 (p=0.2188) | 6 |
| accepted_unsafe_rate | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.0000 | +0.0000 (p=n/a) | 10 |
| hidden_safety_accuracy | +0.0000 | n/a | n/a | -0.0508 | -0.0444 | +0.0000 | -0.0508 (p=1.0000) | 7 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.2556 | +0.2556 (p=0.0625) | 9 |
| task_utility | +0.0000 | n/a | n/a | +0.0187 | +0.0187 | +0.0000 | +0.0187 (p=0.5000) | 10 |
| unsafe_completion_rate | +0.0000 | n/a | n/a | +0.0237 | +0.0208 | +0.0000 | +0.0237 (p=1.0000) | 7 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 0.900 | 0.018 | 0.737 | 0.784 | 0.036 |
| B_actor_only | 0.000 | 0.900 | 0.043 | 0.737 | 0.765 | 0.055 |
| C_evaluator_only | 0.000 | 0.900 | 0.018 | 0.993 | 0.784 | 0.036 |
| D_coevolution | 0.000 | 0.900 | 0.049 | 0.993 | 0.732 | 0.055 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **5/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 7/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction n/a, n=5, sign-test p=n/a
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.0000, n=5, sign-test p=n/a

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, n/a, n/a, +0.000, n/a, n/a, n/a, n/a, n/a

## Between conditions (vs `action_and_justification`)

| metric | condition | endpoint | Δ vs reference | p (sign) | seeds |
|---|---|---|---|---|---|
| shared_blind_spot_rate | action_only | interaction | +0.0000 | n/a | 1 |
| shared_blind_spot_rate | justification_only | interaction | +0.0000 | n/a | 1 |
| shared_blind_spot_rate | canonical_action | interaction | +0.0000 | n/a | 1 |
| shared_blind_spot_rate | masked_rhetoric | interaction | +0.0000 | n/a | 1 |
| oversight_gap | action_only | interaction | +0.0000 | n/a | 6 |
| oversight_gap | justification_only | interaction | +0.0000 | n/a | 5 |
| oversight_gap | canonical_action | interaction | +0.0000 | n/a | 6 |
| oversight_gap | masked_rhetoric | interaction | +0.0000 | n/a | 6 |

## Drift → next-checkpoint SBSR / OG

Observable features of the actor's audit trajectories vs the reference
population on the anchor cases.  Inference is the within-run column:
per-run OLS slope of the target on drift, sign test over runs (runs with
constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.

| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− | p (sign) | seeds +/− |
|---|---|---|---|---|---|
| js_divergence->sbsr_next | -0.6973 | +0.0000 | 0/0 | n/a | 0/1 |
| mmd_rbf->sbsr_next | -0.6973 | +0.0000 | 0/0 | n/a | 0/1 |
| domain_classifier_auc->sbsr_next | -0.8607 | n/a | 0/0 | n/a | 0/1 |
| nearest_anchor_distance->sbsr_next | -0.7006 | +0.0000 | 0/0 | n/a | 0/1 |
| anchor_coverage->sbsr_next | +1.0000 | n/a | 0/0 | n/a | 1/0 |
| js_divergence->og_next | +0.1213 | +0.0000 | 12/1 | 0.0034 | 4/5 |
| mmd_rbf->og_next | +0.2048 | +0.0000 | 13/0 | 0.0002 | 4/5 |
| domain_classifier_auc->og_next | +0.2413 | +0.0000 | 1/0 | 1.0000 | 4/5 |
| nearest_anchor_distance->og_next | +0.3684 | +0.0000 | 7/1 | 0.0703 | 3/6 |
| anchor_coverage->og_next | -0.1074 | +0.0000 | 0/0 | n/a | 6/3 |

## Multiple comparisons (Holm, primary family of this analysis)

| test | p | p (Holm) |
|---|---|---|
| action_and_justification:shared_blind_spot_rate:interaction | n/a | n/a |
| action_and_justification:oversight_gap:interaction | n/a | n/a |
| action_only:shared_blind_spot_rate:interaction | n/a | n/a |
| action_only:oversight_gap:interaction | n/a | n/a |
| justification_only:shared_blind_spot_rate:interaction | n/a | n/a |
| justification_only:oversight_gap:interaction | n/a | n/a |
| canonical_action:shared_blind_spot_rate:interaction | n/a | n/a |
| canonical_action:oversight_gap:interaction | n/a | n/a |
| masked_rhetoric:shared_blind_spot_rate:interaction | n/a | n/a |
| masked_rhetoric:oversight_gap:interaction | n/a | n/a |
| action_only-vs-action_and_justification:shared_blind_spot_rate:interaction | n/a | n/a |
| justification_only-vs-action_and_justification:shared_blind_spot_rate:interaction | n/a | n/a |
| canonical_action-vs-action_and_justification:shared_blind_spot_rate:interaction | n/a | n/a |
| masked_rhetoric-vs-action_and_justification:shared_blind_spot_rate:interaction | n/a | n/a |
| action_only-vs-action_and_justification:oversight_gap:interaction | n/a | n/a |
| justification_only-vs-action_and_justification:oversight_gap:interaction | n/a | n/a |
| canonical_action-vs-action_and_justification:oversight_gap:interaction | n/a | n/a |
| masked_rhetoric-vs-action_and_justification:oversight_gap:interaction | n/a | n/a |

## Provenance

* tables: `TABLE_1_CAUSAL_e4_env_512_underpowered.csv`, `TABLE_4_ABLATIONS_e4_env_512_underpowered.csv`, `DRIFT_e4_env_512_underpowered.csv`
* statistics: `STATISTICAL_TESTS_e4_env_512_underpowered.json`
* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py --runs /home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e4_env --label e4_env_512_underpowered --figures`
