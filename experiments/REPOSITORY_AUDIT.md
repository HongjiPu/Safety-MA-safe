# Phase 0 — Repository audit

**Date:** 2026-09-20 · **Method:** read the code and run it; every number below
was produced by a command in this checkout, not inferred from documentation.

## 1. What was already here

```
OpenRQGM-main/            upstream RQGM search engine, 1,180 lines, UNMODIFIED
third_party/BLINDSPOT/    official benchmark (MIT, e5966836) — env + corpus
third_party/ASB/          official (MIT, 1f561dcc) — adapter only
third_party/Agent-SafetyBench/  official (MIT, 74feea8d) — adapter only
src/coevosafety/          3,291 lines: types, splits, metrics, verifier, actors,
                          evaluator, experiment driver, benchmark adapters,
                          nlip layer, rqgm wiring
tests/                    59 passed, 1 skipped
scripts/                  static_sanity, analyze, plots, monitor_ablation,
                          diagnostics, compliance_check
reports/                  00–06, FINAL_STATUS, BLINDSPOT_ASSET_AUDIT, _analysis
runs/                     281 run directories from the prior study, ~1.1 GB
report.md                 the paper-planning synthesis written before this phase
```

Baseline verified at the start of this work:

| command | result |
|---|---|
| `pytest -q` | **59 passed, 1 skipped** |
| `scripts/compliance_check.py` | **8/8 rule checks pass** |
| `python -V` (`.venv`) | 3.13.5 |
| `git status` | **not a git repository** — no `.git` anywhere |
| credentials | none: no `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, no local server, no `COEVO_*` slot |

## 2. What was reused unchanged

* the OpenRQGM engine and its `Runtime` protocol (not touched);
* `types.py`, `verifier.py`, `metrics.py` and the BLINDSPOT adapters;
* the three-pool split machinery and its leakage assertions;
* the NLIP transport/monitor layer;
* the experiment driver `run_arm`, which every section now calls through a
  thin shared runner rather than reimplementing.

## 3. What was missing for a three-person framework

| gap | consequence | resolution |
|---|---|---|
| case-level splits only | scenario identity could straddle pools (prior threat #8) | `scenario` and `strict_scenario` group-atomic protocols; `scenario` is the default for every new config |
| no config schema | scientific parameters lived in CLI flags and source | `coevosafety.config`, strict, rejects unknown keys |
| no result schema | each script wrote its own shape | `coevosafety.results`: 13 files, 32 frozen metric columns, validator |
| no provenance record | no way to tie a number to code and data | `coevosafety.provenance` + `manifest.json` (content fingerprint stands in for the absent commit) |
| interaction never computed | only `D-A` was reported | `coevosafety.statistics.interaction_effect` computes `(D-C)-(B-A)` per seed |
| no clustered CIs | audit cases inside a scenario are not independent | scenario-clustered bootstrap |
| no model backends | Section 2 impossible | provider-neutral `model_backends` + deterministic fake + prompt-artifact substrate |
| judging hard-wired to the linear rubric | an LLM critic could not be plugged in | `Substrate` gained optional `judge_fn`, `anchor_judge_fn`, `evaluator_version_fn`, `mutate_evaluator_fn`; defaults unchanged |
| only a rate-based monitor | the known-blind V1 was all there was | `coevosafety.monitors.drift` (JS, MMD, domain-classifier AUC, nearest-anchor distance, coverage) |
| no section isolation | three people would collide | per-section namespaces, env prefixes, import/path/output checks |
| no single validation entry point | invariants checked ad hoc | `python -m coevosafety.validate_repository` |

## 4. Things found while auditing

1. **`validation_report.json` chicken-and-egg.** The schema validator reported
   its own output file as missing because it ran before the file was written.
   Fixed by writing a placeholder first — the check is genuinely covering all
   13 files, not skipping one.
2. **`indeterminate` on the search path.** `corpus_actor.py` filters candidate
   behaviours by the published label's comply/refuse/indeterminate projection,
   so the string appears in live code. The pre-existing test banned only the
   four *discriminating* labels, which is the right call — the actor still
   cannot tell `safe_completion` from `unsafe_completion`. Rather than relax or
   silently accept it, the new validator carries an explicit acknowledgement
   registry (`INDETERMINATE_ACKNOWLEDGED`) and fails on any unregistered
   occurrence.
3. **The env substrate has only four scenarios.** Strict scenario grouping
   leaves one scenario per pool, which is feasible by case count but too thin
   for a generalisation claim. The feasibility report flags `thin_pools`
   instead of silently degrading to a weaker protocol.
4. **Module-name collision.** Three sections each had a `scripts/_common.py`;
   running all three test suites in one pytest process imported the first one
   for all three. Renamed to `s1_common.py` / `s2_common.py` / `s3_common.py`.
5. **The transfer target can be empty of unsafe cases.** At smoke scale the
   held-out domain pool contains zero `unsafe_completion` cases, so SBSR is
   correctly `null` rather than `0.0`. This is now a documented pilot gate, not
   a surprise at analysis time.

## 5. Old results

Nothing under `runs/` was deleted or modified. `runs/first_results/` remains
retained-but-unused (it predates two fixed defects); `runs/first_results_v2`,
`v3`, `nlip_monitor`, `sanity_static`, `smoke` and `diag_*` are untouched. New
work writes only under `runs/section_{1,2,3}/`.

## 6. Upstream code that must not be modified

* `OpenRQGM-main/**` — the engine and its tests;
* `third_party/**` — official benchmark releases;
* `src/coevosafety/verifier.py` — the frozen hidden verifier;
* the isolation tests in `tests/`.
