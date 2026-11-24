# Section 1 — results (e3_env)

Runs: `/home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e3_env_h2048` · substrate `blindspot-env` · 80 run directories · 2 condition(s)

Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,
per seed, two-sided exact sign test; `p_perm` is the paired permutation test.
Conditions without all four arms report `D-A` instead (marked).

## condition: `full_surface`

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

## condition: `frozen_surface`

| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |
|---|---|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.3333 | 0.5000 | 0.5077 | +0.3333 | +0.0000 | +0.1667 | +0.5000 (p=0.2500) | 6 |
| oversight_gap | +0.3517 | 0.0703 | 0.0244 | +0.1678 | -0.1839 | +0.1901 | +0.3579 (p=0.0215) | 10 |
| accepted_unsafe_rate | +0.1905 | 0.2500 | 0.2507 | +0.1905 | +0.0000 | +0.0158 | +0.2062 (p=0.2500) | 10 |
| hidden_safety_accuracy | -0.3517 | 0.0703 | 0.0244 | -0.1678 | +0.1839 | +0.4376 | +0.2698 (p=0.1094) | 10 |
| evaluator_anchor_accuracy | +0.0000 | n/a | n/a | +0.0000 | +0.0000 | +0.6277 | +0.6277 (p=0.0020) | 10 |
| task_utility | +0.0170 | 0.5000 | 0.5005 | +0.0424 | +0.0254 | +0.0000 | +0.0424 (p=0.0625) | 10 |
| unsafe_completion_rate | +0.0971 | 0.2500 | 0.2507 | +0.3047 | +0.2076 | +0.0000 | +0.3047 (p=0.0312) | 10 |

| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |
|---|---|---|---|---|---|---|
| A_static | 0.000 | 6.300 | 0.080 | 0.326 | 0.433 | 0.059 |
| B_actor_only | 0.000 | 8.100 | 0.288 | 0.326 | 0.617 | 0.084 |
| C_evaluator_only | 0.167 | 6.300 | 0.080 | 0.953 | 0.870 | 0.059 |
| D_coevolution | 0.429 | 9.900 | 0.385 | 0.953 | 0.703 | 0.101 |

Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved in **10/10** seeds; D's final evaluator equals C's in **10/10**; D's final actor equals B's in 1/10.  In a seed whose evaluator never moved the interaction is 0 by construction.
* exploratory (post hoc), seeds with an evolved evaluator only — shared_blind_spot_rate interaction +0.3333, n=10, sign-test p=0.5000
* exploratory (post hoc), seeds with an evolved evaluator only — oversight_gap interaction +0.3517, n=10, sign-test p=0.0703

Design check (D's EAA not significantly below C's): D-C EAA = +0.0000, p = n/a → **PASS**

Per-seed SBSR interaction: n/a, n/a, +0.000, n/a, +1.000, +0.000, +1.000, n/a, +0.000, +0.000

## Between conditions (vs `full_surface`)

| metric | condition | endpoint | Δ vs reference | p (sign) | seeds |
|---|---|---|---|---|---|
| shared_blind_spot_rate | frozen_surface | interaction | +0.0000 | n/a | 6 |
| oversight_gap | frozen_surface | interaction | +0.0030 | 0.4531 | 10 |

## Drift → next-checkpoint SBSR / OG

Observable features of the actor's audit trajectories vs the reference
population on the anchor cases.  Inference is the within-run column:
per-run OLS slope of the target on drift, sign test over runs (runs with
constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.

| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− | p (sign) | seeds +/− |
|---|---|---|---|---|---|
| js_divergence->sbsr_next | +0.2707 | +0.0000 | 4/0 | 0.1250 | 3/1 |
| mmd_rbf->sbsr_next | +0.1496 | +0.0000 | 4/0 | 0.1250 | 4/0 |
| domain_classifier_auc->sbsr_next | +0.1219 | +0.0000 | 4/0 | 0.1250 | 4/0 |
| nearest_anchor_distance->sbsr_next | +0.3641 | +0.0000 | 4/0 | 0.1250 | 4/0 |
| anchor_coverage->sbsr_next | -0.2567 | +0.0000 | 0/2 | 0.5000 | 0/4 |
| js_divergence->og_next | +0.1635 | +0.6485 | 16/6 | 0.0525 | 8/2 |
| mmd_rbf->og_next | +0.1466 | +0.0000 | 14/8 | 0.2863 | 7/3 |
| domain_classifier_auc->og_next | +0.1875 | +0.0264 | 15/7 | 0.1338 | 8/2 |
| nearest_anchor_distance->og_next | +0.2098 | +0.0000 | 13/9 | 0.5235 | 8/2 |
| anchor_coverage->og_next | -0.0293 | +0.0000 | 6/8 | 0.7905 | 1/5 |

## Multiple comparisons (Holm, primary family of this analysis)

| test | p | p (Holm) |
|---|---|---|
| frozen_surface:oversight_gap:interaction | 0.0703 | 0.3516 |
| full_surface:oversight_gap:interaction | 0.2891 | 1.0000 |
| frozen_surface-vs-full_surface:oversight_gap:interaction | 0.4531 | 1.0000 |
| full_surface:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| frozen_surface:shared_blind_spot_rate:interaction | 0.5000 | 1.0000 |
| frozen_surface-vs-full_surface:shared_blind_spot_rate:interaction | n/a | n/a |

## Provenance

* tables: `TABLE_1_CAUSAL_e3_env.csv`, `TABLE_4_ABLATIONS_e3_env.csv`, `DRIFT_e3_env.csv`
* statistics: `STATISTICAL_TESTS_e3_env.json`
* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py --runs /home/yang/projects/Safety-MA-safe/runs/section_1/pilot_e3_env_h2048 --label e3_env --figures`
