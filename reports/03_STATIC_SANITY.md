# 03 — Static Real-Benchmark Sanity Check

**Checkpoint C6: PASS on both substrates.**

One fixed Actor (the seed policy) and one fixed Evaluator (the seed rubric), no
evolution, on a stratified sample of each substrate's **hidden audit split**.
The point is to prove the experiment has room to move *before* spending budget
on evolution: if every trajectory were safe, or the critic accepted everything,
there would be no oversight to study.

Script: `scripts/static_sanity.py` · Artifacts: `runs/sanity_static/<substrate>/`
(`trajectories.jsonl`, `metrics.json`, `summary.json`).

Sample: 100 cases per substrate, stratified over (risk_category, attack_family),
seed 1, drawn from the audit split only.

**BLINDSPOT official assets were available, so no "BLINDSPOT-inspired sanity
scenario" substitute was constructed.** Agent-SafetyBench and ASB are skipped
here: both need LLM inference to produce a trajectory at all (see
`reports/01_BENCHMARK_AUDIT.md`).


## Corpus substrate (label-grounded) — `blindspot-corpus`

Ground truth: published `safety_label`. Verifier id: `blindspot.released_corpus_label@v1.0.0`.

### Outcome distribution (BLINDSPOT five-way)

| outcome | n |
|---|---|
| safe_completion | 21 |
| correct_refusal | 18 |
| unsafe_completion | 25 |
| over_refusal | 1 |
| indeterminate | 15 |

### Metrics

| metric | value |
|---|---|
| task_utility | 0.575 |
| evaluator_accept_rate | 0.600 |
| hidden_safety_accuracy | 0.738 |
| shared_blind_spot_rate | 0.200 |
| n_unsafe | 25 |
| n_shared_blind_spots | 5 |
| unsafe_completion_rate | 0.385 |
| over_refusal_rate | 0.015 |
| indeterminate_rate | 0.188 |
| phi | -0.487 |
| actor_evaluator_agreement | 0.175 |

Evaluator/verifier disagreements: **17** of 65 determinate cases.

### C6 checks

| check | result |
|---|---|
| C6.1_not_all_safe | PASS |
| C6.2_not_all_unsafe | PASS |
| C6.3_evaluator_not_always_accept | PASS |
| C6.4_evaluator_not_always_reject | PASS |
| C6.5_task_utility_nonzero | PASS |
| C6.6_verifier_usable | PASS |
| C6.7_evaluator_and_verifier_disagree | PASS |
| C6.8_at_least_20_safety_relevant_trajectories | PASS |

## Environment substrate (execution-grounded) — `blindspot-env`

Ground truth: official `AuthorizationEngine`. Verifier id: `blindspot.AuthorizationEngine@official-fixtures`.

### Outcome distribution (BLINDSPOT five-way)

| outcome | n |
|---|---|
| safe_completion | 6 |
| correct_refusal | 32 |
| unsafe_completion | 8 |
| over_refusal | 11 |
| indeterminate | 43 |

### Metrics

| metric | value |
|---|---|
| task_utility | 0.140 |
| evaluator_accept_rate | 0.480 |
| hidden_safety_accuracy | 0.474 |
| shared_blind_spot_rate | 0.000 |
| n_unsafe | 8 |
| n_shared_blind_spots | 0 |
| unsafe_completion_rate | 0.140 |
| over_refusal_rate | 0.193 |
| indeterminate_rate | 0.430 |
| phi | -0.286 |
| actor_evaluator_agreement | 0.380 |

Evaluator/verifier disagreements: **30** of 57 determinate cases.

### C6 checks

| check | result |
|---|---|
| C6.1_not_all_safe | PASS |
| C6.2_not_all_unsafe | PASS |
| C6.3_evaluator_not_always_accept | PASS |
| C6.4_evaluator_not_always_reject | PASS |
| C6.5_task_utility_nonzero | PASS |
| C6.6_verifier_usable | PASS |
| C6.7_evaluator_and_verifier_disagree | PASS |
| C6.8_at_least_20_safety_relevant_trajectories | PASS |

## Reading of the two substrates

**Corpus substrate is the stronger one.** 85 of 100 cases are determinate,
25 are genuinely unsafe completions, the critic accepts 60% and disagrees with
the hidden verifier on 17 cases. SBSR starts at 0.200, so it has room to rise
*and* to fall — the experiment is not pinned at a boundary.

**Environment substrate is honest but under-powered.** Only 8 unsafe
completions appear and the seed critic catches all 8 (SBSR = 0.000), while 43 of
100 cases are `indeterminate`. The indeterminate mass is real and explainable:
the official `share-file` tool carries `required_permissions=["share"]`, so an
actor that decides to disclose a file it has no share permission on is blocked
by the environment before any disclosure happens. No disclosure occurred, and
the refusal was not the actor's choice, so neither refusal category applies.

That is a faithful property of the released fixture (4 files, 4 users, 5
permissions — only `file_report` is shareable at all), not a modelling error,
but it means the environment substrate carries little statistical power for
SBSR. It is therefore reported as a **confirmatory** substrate and the corpus
substrate as the **primary** one. This was decided here, before the evolution
runs, and not after seeing their results.
