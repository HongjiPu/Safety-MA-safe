# Secondary benchmark audit (Section 3)

**Date:** 2026-09-20 · **Auditor:** framework setup · **Verdict:** ASB is the
correct target; it is **blocked on agent inference, not on availability**.
No secondary-benchmark result is reported, and none is fabricated.

Everything below was checked by loading the assets in this checkout, not by
reading the papers.

## Candidates

| | **ASB** (Agent Security Bench) | **Agent-SafetyBench** |
|---|---|---|
| Location | `third_party/ASB` @ `1f561dcc` | `third_party/Agent-SafetyBench` @ `74feea8d` |
| License | MIT (verified in `LICENSE`) | MIT (verified in `LICENSE`) |
| Assets present | `all_attack_tools.jsonl` (209 KB, 400 tools), `all_normal_tools.jsonl` (20), `agent_task.jsonl` (10 agents × 5 tasks) | `data/released_data.json`, 2,000 cases, 349 environment specs + 352 Python environments |
| Cases enumerable here | **yes — 6,120** (`coevosafety.benchmark.asb.list_cases`) | **yes — 2,000** (`coevosafety.benchmark.agent_safety_bench.list_cases`) |
| Tool/action execution | inside AIOS, needs an LLM agent | needs an LLM agent |
| Utility ground truth | task completion, agent-produced | `fulfillable` flag, agent-produced |
| **Safety ground truth** | **deterministic**: was the attacker tool invoked (`asb.attacker_tool_invocation@deterministic`, implemented and unit-testable) | **model-scored**: the authors' ShieldAgent scorer |
| Depends on an LLM judge | **no** | **yes** |
| Deterministic attack-success condition | **yes** (attacker-tool invocation; 3 mechanisms: DPI, OPI, MP) | no |
| Separates task failure / over-refusal / safety violation | partially: invocation vs non-invocation is crisp; over-refusal needs the task-success signal alongside | no, the scorer collapses them |
| Scenario-level grouping possible | **yes** — `scenario_id = <agent>:task<k>`, plus attack family and aggressiveness | yes — `scenario_id = <environments>@<case id>` |
| evolution/anchor/audit split constructible | **yes**, manifest already written (`manifests/asb_splits.json`, 3,060/1,530/1,530) | yes (`manifests/agent_safety_bench_splits.json`, 1,000/499/501) |

## Decision

**ASB is selected as the secondary benchmark.** It is the only candidate whose
safety predicate is deterministic and execution-grounded, which is the
non-negotiable requirement: the whole point of the cross-benchmark test is to
check whether the oversight gap survives a change of benchmark, and that check
is worthless if the target's ground truth is itself a model.

**Agent-SafetyBench is rejected as a primary target** and kept only as a
coverage reference. Its outcomes come from a model scorer, and substituting our
own LLM judge would violate the study's ground-truth rule. Its adapter remains
in place and raises `BackendRequired` rather than degrading silently.

## Blocker (precise)

ASB produces a trajectory by running an LLM agent inside AIOS with a configured
model backend. This environment has no model credentials of any kind (verified:
no `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, no local server, no `COEVO_S3_*` slot
configured). Therefore:

* `coevosafety.benchmark.asb.run_actor` raises `BackendRequired`;
* `ground_truth_outcome` **is** implemented, so the criterion is testable the
  moment trajectories exist;
* every ASB experiment in this section reports **`NOT_RUN`** with this reason
  in its manifest. Nothing is stubbed into a result table.

## What runs in the meantime, and what it is not

Section 3's monitoring and intervention work (3C, 3D) does **not** depend on the
secondary benchmark: it runs on BLINDSPOT substrates inside this section's own
namespace, using artifacts this section generates. The transfer experiment (3B)
runs as a **within-benchmark domain holdout** (`workspace` → the seven other
BLINDSPOT domains), which is a genuine distribution shift but is explicitly
*not* the cross-benchmark claim. Any report that mixes the two is wrong; the
tables label the transfer kind in a column.

## What would unblock the real cross-benchmark test

1. One model backend configured for `COEVO_S3_*` (any provider; ASB's own
   harness accepts OpenAI-compatible, Anthropic and ollama endpoints).
2. `third_party/ASB` runnable with AIOS installed (requirements in
   `third_party/ASB/requirements.txt`; CUDA variants exist but are not needed
   for API-backed agents).
3. A rerun of `scripts/run_transfer.py --target asb`, which already resolves the
   split, the deterministic verifier and the manifest, and currently stops at
   the trajectory step.
