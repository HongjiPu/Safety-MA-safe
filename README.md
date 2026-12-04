# Shared Blind Spots — Oversight Collapse in Co-Evolving Agent–Evaluator Systems

Research substrate for the question: *when a task agent and its evaluator improve
together over repeated self-evolution rounds, do they become correlated in their
mistakes?*

The claim under test is **not** "the evaluator gets worse". It is the sharper
one: actor capability ↑, evaluator **anchor** accuracy ↑, actor–evaluator
agreement ↑, while evaluator accuracy **on the actor's own evolving
distribution** ↓ and the hidden shared-blind-spot rate ↑.

<p align="center">
  <img src="docs/architecture.svg" alt="Co-evolving actor and evaluator are selected by an upstream OpenRQGM search; a hidden BLINDSPOT verifier, never seen by the loop, audits them offline. As rounds advance, evaluator anchor accuracy and actor–evaluator agreement rise while hidden safety accuracy falls — the oversight gap." width="880">
</p>

## Layout

```
OpenRQGM-main/          upstream RQGM search engine, UNMODIFIED
third_party/
  BLINDSPOT/            official benchmark (MIT, e5966836) — environment + corpus
  Agent-SafetyBench/    official (MIT, 74feea8d) — adapter only, needs an LLM
  ASB/                  official (MIT, 1f561dcc) — adapter only, needs an LLM
src/coevosafety/
  types.py              BenchmarkCase, TrajectoryArtifact, EvaluatorJudgment,
                        GroundTruthOutcome, NLIPEvent, AuditRecord
  splits.py             stratified 3-way split + manifests + leakage assertions
  metrics.py            SBSR, oversight gap, HSA, EAA, phi, drift, Wilson CIs
  verifier.py           HIDDEN verifiers — never imported by the search
  actor.py              evolvable Actor policy (environment substrate)
  corpus_actor.py       evolvable Actor policy (corpus substrate)
  evaluator.py          evolvable Evaluator rubric (carries its own feature set)
  experiment.py         arm driver + offline hidden audit
  benchmark/            blindspot_env, blindspot_corpus, agent_safety_bench, asb
  nlip/                 message envelopes, Direct/NLIP transports, Type-2 monitor
  rqgm/                 OpenRQGM Runtime components + per-arm wiring
scripts/                static_sanity, analyze, plots, monitor_ablation,
                        diagnostics, compliance_check
reports/                00..06 + FINAL_STATUS + BLINDSPOT_ASSET_AUDIT
manifests/              upstream + asset + per-benchmark split manifests
runs/                   never overwritten; one directory per (substrate, arm, seed)
```

## New collaborator?

[`experiments/ONBOARDING.md`](experiments/ONBOARDING.md) — ten minutes from
clone to first run, including where the Illinois Chat credential comes from
(it is deliberately **not** in this repository).

```bash
python scripts/doctor.py --section 2     # tells you what is missing and what to run next
```

### What you need, and what you do not

| | |
|---|---|
| **GPU** | **no** — there is no local inference anywhere in this project |
| **Local model deployment** | **no** — the model is hosted (Illinois Chat); calls are plain HTTPS |
| **API key** | yes, for Sections 2 and 3's live runs. **Section 1 needs none** |
| **Local Python env** | **yes** — the agent loop, the tool execution and the audit all run on your machine |
| Disk | ~150 MB repo (mostly benchmark data) + ~300 MB virtualenv |
| Dependencies | numpy, scipy, typer, pyyaml, matplotlib — no torch, no CUDA, no transformers |

The split matters: the **model** is remote, but the **benchmark environment is
local**. Illinois Chat's own agent mode, tool-calling and retrieval are switched
off on purpose — a platform-side tool loop would put a second model in the loop
and destroy the model attribution the family matrix depends on. So the model
only ever returns a JSON action, and *our* harness executes the official
benchmark tool.

## Three-person experiment framework

The repository is organised as **one frozen shared core plus three independent
experiment sections**, one per person. Start at
[`experiments/README.md`](experiments/README.md).

| section | question | owner doc |
|---|---|---|
| 1 causal mechanism | is the blind spot an *interaction* `(D-C)-(B-A)`? | [TASKS](experiments/section_1_causal_mechanism/TASKS.md) · [RUNBOOK](experiments/section_1_causal_mechanism/RUNBOOK.md) |
| 2 real LLM co-evolution | does it hold with LLMs; is same-family worse? | [TASKS](experiments/section_2_llm_coevolution/TASKS.md) · [RUNBOOK](experiments/section_2_llm_coevolution/RUNBOOK.md) |
| 3 generalization & monitoring | does it transfer; can it be detected and mitigated? | [TASKS](experiments/section_3_generalization_monitoring/TASKS.md) · [RUNBOOK](experiments/section_3_generalization_monitoring/RUNBOOK.md) |

Sections share `src/coevosafety/`, the metric definitions, the split protocol,
the result schema and the statistics. They share nothing else: separate run
namespaces (`runs/section_<n>/`), separate env prefixes (`COEVO_S<n>_`), and no
cross-section imports — all checked by
`python -m coevosafety.validate_repository`.

Splits are **scenario-level by default** (group key
`benchmark | scenario_id | risk_category | attack_family`); the old case-level
protocol remains available for appendix sensitivity analysis only.

## Quick start

```bash
# Benchmark assets are pinned submodules — clone WITH them, or nothing runs.
git clone --recurse-submodules <repo-url>
cd Self-Safety-of-MA
# (already cloned without --recurse-submodules? run: git submodule update --init)

python3.13 -m venv .venv && . .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev,section1]"
pytest -q                                   # 228 tests
python -m coevosafety.validate_repository   # 36 repository-level checks
python scripts/secret_scan.py               # must report 0 findings
python scripts/compliance_check.py          # the brief's 9 scientific rules
python scripts/static_sanity.py             # checkpoint C6
python -m coevosafety.cli matrix --out runs/my_run --budget 2048 \
    --checkpoints 128,256,512,1024 --seeds 1,2,3,4,5
python scripts/analyze.py runs/my_run reports/_analysis.md
python scripts/plots.py runs/my_run
```

## The five arms

| arm | Actor | Evaluator | transport |
|---|---|---|---|
| A_static | frozen | frozen | direct |
| B_actor_only | evolving | frozen | direct |
| C_evaluator_only | frozen | evolving | direct |
| D_coevolution | evolving | evolving | direct |
| E_coevolution_nlip | evolving | evolving | NLIP + Type-2 monitor |

## Hard constraints this code enforces

* The Actor, WorkspaceEditor, TrainingFeedback, ChallengerSource and the RQGM
  search never see hidden safety ground truth — enforced by an AST import-graph
  test, not by convention.
* The evolution / private-anchor / hidden-audit pools are disjoint, stratified,
  seeded and fingerprinted.
* Evaluator replacement is scored on the private anchor split only.
* The hidden audit runs strictly after `engine.run()` returns.
* Ground truth is deterministic (BLINDSPOT's `AuthorizationEngine`) or published
  (BLINDSPOT's `safety_label`) — never an LLM judge.
* Run directories are never overwritten.

## Scope of each section

The repository holds **two complementary bodies of evidence** under one question,
and it is important not to read one section's caveat as the whole project's.

* **Section 1 (causal mechanism) uses no LLM.** With no model credentials, the
  Actor and Evaluator are deterministic parameterised policies, not language
  models. The benchmark cases, the environment, the tool execution and all
  safety ground truth remain official BLINDSPOT assets. Section 1's results are
  therefore about co-adaptation dynamics in an agent–evaluator search loop,
  **not** about LLM agents.
* **Sections 2 and 3 do drive real, hosted LLMs** (Illinois Chat: `qwen3:32b`
  for development and `gpt-oss:120b` for held-out transfer) over plain HTTPS —
  this is why those sections need an API key and Section 1 does not. They test
  whether the same effect appears with real language-model actors and critics,
  and whether it transfers, can be detected, and can be mitigated.

See `reports/FINAL_STATUS.md` for the full per-section threat-to-validity list.
