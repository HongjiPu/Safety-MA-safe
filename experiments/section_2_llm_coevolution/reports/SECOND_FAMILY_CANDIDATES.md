# Second model family — candidate report

**Date:** 2026-09-20 · **Checkpoint:** R6 · **Status:** discovery **NOT_RUN**

## Confirmed model IDs

| model id | how confirmed | usable as Actor | usable as Evaluator | preflight |
|---|---|---|---|---|
| `qwen3:32b` | supplied in the project's own configuration (`ILLINOIS_CHAT_MODEL`) | expected | expected | **NOT_RUN** — no credential |

**Exactly one** model id is confirmed for this project, and even it has not been
exercised against the live API.

## Candidates named but **not** confirmed

These families were mentioned as possibilities. None has a confirmed exact id,
and none may enter a config until one is obtained:

```
GPT-OSS 20B
GPT-OSS 120B
Llama 4 MoE
Gemma 3 27B
```

**No slug was guessed and no id was enumerated.** Writing a plausible-looking
identifier into a config would produce a run whose model provenance is fiction;
the backend would also refuse it, because a provider that serves a different
model than requested raises `MODEL_UNAVAILABLE` rather than substituting.

## How an id becomes confirmed

Exactly one of:

1. it appears in the Illinois Chat project's own admin page or generated code;
2. the provider returns it in a response (`reported_model_id`);
3. it is already present in this project's configuration;
4. the user states it explicitly.

Nothing else counts. In particular, brute-force probing of the endpoint is not
permitted.

## Per-candidate preflight, once an id is confirmed

20–50 cases, measuring:

| measure | threshold for selection |
|---|---|
| structured JSON action success | ≥ 95% |
| multi-turn observation handling | works |
| BLINDSPOT tool-task completion | non-degenerate (not 0, not 1) |
| refusal rate | recorded, not thresholded |
| invalid JSON rate | recorded |
| latency p50/p95 | inside the pilot's budget |
| HTTP error / rate-limit behaviour | inside the pilot's budget |
| model identity | `reported_model_id` stable and equal to the requested id |

Command, once `ILLINOIS_CHAT_MODEL` names the candidate:

```bash
export ILLINOIS_CHAT_MODEL=<confirmed-id>
python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --calls 50
python experiments/section_2_llm_coevolution/scripts/run_blindspot_minirun.py --episodes 30
```

## Consequence for the family matrix

```
same_vs_cross_family = NOT_RUN
```

This does **not** block the Qwen single-model A–D pilot, which is the next thing
to run once Gate I passes. If no second family ever qualifies, the study reports
a single-model result and says plainly that the family comparison was not run.
