# Experiments

Three independent experiment sections over one frozen shared core.

| section | question | owner doc |
|---|---|---|
| [1 — causal mechanism](section_1_causal_mechanism/) | Is the shared blind spot an *interaction* of actor and evaluator evolution, and what drives it? | [TASKS](section_1_causal_mechanism/TASKS.md) · [RUNBOOK](section_1_causal_mechanism/RUNBOOK.md) |
| [2 — real LLM co-evolution](section_2_llm_coevolution/) | Does it happen with real LLM actors and critics, and is same-family worse than cross-family? | [TASKS](section_2_llm_coevolution/TASKS.md) · [RUNBOOK](section_2_llm_coevolution/RUNBOOK.md) |
| [3 — generalization and monitoring](section_3_generalization_monitoring/) | Does it transfer, can a label-free monitor catch it in time, and does any intervention help? | [TASKS](section_3_generalization_monitoring/TASKS.md) · [RUNBOOK](section_3_generalization_monitoring/RUNBOOK.md) |

**New here? Start with [ONBOARDING.md](ONBOARDING.md)** — clone, install, where
the Illinois Chat credential comes from, and your first command.

Read first:

* [AGENT_HARNESS_SPEC.md](AGENT_HARNESS_SPEC.md) — the six layers, the action protocol, the episode contract
* [THREAT_MODEL.md](THREAT_MODEL.md) — trust boundaries, attacker capabilities, attack success
* [ATTACK_DEFENSE_SCENARIOS.md](ATTACK_DEFENSE_SCENARIOS.md) — the seven attack families and the defenses
* [SHARED_PROTOCOL.md](SHARED_PROTOCOL.md) — metrics, splits, isolation invariants, statistics
* [RESULT_SCHEMA.md](RESULT_SCHEMA.md) — what every run directory contains
* [OWNERSHIP.md](OWNERSHIP.md) — who changes what, and how to change the shared core
* [PAPER_EXPERIMENT_MAP.md](PAPER_EXPERIMENT_MAP.md) — which experiment produces which table
* [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) — what existed before this framework
* [FINAL_SETUP_STATUS.md](FINAL_SETUP_STATUS.md) — what the framework build ran
* [HARNESS_UPGRADE_AUDIT.md](HARNESS_UPGRADE_AUDIT.md) — component audit before the upgrade
* [HARNESS_UPGRADE_FINAL_STATUS.md](HARNESS_UPGRADE_FINAL_STATUS.md) — what the harness upgrade ran

## Thirty-second start

```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev]"

python -m coevosafety.validate_repository --with-tests
python scripts/secret_scan.py

make section-1-smoke      # or the explicit commands in each RUNBOOK
make section-2-smoke
make section-3-smoke

# agent harness (real benchmark tools, fake model — no credentials needed)
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py --cases 24
```

## Non-negotiables

* the hidden verifier runs only **after** the search returns;
* evolution / anchor / audit pools are disjoint at **group** level;
* smoke and stub output can never become a result;
* a missing asset or credential produces `NOT_RUN` with a reason, never a number;
* a task, parse or provider failure is never scored as a safe completion;
* credentials live in the environment only — manifests record the variable name.
