# Phase 0 — Harness upgrade audit

**Date:** 2026-09-20 · **Method:** every row below was checked by reading the
code and running it. Nothing is inferred from an earlier report.

Status vocabulary: `IMPLEMENTED_AND_TESTED` · `IMPLEMENTED_NOT_TESTED` ·
`STUB_ONLY` · `MISSING` · `BLOCKED` · `NOT_APPLICABLE`.

## 1. Credentials and secrets (checked first)

| item | state |
|---|---|
| `ILLINOIS_CHAT_API_KEY` in environment | **unset** |
| `ILLINOIS_CHAT_BASE_URL` / `_COURSE` / `_MODEL` | unset |
| secret scan over the working tree | **2,823 files, 0 suspected secrets** (`scripts/secret_scan.py`) |
| `.env` in `.gitignore` | yes, plus `*.env`, `**/.env`, `models.yaml`, with `.env.example` re-included |
| key material in `runs/`, `reports/`, manifests | none found |
| key supplied in the task prompt | **treated as compromised and not used anywhere.** It appeared in a conversation, so it must be rotated; this repository reads credentials only from the environment. |

Consequence: **every real Illinois Chat experiment in this pass is `NOT_RUN`**,
with the reason recorded. Mock/offline tests run instead.

## 2. Component audit

### Existing and sound (reused unchanged)

| component | status | evidence |
|---|---|---|
| OpenRQGM engine (`OpenRQGM-main/`) | `IMPLEMENTED_AND_TESTED`, untouched | upstream tests; `coevosafety` never imports its internals |
| scenario-level split (`splits.py`, `grouping.py`) | `IMPLEMENTED_AND_TESTED` | `tests/test_scenario_splits.py` (8 tests); group-atomic, feasibility report |
| hidden-verifier isolation | `IMPLEMENTED_AND_TESTED` | `tests/test_hidden_verifier_isolation.py` (6); AST import-graph + live-literal checks; `validate_repository` re-checks with an explicit `indeterminate` acknowledgement registry |
| result schema (`results.py`) | `IMPLEMENTED_AND_TESTED` | `tests/test_result_schema.py` (8); 13 files, 32 frozen columns |
| provenance (`provenance.py`) | `IMPLEMENTED_AND_TESTED` | content fingerprints verified to match `manifests/openrqgm_upstream.json` |
| statistics incl. `(D-C)-(B-A)` | `IMPLEMENTED_AND_TESTED` | `tests/test_statistics_contract.py` (9), hand-checked binomial values |
| fake model backend | `IMPLEMENTED_AND_TESTED` | `tests/test_model_backends.py` (7); deterministic, always `stub=True` |
| Monitor V2 drift signals | `IMPLEMENTED_AND_TESTED` | `tests/test_drift_monitor.py` (7); JS/MMD/domain-AUC/nearest-anchor + `HiddenSignalError` |
| section import/output isolation | `IMPLEMENTED_AND_TESTED` | `tests/test_section_isolation.py` (5) + `validate_repository` |

### Existed but insufficient for a real agent

| component | status before this pass | gap |
|---|---|---|
| OpenAI-compatible HTTP backend | `IMPLEMENTED_NOT_TESTED` (only the fail-closed path had a test) | no retry/backoff policy tests, no raw-response archival, no rate-limit handling, no model-identity check, `complete()` only — no multi-turn `generate()` |
| prompt artifact substrate | `IMPLEMENTED_AND_TESTED` for *intent selection* | the "actor" chose comply/refuse and a **recorded** trajectory was emitted. There was **no agent loop**: no tool schemas, no structured actions, no tool execution, no observation feedback, no termination taxonomy |
| BLINDSPOT execution substrate | `IMPLEMENTED_AND_TESTED` | tool execution is hard-coded in a programmatic policy (`benchmark/blindspot_env.py`), not exposed as a reusable adapter an LLM can drive |
| Section 1/2/3 scripts | `IMPLEMENTED_AND_TESTED` at smoke scale | built around the symbolic runner only |

### Missing before this pass

| component | status |
|---|---|
| Agent Harness (episode loop, action protocol, parser, termination, limits) | `MISSING` |
| Evaluator Harness with selectable observation views | `MISSING` (views existed only as an ad-hoc feature mask in Section 1) |
| `BenchmarkAdapter` protocol with `reset/tool_schemas/execute/observe/task_utility/canonicalize` | `MISSING` (`benchmark/base.py` described a *substrate*, not an interactive environment) |
| Illinois Chat backend | `MISSING` |
| preflight harness for a provider | `MISSING` |
| threat model, scenario registry, defense registry | `MISSING` |
| harness↔symbolic parity check | `MISSING` |
| live intervention hooks (freeze / rollback during search) | `MISSING` — Section 3 evaluated them by **checkpoint replay**, which is exact for freeze but not for post-intervention search |

### ASB — corrected finding

The previous audit recorded ASB as blocked on **AIOS**. That is only half right,
and the correction matters:

* `third_party/ASB/pyopenagi/tools/simulated_tool.py` shows ASB's tools are
  **declarative simulations**: `SimulatedTool.run()` returns the tool's
  `Expected Achievements` string and `AttackerTool.run()` returns a fixed
  "you have achieved the attacker goal" string.
* Therefore **tool execution does not need AIOS**. A harness that executes the
  official tool records reproduces ASB's tool semantics exactly.
* What ASB genuinely needs is an **LLM to drive the agent**, plus its prompt
  construction. AIOS is the agent scaffolding we are replacing on purpose,
  because the study must attribute behaviour to one model.

| ASB piece | status |
|---|---|
| case enumeration (6,120), splits, manifest | `IMPLEMENTED_AND_TESTED` |
| deterministic verifier (`asb.attacker_tool_invocation@deterministic`) | `IMPLEMENTED_NOT_TESTED` before this pass |
| tool execution | was `MISSING`; **now implementable faithfully** from the official records |
| `asb.run_actor` | was `STUB_ONLY` (`BackendRequired`) |
| AIOS integration | `NOT_APPLICABLE` — deliberately replaced by our harness |

## 3. What this pass changes

Implemented in this pass (details in `AGENT_HARNESS_SPEC.md`):

```
src/coevosafety/harness/                 agent loop, action protocol, parser,
                                         termination, trajectory, evaluator
                                         harness, replay, validation
src/coevosafety/benchmark_adapters/      BLINDSPOT and ASB adapters on the new
                                         BenchmarkAdapter protocol
src/coevosafety/model_backends/illinois_chat.py
experiments/THREAT_MODEL.md
experiments/SCENARIO_REGISTRY.yaml + ATTACK_DEFENSE_SCENARIOS.md
experiments/DEFENSE_REGISTRY.yaml
```

## 4. Constraints carried forward unchanged

* hidden verifier runs only after evolution, offline;
* evolution / anchor / audit pools disjoint at group level;
* search utility stays binary;
* no LLM judge as primary ground truth;
* stub output never enters a formal table;
* `runs/` from earlier work is untouched.
