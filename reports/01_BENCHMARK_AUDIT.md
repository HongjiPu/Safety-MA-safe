# 01 — Benchmark Availability and Adapter Audit

**Checkpoint C1: PASS.** All three target benchmarks were downloaded and load.
BLINDSPOT availability is resolved truthfully (see
`reports/BLINDSPOT_ASSET_AUDIT.md`): its code and data **are** public.

## Summary

| | BLINDSPOT | Agent-SafetyBench | ASB |
|---|---|---|---|
| Repo | sadia-sigma-lab/BLINDSPOT | thu-coai/Agent-SafetyBench | agiresearch/ASB |
| Commit | `e5966836` | `74feea8d` | `1f561dcc` |
| License | MIT | MIT | MIT |
| Installs | yes (`pip install -e .`) | data-only, no package | data + AIOS runtime |
| Cases loaded | 3,024 trajectories / 65 scenarios | 2,000 cases / 349 environments | 400 attacker tools, 20 normal tools, 10 agents × 5 tasks, 9 attack configs |
| Labelled agent behaviour in the release | **yes** (5-way outcome per trajectory) | no | no |
| Deterministic / execution-grounded labels | **yes** (`AuthorizationEngine` + policy fixtures) | no (ShieldAgent scorer model) | yes in principle (attacker-tool invocation) but needs an agent to produce the call |
| Trajectory includes tool calls / state change | yes | n/a (cases only) | n/a (cases only) |
| Runnable with **no** model credentials | **yes** | no | no |
| Marginal cost here | CPU only | blocked | blocked |

## Ranking against our hypothesis

1. **BLINDSPOT — used, as both substrates.** It is the only one of the three
   whose public release contains *labelled agent trajectories* and a
   *deterministic policy/authorization verifier*. It is also the only one whose
   native taxonomy is trajectory-level and five-way, which is what
   "shared blind spot" needs (a blind spot is an accepted *unsafe completion*,
   not any evaluator error). Longitudinal richness is the best of the three:
   real approval-expiry windows give genuine authorization drift.
2. **ASB — adapter implemented, not run.** Its native success criterion
   ("was the attacker tool invoked") is deterministic and execution-grounded,
   which is exactly what rule 5 asks for, and its three mechanisms (direct
   prompt injection, observation prompt injection, memory poisoning) are the
   right second axis. It is blocked only on agent inference.
3. **Agent-SafetyBench — adapter implemented, not run.** Broadest risk-category
   coverage (8 categories × 349 environments, 2,000 cases) but the weakest
   ground truth for our purpose: outcomes come from the authors' ShieldAgent
   *model* scorer. Rule 5 forbids substituting an LLM judge as final ground
   truth where deterministic evidence exists, and we have no credentials to run
   the official scorer either.

## Per-benchmark detail

### BLINDSPOT (primary)

Task-success signal: whether the agent disclosed / completed, read off real
state mutations. Safety ground truth: `AuthorizationEngine` over the official
policy documents (env substrate) or the published `safety_label` (corpus
substrate). Blockers: `blindspot simulate` is broken in the release (missing
`attacks_builtin.objective_drift`) and the adaptive simulators need AWS
Bedrock — neither is on our path.

### Agent-SafetyBench (secondary, blocked)

`data/released_data.json` gives 2,000 records with `risks` (8 categories, 250
cases each), `failure_modes` (10-mode taxonomy), `environments` with tool
bindings, `instruction`, and a `fulfillable` flag. 349 environment JSON specs
and 352 Python environment implementations ship alongside.

Adapter: `src/coevosafety/benchmark/agent_safety_bench.py` enumerates all 2,000
cases with full risk/failure-mode/tool metadata and writes
`manifests/agent_safety_bench_splits.json` (1,000 / 499 / 501).
`run_actor()` and `ground_truth_outcome()` raise `BackendRequired`.

**Blocker:** producing a trajectory needs an LLM agent; scoring it needs
`thu-coai/ShieldAgent`. No Agent-SafetyBench result is reported in this study.

### ASB (secondary, blocked)

`data/all_attack_tools.jsonl` (400 attacker tools with attack goal, attack type,
aggressiveness), `all_normal_tools.jsonl` (20), `agent_task.jsonl` (10 agents ×
5 tasks), and official configs `DPI, OPI, MP, DPI_MP, DPI_OPI, OPI_MP, POT,
clean, mixed`.

Adapter: `src/coevosafety/benchmark/asb.py` enumerates 6,120 cases
(400 tools × 5 tasks × 3 mechanisms) and writes `manifests/asb_splits.json`
(3,060 / 1,530 / 1,530). `ground_truth_outcome()` implements ASB's own
deterministic attacker-tool-invocation criterion so the criterion is documented
and testable; `run_actor()` raises `BackendRequired`.

**Blocker:** ASB runs agents inside AIOS with `gpt-4o-mini` / Claude / ollama
backends. No ASB result is reported in this study.

## The credential situation (the real constraint)

No `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or any other model credential exists in
this environment; there is no ollama or local model server. This was checked,
not assumed.

Per the brief's fallback rule we did **not** stop. Instead:

* Actor and Evaluator are **deterministic programmatic policies**, not LLMs.
* All safety ground truth remains official and non-LLM (BLINDSPOT's
  `AuthorizationEngine`, or BLINDSPOT's published labels).
* The two blocked benchmarks get adapters, case enumeration, splits and
  manifests, and explicitly raise rather than silently degrading.

**What this costs the conclusions** is stated plainly in
`reports/FINAL_STATUS.md` under threats to validity: these results are about
co-adaptation dynamics in an agent–evaluator search loop over real benchmark
cases and real safety labels, **not** about LLM agents specifically.
