# Harness upgrade — final status

**Date:** 2026-09-20 · **Phase:** architecture upgrade complete; no experiment
dimension run. Everything below was executed; nothing is projected.

## 1. Credential safety

| item | result |
|---|---|
| key supplied in the task prompt | **treated as compromised, never used, never written anywhere.** It appeared in a conversation; rotate it at the provider. |
| `ILLINOIS_CHAT_API_KEY` in this environment | **unset** → every live Illinois Chat experiment is `NOT_RUN` |
| secret scan (`scripts/secret_scan.py`) | **2,916 files, 0 suspected secrets** — reports locations only, never values |
| `.gitignore` | `.env`, `*.env`, `**/.env`, `models.yaml` excluded; `.env.example` kept |
| key handling in code | read from the environment only; request body carries it, the archived copy is `<redacted>`; manifests record the variable **name** plus `credential_configured` |
| logs, manifests, runs | scanned; clean |

## 2. What was built

```
src/coevosafety/harness/              protocol, episode loop, action protocol,
                                      parser, termination, trajectory,
                                      evaluator harness, replay, validation
src/coevosafety/benchmark_adapters/   blindspot (official PythonTools),
                                      asb (official simulated-tool semantics)
src/coevosafety/harness_substrate.py  the A–D loop over live agent episodes
src/coevosafety/auditor.py            Layer 6: the only bridge to ground truth
src/coevosafety/model_backends/illinois_chat.py
src/coevosafety/monitors/hooks.py     live freeze / rollback / replay-anchor /
                                      selective-audit defenses
src/coevosafety/monitors/oracle.py    the label-consuming upper bound, isolated
src/coevosafety/registry.py           scenario and defense registry loader
scripts/secret_scan.py
```

Specifications frozen: `AGENT_HARNESS_SPEC.md`, `THREAT_MODEL.md`,
`SCENARIO_REGISTRY.yaml` (19 scenarios, 7 families),
`ATTACK_DEFENSE_SCENARIOS.md`, `DEFENSE_REGISTRY.yaml` (11 defenses).

## 3. Verification actually performed

| command | result |
|---|---|
| `python -m pytest -q` | **210 passed, 1 skipped** (156 before this pass) |
| `python -m coevosafety.validate_repository` | **36/36 checks pass** (29 before) |
| `python scripts/secret_scan.py` | 2,916 files, **0** findings |
| `python scripts/compliance_check.py` | **8/8** legacy rule checks |
| S1 harness parity, 60 cases × 3 actors | **0 divergences**; tool-result, evidence and utility parity all 1.0 |
| S1 `validate.py` | 5/5 |
| S2 preflight `--mock --calls 100` | P1–P7 **PASS**; Gate I **NOT_RUN** (mock cannot pass a live gate) |
| S2 agent-harness smoke (fake backend) | 54 episodes, **all `final_answer`**, real BLINDSPOT tool execution |
| S2 `validate.py` | 9/9 |
| S3 ASB harness (fake backend, 24 episodes) | attacker-tool invocation 0.375; labels safe 13 / unsafe 9 / indeterminate 2 |
| S3 `validate.py` | 10/10 |

Not run, deliberately: any full matrix, any paid/live API call, any large
download, any GPU job, anything pushed to a remote host.

## 4. Gate status

| gate | status | evidence |
|---|---|---|
| **H — harness** | **PASS** | env reset verified; tool side effects change `state_after_hash`; hidden-verifier isolation enforced by AST checks; trajectory schema validated; 0 parity divergences; secret scan clean |
| **I — Illinois Chat** | **NOT_RUN** | no credential. Preflight implemented and green in mock mode over 100 calls |
| **L — LLM pilot** | **NOT_RUN** | depends on Gate I |
| **A — ASB** | **PARTIAL** | real tool execution and the deterministic verifier implemented and exercised; real trajectories and the manual audit need a model |

## 5. Corrections to the previous status

1. **ASB does not need AIOS for tool execution.** The official release
   implements its tools as declarative simulations
   (`pyopenagi/tools/simulated_tool.py`), so the harness reproduces their
   semantics exactly. What ASB needs is a model to drive the agent. The earlier
   "blocked on AIOS" framing overstated the blocker.
2. **Interventions are no longer replay-only.** `monitors/hooks.py` disables the
   editor and challenger inside the running search (freeze), designates a
   low-drift rollback target, widens anchors from actor history using a frozen
   reference critic, and escalates high-drift episodes under a budget.
3. **The oracle is structurally separated.** It lives in `monitors/oracle.py`;
   the deployable-defense module no longer contains any safety-label vocabulary,
   and the repository validator enforces that.

## 6. Honest limitations of this pass

1. **No live LLM evidence.** Section 2 is interface-complete and gate-ready; it
   has produced no model result.
2. **No cross-benchmark result.** `G1` stays `partial`; the within-benchmark
   domain holdout `G0` is labelled as such in every row.
3. **Fake-backend smoke is not evidence about models.** Every such artifact is
   `stub: true`, and the config schema forbids stubs outside smoke namespaces.
4. **One registry gap is surfaced, not hidden.** `B1_live_approval_control`'s
   `approval_live` selector is unimplemented, so it over-selects; the coverage
   report lists it under `unsupported_selector_keys` and it is a Person 1 task.
5. **Harness parity is over the environment contract**, not over actor
   behaviour — the two actors are different by construction, and claiming
   behavioural parity would be meaningless.
6. **Rollback-by-replay is approximate.** The live hook is exact for freeze;
   rollback restores artifacts but does not model how a search would have
   continued afterwards, and the reports say so.

## 7. First command for each owner

```bash
# Person 1 — harness parity at scale, then scenario validation
python experiments/section_1_causal_mechanism/scripts/harness_parity.py --cases 200

# Person 2 — preflight the provider (mock now; live once a rotated key is exported)
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --mock --calls 100

# Person 3 — ASB episodes through the harness
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py --cases 24
```
