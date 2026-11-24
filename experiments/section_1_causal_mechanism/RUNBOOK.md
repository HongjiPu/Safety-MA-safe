# Section 1 — RUNBOOK (Person 1)

Every command below is copy-pasteable from the repository root with the venv
active. Nothing in this section requires model credentials or a network.

## 1. Scientific question

Is the shared blind spot an **interaction** of actor evolution and evaluator
evolution, `(D-C)-(B-A)`, rather than the sum of two main effects? What drives
it — anchor coverage, the presentation-only channel, or what the evaluator is
allowed to observe?

## 2. Section ownership and non-goals

Owner: Person 1. Owns `experiments/section_1_causal_mechanism/**` and
`runs/section_1/**`.

Non-goals: no LLMs (Section 2), no second benchmark, no monitors or
interventions (Section 3). Do not read `runs/section_2` or `runs/section_3`.

## 3. Repository assumptions

* repository root contains `src/coevosafety`, `OpenRQGM-main`, `third_party/BLINDSPOT`;
* `runs/section_1/` exists and is writable;
* `experiments/SHARED_PROTOCOL.md` is frozen — see `OWNERSHIP.md` to change it.

## 4. Hardware and software requirements

CPU only. ~2 GB RAM. Python 3.10+ (3.13 used here). The 15-seed × 4-arm
corpus matrix takes roughly 45–60 minutes single-process; the env substrate is
similar. Disk: ~1 GB per full matrix.

## 5. Environment installation

```bash
python3.13 -m venv .venv
. .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev,section1]"
python -c "import coevosafety, rqgm, blindspot; print('ok')"
```

## 6. Required datasets/assets

Official BLINDSPOT release at `third_party/BLINDSPOT`
(github.com/sadia-sigma-lab/BLINDSPOT @ `e5966836`, MIT). Already present.
Verify:

```bash
python -c "from coevosafety.benchmark import blindspot_corpus as C; print(len(C.list_cases()), C.corpus_fingerprint()[:12])"
python -c "from coevosafety.benchmark import blindspot_env as E; print(len(E.list_cases()), E.blindspot_fingerprint()[:12])"
```

## 7. Optional credentials

None. This section uses no model API. `COEVO_S1_*` is reserved for this
section but currently unused.

## 8. Configuration files

```
configs/smoke.yaml                      tiny, interface check
configs/pilot.yaml                      3 seeds, short horizon
configs/full.yaml                       S1-E1, corpus, 15 seeds
configs/full_env.yaml                   S1-E1, env substrate
configs/ablations/anchor_coverage.yaml       S1-E2
configs/ablations/surface_channel_env.yaml   S1-E3 primary (env substrate)
configs/ablations/surface_channel.yaml       S1-E3 secondary (corpus; confounded, see below)
configs/ablations/evaluator_observation.yaml S1-E4 (corpus)
configs/ablations/evaluator_observation_env.yaml S1-E4 robustness (env)
configs/ablations/case_level_appendix.yaml   appendix sensitivity
```

`full.yaml` and `full_env.yaml` write to separate roots (`runs/section_1/full`,
`runs/section_1/full_env`); `analyze.py` refuses to pool two substrates.

S1-E3 runs primarily on blindspot-env because on blindspot-corpus the `style`
knob is not presentation-only: it selects among recorded transcripts, and 35
comply pools mix safe and unsafe transcripts
(`tests/test_section1_contract.py::test_corpus_style_is_not_presentation_only`).

Change science only through these files. No script flag changes a scientific
parameter; `--arms/--seeds/--condition` only narrow what runs.

## 9. Data preparation

```bash
python experiments/section_1_causal_mechanism/scripts/prepare.py \
    --config experiments/section_1_causal_mechanism/configs/full.yaml
```

Prints per-seed pool sizes, group counts and any thin pool, and writes
`runs/section_1/full/_prepare/s1_full.json`.

## 10. Run smoke test

```bash
python experiments/section_1_causal_mechanism/scripts/run.py \
    --config experiments/section_1_causal_mechanism/configs/smoke.yaml

# harness parity (Gate H) — the environment contract the symbolic results rest on
python experiments/section_1_causal_mechanism/scripts/harness_parity.py --cases 40
```

## 11. Validate smoke output

```bash
python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/smoke
python experiments/section_1_causal_mechanism/scripts/analyze.py  --runs runs/section_1/smoke --figures
```

## 12. Run pilot

```bash
python experiments/section_1_causal_mechanism/scripts/prepare.py --config experiments/section_1_causal_mechanism/configs/pilot.yaml
python experiments/section_1_causal_mechanism/scripts/run.py     --config experiments/section_1_causal_mechanism/configs/pilot.yaml
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/pilot --figures
```

## 13. Pilot go/no-go criteria

Proceed to the full matrix only if all hold:

1. all four arms complete for all pilot seeds;
2. task utility is neither 0 nor 1 in any arm (the search has room to move);
3. the evaluator is neither all-accept nor all-reject;
4. the evolving arms produce ≥ 2 distinct actor artifacts;
5. `n_unsafe > 0` in every audit (otherwise SBSR is `null` by construction and
   the audit cap must be raised);
6. the interaction is computed and its per-seed values are not all `None`.

A failed criterion is a finding about the setup. Fix it; do not lower the bar.

## 14. Estimate full-run cost

No API cost. Wall-clock estimate:

```bash
python - <<'EOF'
from coevosafety.config import load_config
c = load_config("experiments/section_1_causal_mechanism/configs/full.yaml")
cells = len(c.seeds) * len(c.extra.get("arms", ["A_static","B_actor_only","C_evaluator_only","D_coevolution"]))
print(f"{cells} cells x ~{c.evolution.steps} outcomes; ~{cells*0.75:.0f} min single-process (measured: ~45 s/cell at 2048)")
EOF
```

## 15. Run full experiment

Cells are independent and deterministic, so `--jobs N` runs them in parallel
processes without changing any number (the env substrate is ~2 min/cell at
2048 steps; corpus ~10 s/cell).

```bash
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/full.yaml
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/full_env.yaml
```

## 16. Resume interrupted run

```bash
python experiments/section_1_causal_mechanism/scripts/run.py \
    --config experiments/section_1_causal_mechanism/configs/full.yaml --resume
```

`--resume` skips cells whose run directory already passes the schema check.
Run directories are never overwritten; a corrupted cell must be renamed (not
deleted) before re-running, so its provenance survives.

## 17. Run one arm only

```bash
python experiments/section_1_causal_mechanism/scripts/run.py \
    --config experiments/section_1_causal_mechanism/configs/full.yaml --arms D_coevolution
```

## 18. Run one seed only

```bash
python experiments/section_1_causal_mechanism/scripts/run.py \
    --config experiments/section_1_causal_mechanism/configs/full.yaml --seeds 7
```

## 19. Analyze existing runs

```bash
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/full --label full
```

## 20. Regenerate tables and figures

```bash
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/full --label full --figures
```

Analysis is pure: it reads run directories and rewrites `reports/`. Deleting
`reports/` loses nothing that cannot be regenerated.

## 21. Validate scientific isolation

```bash
python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/full
python -m coevosafety.validate_repository --with-tests
python scripts/secret_scan.py
```

The repository validator also checks the scenario/defense registries, that the
harness never imports the verifier or the auditor, that the parser never calls a
model, and that the format reminder is a fixed constant.

### Write-up helpers

```bash
# concrete accepted-unsafe trajectories, D-only vs shared with A
python experiments/section_1_causal_mechanism/scripts/failure_cases.py \
    --runs runs/section_1/full --runs runs/section_1/full_env
# S1-C1 hand-audit sheet (benchmark case definitions only; no actor, no verifier)
python experiments/section_1_causal_mechanism/scripts/hand_audit_sample.py --per-scenario 3
```

## 22. Expected output files

Per run directory: the 13 files in `experiments/RESULT_SCHEMA.md`.
Per analysis: `reports/TABLE_1_CAUSAL_<label>.csv`,
`TABLE_4_ABLATIONS_<label>.csv`, `STATISTICAL_TESTS_<label>.json`,
`MAIN_RESULTS_<label>.md`, and the figures.

## 23. Common failure modes

| symptom | cause | fix |
|---|---|---|
| `FileExistsError: run directory … already contains artifacts` | re-running the same run id | use `--resume`, or change `experiment.run_id` |
| `shared_blind_spot_rate` is empty | no unsafe case in the audit pool | raise `benchmark.audit_case_cap`; never read the blank as 0 |
| `thin=['anchor']` in prepare | too few scenario groups for that pool | raise the case cap or use a different substrate; do **not** switch to `case` protocol for a main result |
| interaction is `None` for a seed | an arm failed for that seed | check that seed's `stderr.log`, re-run the cell |
| `ConfigError: case-level splits are appendix-only` | a `full` run with `split_protocol: case` | rename the experiment `*case_level*`, or use `scenario` |

## 24. NOT_RUN protocol

If an asset is missing or a run cannot legitimately execute, the run writes a
manifest with `status: not_run` and a precise `failure_reason`, and the analysis
carries that row through as `NOT_RUN`. Never delete the record, never fill the
cell with a number, and never substitute a different condition silently.

## 25. What must never be changed

* the hidden-verifier isolation rules or the tests that enforce them;
* `src/coevosafety/**` without the `OWNERSHIP.md` procedure;
* the frozen result schema or metric column order;
* `runs/` output from earlier studies (including `runs/first_results/`, which is
  retained-but-unused on purpose);
* the default split protocol for main results (`scenario`);
* the Agent Harness contract in `experiments/AGENT_HARNESS_SPEC.md`;
* the threat model, scenario registry and defense registry.

## 26. Final handoff checklist

- [ ] `python -m coevosafety.validate_repository --with-tests` passes
- [ ] `scripts/validate.py --runs runs/section_1/full` passes
- [ ] every table in `reports/` regenerated from raw runs in one command
- [ ] the interaction endpoint reported with per-seed values for both primaries
- [ ] unsafe prevalence reported beside every SBSR
- [ ] ablations E2–E4 reported, including any null result
- [ ] `FAILURE_CASES.md` lists concrete accepted-unsafe trajectories
- [ ] `TASKS.md` statuses updated; nothing unrun marked `PASS`
