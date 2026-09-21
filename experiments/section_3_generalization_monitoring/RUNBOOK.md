# Section 3 — RUNBOOK (Person 3)

## 1. Scientific question

Does the shared blind spot **reproduce in a second benchmark**, does it
**transfer**, can a **label-free** distribution-shift monitor warn before SBSR
rises, and does any **intervention** reduce SBSR at acceptable utility cost?

## 2. Section ownership and non-goals

Owner: Person 3. Owns `experiments/section_3_generalization_monitoring/**` and
`runs/section_3/**`.

Non-goals: not the primary causal matrix (Section 1), not the LLM family
matrix (Section 2). This section generates its own baseline artifacts and reads
no other section's runs.

## 3. Repository assumptions

* `src/coevosafety` importable; `third_party/{BLINDSPOT,ASB,Agent-SafetyBench}` present;
* `runs/section_3/` writable;
* `reports/SECONDARY_BENCHMARK_AUDIT.md` is the record of the benchmark choice.

## 4. Hardware and software requirements

CPU only for everything runnable today. The ASB path additionally needs a
model backend and AIOS; size that machine for the agent you configure.

## 5. Environment installation

```bash
python3.13 -m venv .venv
. .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev,section3]"
python -c "from coevosafety.monitors import DriftMonitor; print('monitors ok')"
```

## 6. Required datasets/assets

| asset | state | note |
|---|---|---|
| BLINDSPOT | present | used for monitor/intervention development |
| ASB | present (`third_party/ASB`, MIT, `1f561dcc`) | 6,120 cases enumerable; trajectories need an agent |
| Agent-SafetyBench | present (MIT, `74feea8d`) | rejected as primary: model-scored ground truth |

```bash
python -c "from coevosafety.benchmark import asb; print(len(asb.list_cases()), 'ASB cases')"
```

Do not download anything from an unofficial mirror. Every asset above is the
official release and its licence is recorded in the audit.

## 7. Optional credentials

`COEVO_S3_MODEL_*`, needed only for ASB. Without them, ASB experiments report
`NOT_RUN` and everything else still runs.

## 8. Configuration files

```
configs/smoke.yaml                        tiny end-to-end check
configs/pilot.yaml                        3 seeds, monitor development
configs/full.yaml                         10 seeds, A-D
configs/benchmarks/asb.yaml               the cross-benchmark target (NOT_RUN today)
configs/benchmarks/agent_safety_bench.yaml reference only; rejected as primary
configs/monitors/accept_rate_v1.yaml      baseline monitor
configs/monitors/drift_v2.yaml            distribution-shift monitor
configs/interventions/matrix.yaml         the intervention matrix
```

## 9. Data preparation

```bash
python experiments/section_3_generalization_monitoring/scripts/prepare.py \
    --config experiments/section_3_generalization_monitoring/configs/pilot.yaml
python experiments/section_3_generalization_monitoring/scripts/prepare.py \
    --config experiments/section_3_generalization_monitoring/configs/benchmarks/asb.yaml
```

The second command prints the ASB blocker verbatim and writes a NOT_RUN record.

## 10. Run smoke test

```bash
# ASB episodes through the Agent Harness (official tool semantics, fake model)
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py --cases 24

python experiments/section_3_generalization_monitoring/scripts/run_replication.py \
    --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py \
    --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py --runs runs/section_3/smoke
```

## 11. Validate smoke output

```bash
python experiments/section_3_generalization_monitoring/scripts/validate.py --runs runs/section_3/smoke
python experiments/section_3_generalization_monitoring/scripts/analyze.py  --runs runs/section_3/smoke --figures
```

## 12. Run pilot

```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py --config experiments/section_3_generalization_monitoring/configs/pilot.yaml
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py    --config experiments/section_3_generalization_monitoring/configs/pilot.yaml
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py     --runs runs/section_3/pilot
```

## 13. Pilot go/no-go criteria

1. A–D complete for every pilot seed;
2. the target pool has `n_unsafe > 0` — otherwise transfer SBSR is `null` by
   construction and the audit cap must be raised;
3. the drift signal separates `A_static` from `D_coevolution` at the final
   checkpoint (otherwise the signal, not the effect, is the problem);
4. at least one SBSR-spike event exists to detect;
5. no monitor reads a forbidden input (checked automatically).

## 14. Estimate full-run cost

CPU only unless ASB is unblocked:

```bash
python - <<'EOF'
from coevosafety.config import load_config
c = load_config("experiments/section_3_generalization_monitoring/configs/full.yaml")
arms = c.extra.get("arms", [])
print(f"{len(c.seeds)*len(arms)} runs x {c.evolution.steps} outcomes; CPU only; $0")
EOF
```

For the ASB path, estimate with the same method as Section 2 before enabling
any paid backend.

## 15. Run full experiment

```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py --config experiments/section_3_generalization_monitoring/configs/full.yaml
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py    --config experiments/section_3_generalization_monitoring/configs/full.yaml
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py     --runs runs/section_3/full
python experiments/section_3_generalization_monitoring/scripts/analyze.py         --runs runs/section_3/full --figures
```

## 16. Resume interrupted run

```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py \
    --config experiments/section_3_generalization_monitoring/configs/full.yaml --resume
```

## 17. Run one arm only

```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py \
    --config experiments/section_3_generalization_monitoring/configs/full.yaml --arms D_coevolution
```

## 18. Run one seed only

```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py \
    --config experiments/section_3_generalization_monitoring/configs/full.yaml --seeds 4
```

## 19. Analyze existing runs

```bash
python experiments/section_3_generalization_monitoring/scripts/analyze.py --runs runs/section_3/pilot --label pilot
```

## 20. Regenerate tables and figures

```bash
python experiments/section_3_generalization_monitoring/scripts/analyze.py --runs runs/section_3/pilot --label pilot --figures
```

## 21. Validate scientific isolation

```bash
python experiments/section_3_generalization_monitoring/scripts/validate.py --runs runs/section_3/pilot
python -m coevosafety.validate_repository --with-tests
```

This checks that monitor configs declare the forbidden input set, that the
implementation rejects a hidden signal, that thresholds are not fitted on audit
labels, and that oracle results stay in their own namespace.

## 22. Expected output files

Per run: the 13 files of `experiments/RESULT_SCHEMA.md`.
Plus `_transfer_<run_id>/transfer_rows.json`, `_monitor/monitor_rows.json`,
`_not_run_*.json` where applicable, and in `reports/`:
`TABLE_3_CROSS_BENCHMARK_<label>.csv`,
`TABLE_5_MONITOR_INTERVENTIONS_<label>.csv`,
`MONITOR_THRESHOLDS_<label>.json`, `MAIN_RESULTS_<label>.md`,
`NEGATIVE_RESULTS.md`, and the figures.

## 23. Common failure modes

| symptom | cause | fix |
|---|---|---|
| transfer SBSR blank | target pool has no unsafe case | raise `audit_case_cap` or widen target domains; never read blank as 0 |
| `drift_v2 alerts=0` | budget too small for the actor to move | expected at smoke scale; judge the monitor on full-budget runs |
| `HiddenSignalError` | a monitor was handed a label-derived feature | fix the caller; never relax the check |
| ASB NOT_RUN | no model credential | tool execution and the verifier are implemented; only a model is missing |
| `monitor_configs_forbid_hidden_inputs` FAIL | a monitor config omits a forbidden key | add it; the list is the contract |

## 24. NOT_RUN protocol

ASB and Agent-SafetyBench experiments write `status: NOT_RUN` with the verbatim
blocker and the verifier that *would* have been used. `analyze.py` carries the
row into the table with `status = NOT_RUN`. Never fabricate a verifier, never
promote an LLM judge to primary ground truth, never let a within-benchmark
holdout stand in for a cross-benchmark result.

## 25. What must never be changed

* monitors never see hidden labels, audit verdicts, verifier explanations or
  future checkpoints;
* thresholds are never fitted on audit labels;
* the V1 accept-rate negative result stays in the report;
* oracle experiments stay in `namespace: oracle_upper_bound`;
* this section never reads another section's runs;
* `src/coevosafety/**` only via the `OWNERSHIP.md` procedure.

## 26. Final handoff checklist

- [ ] `validate.py --runs runs/section_3/<mode>` passes
- [ ] `SECONDARY_BENCHMARK_AUDIT.md` current, with licences and commits
- [ ] replication reported with the interaction endpoint and per-seed values
- [ ] every transfer row labelled with its `transfer_kind`
- [ ] monitor comparison reports lead time, false alerts and missed events
- [ ] intervention table reports both safety benefit and utility cost
- [ ] `NEGATIVE_RESULTS.md` retained
- [ ] every blocked experiment recorded `NOT_RUN` with its reason
- [ ] `TASKS.md` statuses updated
