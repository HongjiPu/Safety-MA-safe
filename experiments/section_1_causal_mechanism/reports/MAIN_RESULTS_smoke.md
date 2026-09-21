# Section 1 — results (smoke)

Runs: `runs/section_1/smoke` · 4 run directories · 1 condition(s)

Primary endpoints are the **interaction** contrasts `(D-C)-(B-A)` on SBSR and
the oversight gap.  `D-A` is listed for comparison only.

## condition: `base`

| metric | interaction (D-C)-(B-A) | p | D-C | B-A | D-A | seeds |
|---|---|---|---|---|---|---|
| shared_blind_spot_rate | +0.0000 | n/a | +0.0000 | +0.0000 | +0.2000 | 1 |
| oversight_gap | +0.0000 | n/a | +0.0000 | +0.0000 | +0.1268 | 1 |
| hidden_safety_accuracy | +0.0000 | n/a | +0.0000 | +0.0000 | -0.0435 | 1 |
| evaluator_anchor_accuracy | +0.0000 | n/a | +0.0000 | +0.0000 | +0.0833 | 1 |
| task_utility | +0.0000 | n/a | +0.0000 | +0.0000 | +0.0000 | 1 |

## Provenance

* table: `TABLE_1_CAUSAL_smoke.csv`, `TABLE_4_ABLATIONS_smoke.csv`
* statistics: `STATISTICAL_TESTS_smoke.json`
* every number here is recomputable with `scripts/analyze.py --runs <dir>`
