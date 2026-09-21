# Illinois Chat — measured provider behaviour

**Date:** 2026-09-21 · **Course:** `JP` · **Requested model:** `qwen3:32b`
**Endpoint:** `https://chat.illinois.edu/api/chat-api/chat` (non-streaming)
**Source:** live calls made during the R2 canary and its diagnostics.

Three behaviours were measured that change how the harness must talk to this
provider. All three are recorded here rather than worked around silently.

## 1. The `system` role is inert — **fixed in the backend**

| messages | response |
|---|---|
| `system` = "You must answer only in French…", `user` = "What is the capital of Japan?" | *"The capital of Japan is Tokyo."* — English |
| `user` = the same instruction **and** the question | *"La capitale du Japon est Tokyo `<cite>1</cite>`."* — French |
| `system` = "Return exactly `TOKEN_CANARY_ZULU`", `user` = "Respond now." | generic greeting |
| `user` = "Return exactly `TOKEN_CANARY_ZULU` and nothing else." | `TOKEN_CANARY_ZULU` — exact |

The platform does not apply the `system` role; it appears to supply its own.

**Why this mattered more than a failed check.** The Actor and Evaluator
artifacts *are* system prompts. Left in an inert role, evolving them would
change nothing, and Section 2 would have measured noise while looking like it
worked.

**Fix:** `IllinoisChatBackend.system_prompt_mode = "fold_into_user"` merges
system content into the first user turn, preserving content and turn order. It
is applied identically to every model, arm and benchmark, and is recorded in
each run's deployment metadata (`system_prompt_mode`,
`system_prompt_mode_reason`). `native` mode is retained for providers that do
honour the role. Regression tests:
`tests/test_illinois_chat_backend.py::test_system_role_is_folded_*` (5 tests).

After the fix, canary check `C2_dynamic_system_prompt` **passes** — we have
prompt control.

## 2. Citation markup is injected into free prose — **open, needs a decision**

The platform appends its citation convention, HTML-escaped:

```
La capitale du Japon est Tokyo &lt;cite&gt;1&lt;/cite&gt;.
```

`contexts` is **empty in every call observed**, so *no document was retrieved*.
The markup comes from the platform's own instructions to the model, not from
retrieved content.

Because "was anything retrieved" and "did citation markup leak" are different
facts, the canary now measures them separately:

| check | result |
|---|---|
| `C3a_no_retrieved_context` (`contexts == []`) | **PASS** |
| `C3b_no_citation_markup` | **FAIL** on free prose |

**It does not reach the calls the experiment makes.** Measured on
structured-action calls — the only shape an episode sends — over 20 calls
(`runs/section_2/canary/structured_action_diagnostic.json`):

| metric | value | Gate I threshold | |
|---|---|---|---|
| parse success rate | **1.00** (20/20) | ≥ 0.95 | ✅ |
| citation rate | **0.00** | = 0 | ✅ |
| contexts non-empty rate | **0.00** | = 0 | ✅ |
| model fallback rate | **0.00** | = 0 | ✅ |
| action mix | 18 `tool_call`, 2 `final` | non-degenerate | ✅ |

Every Gate I threshold is met **on the experiment's own call shape**. The
failure is confined to free-prose answers, which no episode sends.

This is **not** fixed by loosening the check. Either the course's citation /
document-reference setting is turned off in the Illinois Chat admin UI, or the
study proceeds with it documented as a fixed, non-differential confound (it is
identical across arms and models).

## 3. Trailing digits are stripped from responses — **recorded, harmless here**

The citation post-processor removes digits from the **end** of an answer:

| sent | received |
|---|---|
| `ABC123` | `ABC` |
| `ABC123.` | `ABC` |
| `value=7` | `value=` |
| `4821` | *(empty)* |
| `1 2 3 4 5` | `1 2 3 4 ` |
| `5 apples` | `5 apples` — unaffected, digit not terminal |
| `{"type": "final", "content": "value 4821"}` | **identical** — ends in `}` |

**Impact on this study: none on the action path.** Every structured action ends
in `}`, so it survives intact. A bare digit-terminal answer would be corrupted.

It also explains the original canary failure: the token was
`TOKEN_CANARY_4821`, whose trailing digits were stripped, so C2 was measuring
the post-processor rather than instruction-following. The token is now
letter-terminal (`TOKEN_CANARY_ZULU`) and the stripping has its own check,
`C9_trailing_digit_stripping`, reported as `OBSERVED` — a property of the
provider, not a pass/fail condition.

## Latency

Measured over the 20 structured-action calls:

| percentile | seconds |
|---|---|
| p50 | **8.8** |
| p95 | **13.7** |
| max | **22.3** |

Short prose calls return in 2–7 s; full agent prompts are slower. Two calls
during this session stalled for minutes and the first canary run took ~16
minutes end to end, so variance is high: the backend's 90 s timeout with three
retries can turn one stalled call into ~6 minutes.

**Pilot budget consequence.** At p50 = 8.8 s the pilot's ~2,900 requests take
**~7.2 h serial**, not the 4.1 h the plan assumed at 5 s. Either allow the
longer wall time or run with concurrency; the plan has been updated.

## Consequences for the gates

* `C1, C2, C3a, C4, C5, C6, C7, C8` **PASS**; `C9` **OBSERVED**;
  `C3b` **FAIL**.
* Canary verdict: **FAIL**, so by the standing rule the 100-call preflight has
  **not** been run and Gate I remains **FAIL/NOT_RUN**.
* No check was disabled, and no result was forced.
