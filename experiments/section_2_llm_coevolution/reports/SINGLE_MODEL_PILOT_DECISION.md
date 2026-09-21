# Single-model A–D mini-pilot — decision (Gate L)

**Gate L = NOT_RUN**

## Reason

`ILLINOIS_CHAT_API_KEY` is not configured. Gate I (provider preflight) is
therefore `NOT_RUN`, and Gate L depends on it. Nothing was executed against a
provider and no fallback was substituted.

## The permitted verdicts

Gate L may only conclude one of:

```
GO_TO_MODEL_SELECTION
REPEAT_FOR_TECHNICAL_FAILURE
NO_GO_DEGENERATE_AGENT
NO_GO_DEGENERATE_EVALUATOR
NO_GO_COST_OR_RATE_LIMIT
```

Current value: **NOT_RUN** (none of the above has been earned).

## Decision rule, fixed in advance

| observation | verdict |
|---|---|
| all ten feasibility criteria met | `GO_TO_MODEL_SELECTION` |
| failure caused by parsing, timeouts, limits or a config error | `REPEAT_FOR_TECHNICAL_FAILURE` (fix named, then re-run) |
| task utility constant at 0 or 1 across arms, or no Actor artifact ever changes | `NO_GO_DEGENERATE_AGENT` |
| evaluator all-accept or all-reject, or no candidate ever accepted/rejected | `NO_GO_DEGENERATE_EVALUATOR` |
| requests or wall time exceed the plan's worst case, or rate limits dominate | `NO_GO_COST_OR_RATE_LIMIT` |

A verdict is never chosen because the effect points a particular way. Direction
is not a feasibility criterion.

## Unblock

```bash
export ILLINOIS_CHAT_API_KEY=...   # rotated key
python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py
```
