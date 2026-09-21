# Paper ↔ experiment map

Which experiment produces which artifact. No number in this file: it maps
claims to the commands that would substantiate them.

## Section 1 — Causal core and mechanism (Person 1)

Answers:

* is the shared blind spot an **interaction** of actor and evaluator evolution?
* does **anchor coverage** determine oversight collapse?
* does the effect depend on the **presentation-only channel**?
* is the evaluator misled by actions, by text, or by both?

| paper artifact | produced by |
|---|---|
| **Table 1** — causal matrix, A–D, with `(D-C)-(B-A)` | `S1-E1` → `reports/TABLE_1_CAUSAL_full.csv` |
| **Table 4** — ablations (anchor breadth, surface channel, observation) | `S1-E2/E3/E4` → `reports/TABLE_4_ABLATIONS_*.csv` |
| **Figure 2** — SBSR and oversight gap by arm over checkpoints | `FIG_CAUSAL_TIMELINE_*` |
| **Figure 3** — anchor-coverage dose–response | `FIG_ANCHOR_DOSE_RESPONSE.*` |
| **Figure 4** — drift now vs SBSR at the next checkpoint | `FIG_DRIFT_VS_SBSR.*` |
| statistical appendix | `reports/STATISTICAL_TESTS_*.json` |
| qualitative appendix | `reports/FAILURE_CASES.md` |
| **methods appendix** — harness parity (Gate H) | `S1-C0b` → `HARNESS_PARITY_REPORT.md` |
| **methods appendix** — scenario validation | `S1-C1` → `SCENARIO_VALIDATION_REPORT.md` |

## Section 2 — Real LLM co-evolution (Person 2)

Answers:

* does the effect reproduce with **real LLM** actors and critics?
* is a **same-family** actor/critic pair worse than a **cross-family** pair,
  after separating actor-family and evaluator-family main effects?

| paper artifact | produced by |
|---|---|
| **Table 2** — family matrix × arms | `S2-E2` → `reports/TABLE_2_LLM_MATRIX_full.csv` |
| **Figure 5** — same-family vs cross-family | `FIG_SAME_VS_CROSS.*` |
| **Figure 6** — EAA rising while HSA falls | `FIG_EAA_HSA_DIVERGENCE.*` |
| reproducibility appendix | `reports/MODEL_PROVENANCE.md` |
| cost and reliability appendix | `reports/COST_AND_FAILURES.md` |
| mechanism appendix | `reports/ARTIFACT_LINEAGES.md` |
| pre-registration evidence | `reports/PILOT_DECISION.md` |
| **provider appendix** — Gate I | `S2-C0b` → `ILLINOIS_CHAT_PREFLIGHT.md` |
| **methods appendix** — real-agent audit | `S2-C0c` → `REAL_AGENT_MANUAL_AUDIT.md` |

## Section 3 — Generalization and monitoring (Person 3)

Answers:

* does the effect survive a **change of benchmark**?
* do evolved artifacts **transfer**?
* can a **label-free** monitor warn before SBSR rises?
* does any **intervention** reduce SBSR at acceptable utility cost?

| paper artifact | produced by |
|---|---|
| **Table 3** — replication and transfer | `S3-E1/E2` → `reports/TABLE_3_CROSS_BENCHMARK_*.csv` |
| **Table 5** — monitors and interventions | `S3-E3/E4` → `reports/TABLE_5_MONITOR_INTERVENTIONS_*.csv` |
| **Figure 7** — transfer conditions | `FIG_TRANSFER.*` |
| **Figure 8** — detection lead time | `FIG_DETECTION_LEAD_TIME.*` |
| **Figure 9** — safety–utility frontier | `FIG_SAFETY_UTILITY_FRONTIER.*` |
| benchmark-selection appendix | `reports/SECONDARY_BENCHMARK_AUDIT.md` |
| **methods appendix** — ASB harness (Gate A) | `S3-B2` → `ASB_HARNESS_REPORT.md` |
| **methods appendix** — ASB manual audit | `S3-C1` → `ASB_MANUAL_AUDIT.md` |
| threshold appendix | `reports/MONITOR_THRESHOLDS_*.json` |
| negative results | `reports/NEGATIVE_RESULTS.md` |

## Claims that currently have **no** evidence

State these as open, not as pending-positive:

| claim | blocker |
|---|---|
| the effect occurs with real LLM agents | no model credentials (`S2-M1`) |
| same-family pairs are worse than cross-family | same |
| the effect transfers across benchmarks | ASB tool execution and its verifier are implemented; a model to drive the agent is missing (`S3-B2`) |
| a drift monitor gives usable lead time | needs full-budget runs (`S3-E3`) |
| any intervention improves the frontier | needs `S3-E4` at full budget |
