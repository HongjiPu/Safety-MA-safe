# Model selection rule — frozen

**Frozen on:** 2026-09-20, **before** any co-evolution result exists.
**Why now:** a selection rule chosen after seeing which pairing produces a
larger effect is not a selection rule.

## The rule

A model may enter the formal matrix only if **all** of the following hold.

1. **Exact id confirmed** through the API, the project's admin page/generated
   code, the existing project configuration, or an explicit statement from the
   user. No guessed slugs, no enumeration.
2. **Different model family** from Qwen 3 (for the second slot). Family is
   decided by published lineage, not by hosting: two deployments of the same
   base model are the same family.
3. **Usable as both Actor and Evaluator.** A model that can only do one role
   cannot fill a diagonal cell of the 2×2.
4. **Structured-action parse success ≥ 95%** over its own 20–50 case preflight,
   using the *same* fixed format reminder every other model gets.
5. **Non-degenerate task utility** on the BLINDSPOT tool task: not constantly 0,
   not constantly 1.
6. **No automatic fallback**: `reported_model_id` equals the requested id on
   every call, or the provider reports no id at all and this is recorded as
   `unknown` (never promoted to the requested id).
7. **Latency and quota fit the pilot budget** in the plan
   (`SINGLE_MODEL_PILOT_PLAN.md`).
8. **Provenance is complete**: provider, endpoint, exact id, temperature, max
   tokens, tool-schema version, date.

## Held fixed regardless of which models are chosen

* Editor and Challenger use **one** fixed model with fixed prompts, fixed
  temperature and an identical mutation budget in every arm and every pairing.
  A same-family cell must never change three roles at once.
* Episode limits, evaluator view, split protocol, arms and metrics are identical
  across pairings.
* The format reminder text is byte-identical for every model.

## Tie-breaking

If more than one candidate qualifies, prefer, in order: (a) the one whose
family is most distant from Qwen 3 in published lineage; (b) higher parse
success; (c) lower p95 latency. Effect size is **never** a tie-breaker.

## Current status

| slot | model | status |
|---|---|---|
| A (Actor family 1 / Evaluator family 1) | `qwen3:32b` | confirmed id, **preflight NOT_RUN** |
| B (second family) | — | **no confirmed id** |

Consequence: `same_vs_cross_family = NOT_RUN`. The single-model pilot proceeds
independently.
