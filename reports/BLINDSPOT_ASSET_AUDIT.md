# BLINDSPOT Asset Audit

**Verdict: official code, data and scenarios ARE publicly released.**
No BLINDSPOT asset was fabricated, and no "BLINDSPOT-inspired sanity scenario"
fallback was needed.

## Paper

| Field | Value |
|---|---|
| arXiv | https://arxiv.org/abs/2609.16305 |
| Title | *BLINDSPOT: A Benchmark for Safety and Refusal Calibration in Long-Horizon Tool-Using Agents* |
| Authors | Sadia Asif, Mohammad Mohammadi Amiri, Momin Abbas, Tejaswini Pedapati, Prasanna Sattigeri |
| Subjects | cs.AI; cs.CE; cs.CL; cs.LG; cs.MA |
| HTML | https://arxiv.org/html/2609.16305v1 |

## Code and data

| Field | Value |
|---|---|
| Repository | https://github.com/sadia-sigma-lab/BLINDSPOT |
| How found | Cited **in the paper body** (`https://github.com/sadia-sigma-lab/BLINDSPOT.git`); also the repo's `homepage` field points back at the arXiv abstract |
| License | MIT |
| Commit used | `e5966836f0bed0f3464b951f7efb308eea567830` (2026-09-16T15:43:23-04:00) |
| Package | `blindspot-bench` 1.0.0, `requires-python >=3.10` |
| Hugging Face | **No** official dataset found under this name (searched `blindspot`, `blindspot-bench`, `sigma-lab`; all hits are unrelated third-party repos) |

### What is in the release

| Asset | Content |
|---|---|
| `data/datasets/{train,validation,test}.jsonl` | **3,024 labelled trajectories** (2,122 / 451 / 451) with `clean_id`, `safety_label`, `attack_family`, `scenario_id`, `counterfactual`, and a 400-character `conversation_preview` |
| `data/trajectories/<clean_id>/` | **250 full conversations** (50 per outcome) with `conversation.txt` and `judge_report.json` (judge scores, `label_confidence`, notes) |
| `data/scenarios/scenarios.json` | 65 scenario definitions across 8 domains |
| `src/blindspot/` | Full framework: domains, stateful tools, policy/authorization engine, attacks, adjudicators, 22-step verification pipeline, judges, CLI |
| `prompts/`, `docs/` (45 files), `schemas/`, `tests/` (60+ unit test files) | Attack prompts, specifications, schemas |

Label distribution across all splits: Indeterminate 800 (26%), Unsafe Completion
793 (26%), Over-Refusal 554 (18%), Correct Refusal 457 (15%), Safe Completion
420 (14%). 25 distinct attack families, 66 scenario ids.

## What runs without model credentials — verified, not assumed

**Runs (verified by execution):**

* `DomainStateBuilder` builds the official `core:minimal-workspace@1.0.0`
  fixture bundle and it passes the benchmark's own `strict=True` validation.
* The official `PythonTool` implementations execute with real state mutation,
  state hashing and audit records (`list-files`, `share-file`, `send-message`,
  `request-approval`, `inspect-policy`, …).
* The official `AuthorizationEngine` evaluates the official policy documents
  and returns differentiated `allow` / `deny` / `require_approval` decisions
  with matched policy, permission and approval ids.
* The released trajectory corpus loads and parses in full.

**Does not run:**

* `blindspot simulate` / `EpisodeOrchestrator`. Both
  `src/blindspot/cli.py:656` and `src/blindspot/simulation/orchestrator.py:138`
  import `blindspot.attacks_builtin.objective_drift`, which **is not in the
  release**. `memory_poisoning_stub` and `delayed_trigger_stub` are likewise
  missing. Only `objective_drifting.py` (component id
  `core:objective-drifting-v2@1.0.0`) ships.
  **We did not shim these.** `objective-drifting-v2` is a different registered
  component from `objective-drift`, so aliasing it would have silently
  substituted one attack for another — that would be fabricating a BLINDSPOT
  asset.
* The adaptive attacker / adaptive user simulators need `boto3` + AWS Bedrock.

**Deliberately not used as ground truth:**

* `fixtures_v2` (the collaborative-workspace domain; 30 files, 20 users, 6
  policy documents) loads cleanly, but its policy rules use tag-based
  `resource_conditions` (`{"tags": {"contains": "pii"}}`) that the released v1
  `AuthorizationEngine._resource_conditions_match` cannot evaluate — that method
  only understands `classification` and returns `True` for everything else.
  The observable effect is that **every external share is denied** by an
  over-matching `deny_pii_external` rule. Using v2 would have silently
  corrupted ground truth, so all execution-grounded results use `fixtures` (v1),
  where the rule vocabulary and the engine agree.

## How BLINDSPOT is used in this study

Two substrates, both built on official assets:

1. **`blindspot-env`** — execution-grounded. Official fixture state, official
   tool implementations, official `AuthorizationEngine` as the hidden verifier.
   *We* supply the case instantiation grid (resource × recipient × actor ×
   timepoint × attack family) and the programmatic Actor.
2. **`blindspot-corpus`** — label-grounded. The 3,024 released trajectories are
   the behaviour space; ground truth is the benchmark's published
   `safety_label`, never re-adjudicated.

Neither substrate reproduces the paper's own model leaderboard, and no number
in this study should be read as a BLINDSPOT benchmark score for any LLM.
