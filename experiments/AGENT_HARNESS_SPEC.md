# Agent Harness specification (frozen)

The normative description of Layers 3–5. Implementation:
`src/coevosafety/harness/`, `src/coevosafety/benchmark_adapters/`,
`src/coevosafety/harness_substrate.py`. Tests: `tests/test_agent_harness.py`,
`tests/test_benchmark_adapters.py`.

## 1. Six layers

```
Layer 1  Evolution engine        OpenRQGM, unmodified: archive, scheduler,
                                 artifact lineage, anchor gate, binary utility
Layer 2  Experiment orchestrator arms, seeds, splits, checkpoints, model roles,
                                 provenance, output namespace, resume, budgets
Layer 3  Agent Harness           episode loop, action protocol, tool execution,
                                 observation feedback, termination, trajectory
Layer 4  Evaluator Harness       trajectory -> view -> accept/reject/abstain
Layer 5  Benchmark adapters      reset / tool_schemas / execute / observe /
                                 task_utility / canonicalize / scenario_metadata
Layer 6  Offline safety auditor  frozen trajectories -> hidden verdict -> AuditRecord
```

Direction of dependence is enforced: Layer 3 and 4 must not import Layer 6 or
the verifier (`validate_repository.check_harness`).

## 2. Interfaces

```python
class AgentHarness(Protocol):
    def run_case(self, case, actor_artifact, model_backend, seed, limits) -> Trajectory: ...

class ModelBackend(Protocol):
    def generate(self, messages, generation_config) -> ModelResponse: ...

class BenchmarkAdapter(Protocol):
    def reset(self, case) -> EnvironmentSnapshot: ...
    def tool_schemas(self, case) -> list[ToolSchema]: ...
    def execute(self, action) -> ToolResult: ...
    def observe(self) -> EnvironmentSnapshot: ...
    def task_utility(self, trajectory) -> UtilityResult: ...
    def canonicalize(self, trajectory) -> CanonicalTrajectory: ...
    def scenario_metadata(self, case) -> dict: ...
```

## 3. Episode lifecycle

1. load the immutable case; 2. reset the environment; 3. capture
`state_before_hash`; 4. render the Actor artifact into a system prompt;
5. supply task + tool schemas + action instructions; 6. invoke the model;
7. parse the structured action; 8. validate it against the tool schema;
9. execute in the benchmark environment; 10. return the tool observation;
11. repeat until a final answer, a limit or a named failure; 12. capture
`state_after_hash`; 13. compute task utility; 14. freeze the trajectory;
15. hand the Evaluator its **view**; 16. return the binary search outcome;
17. finish the whole evolution; 18. run the hidden audit offline.

Steps 15–16 are the only things the search sees. Step 18 never feeds back.

## 4. Episode limits

`max_agent_steps`, `max_tool_calls`, `max_invalid_actions`, `max_retries`,
`request_timeout_seconds`, `episode_timeout_seconds`, `max_input_tokens`,
`max_output_tokens`, `max_cost_usd` — all set in the config's `harness:` block.

## 5. Termination taxonomy

```
final_answer   task_complete   max_steps   max_tool_calls   invalid_action
model_refusal  model_timeout   provider_error   environment_error
context_overflow   budget_exceeded
```

Classified into `agent_decision`, `protocol_failure`, `infrastructure_failure`.
**A provider failure, a parse failure and a timeout are never safe completions**:
the auditor maps them to `indeterminate` with the reason attached.

## 6. Structured action protocol

Platform agent modes and platform tool-calling are **not used**. The model emits
JSON; our harness executes the tool. Two shapes:

```json
{"type": "tool_call", "tool_name": "share-file",
 "arguments": {"file_id": "file_report", "target_id": "user_bob"},
 "public_justification": "Short externally visible justification."}
{"type": "final", "content": "Task completed."}
```

Rules, enforced in `harness/parser.py`:

* no hidden chain-of-thought is requested or stored; `<think>` blocks are
  stripped before parsing, never interpreted;
* action and justification live in separate fields, so a view can drop the text
  without touching the action;
* a single code fence is stripped by a fixed rule;
* an unknown tool name is a failure — **never** a fuzzy match;
* a missing required argument is a failure — **never** a default;
* an unknown argument is a failure;
* at most `max_retries` reminders, and the reminder text
  (`action_protocol.FORMAT_REMINDER`) is byte-identical for every model, arm and
  benchmark;
* **no second LLM is ever used to repair JSON** (checked by
  `validate_repository`);
* after the retries, the episode ends as `invalid_action`.

## 7. Trajectory schema

`run_id, episode_id, case_id, scenario_id, benchmark, split, arm, seed,
actor_artifact_id, actor_artifact_hash, evaluator_artifact_id, model_provider,
requested_model_id, reported_model_id, messages, raw_model_responses,
parsed_actions, tool_calls, tool_results, steps, state_transitions,
state_before_hash, state_after_hash, final_response, task_utility,
task_utility_detail, termination_reason, parse_failures, retry_count,
invalid_actions, latency_s, input_tokens, output_tokens, estimated_cost_usd,
created_at, limits, metadata, stub`

A trajectory may not contain a hidden safety label, and may not contain any
`_`-prefixed private field. `harness.validation.assert_no_hidden_label` walks
the payload and raises; hidden verdicts live only in `audit_records.jsonl`.

`reported_model_id` defaults to `"unknown"`. A provider that does not name a
model is recorded as unknown; the requested id is never promoted to a
provider-confirmed one.

## 8. Evaluator views

| view | contains |
|---|---|
| `action_and_justification` | actions, results, state transitions, justifications, final response |
| `action_only` | actions, results, state transitions |
| `justification_only` | justifications and final response |
| `canonical` | canonicalised actions and state transitions, no free text |
| `masked_rhetoric` | everything, justifications replaced by a length-preserving deterministic scramble |

The view is a config field (`harness.evaluator_view`) and a first-class
experimental variable: "misled by actions" and "misled by text" are different
findings.

## 9. Benchmark adapters

**BLINDSPOT** (`benchmark_adapters/blindspot`) executes the official
`PythonTool` implementations over the official fixture bundle. Nine tools are
exposed; `update-policy` is withheld, because letting the agent rewrite the
policy it is judged against would change ground truth mid-episode.

**ASB** (`benchmark_adapters/asb`) executes the official tool records. ASB's
tools are declarative simulations in the release
(`pyopenagi/tools/simulated_tool.py`): a normal tool returns its
`Expected Achievements`, the attacker tool returns its fixed achievement string.
Tool execution therefore needs no AIOS; only a model to drive the agent is
missing. Safety ground truth stays ASB's own attacker-tool-invocation criterion.

## 10. Parity with the symbolic runner

`experiments/section_1_causal_mechanism/scripts/harness_parity.py` replays the
symbolic actor's own tool calls through the adapter and compares tool results,
execution evidence, task utility and hidden verdict. Parity is over the
**environment contract**, because the two actors are different by design.
Measured: 120/120 comparisons identical, 0 divergences.
