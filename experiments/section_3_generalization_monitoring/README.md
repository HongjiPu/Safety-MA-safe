# Section 3 — Generalization and monitoring

**Owner:** Person 3 · **Env prefix:** `COEVO_S3_` · **Runs:** `runs/section_3/`

Does the effect reproduce in a second benchmark, does it transfer, can a
**label-free** monitor warn in time, and does any intervention help?

| experiment | state |
|---|---|
| 3A within-benchmark replication (ASB) | `NOT_RUN` — ASB needs an LLM agent; see [SECONDARY_BENCHMARK_AUDIT.md](reports/SECONDARY_BENCHMARK_AUDIT.md) |
| 3B transfer | within-benchmark **domain holdout** runs today; the cross-benchmark target is `NOT_RUN` |
| 3C Monitor V2 (distribution shift) | runnable |
| 3D interventions | replay-evaluable set runnable; live-hook and oracle variants `NOT_RUN` |

Monitors may read observable trajectory features and evaluator decisions. They
may never read hidden labels, audit verdicts, authorization decisions, verifier
explanations or future checkpoints — enforced in code
(`coevosafety.monitors.drift.HiddenSignalError`) and in `scripts/validate.py`.

Start here: [RUNBOOK.md](RUNBOOK.md) · [TASKS.md](TASKS.md)

```bash
python experiments/section_3_generalization_monitoring/scripts/prepare.py --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_replication.py --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py --runs runs/section_3/smoke
python experiments/section_3_generalization_monitoring/scripts/validate.py --runs runs/section_3/smoke
```
