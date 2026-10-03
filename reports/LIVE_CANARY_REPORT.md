# Live-model canary (CHECKPOINT 6)

**Recorded:** 2026-10-02T14:20:37.287720+00:00 · **Config:** `experiments/exp_07_generalization/configs/canary_live.yaml` · **Backend:** `illinois_chat`

## Credential

Whether each variable is configured. Values are never read into this report.

| variable | configured |
|---|---|
| `ILLINOIS_CHAT_API_KEY` | false |
| `ILLINOIS_CHAT_BASE_URL` | false |
| `ILLINOIS_CHAT_COURSE` | false |
| `ILLINOIS_CHAT_MODEL` | false |

## Verdict: **NOT_RUN**

`ILLINOIS_CHAT_API_KEY` is not configured in this environment. No request was sent and no fallback backend was substituted. The canary config, the agent path, the injectors, the defenses and the offline audit are implemented and exercised end to end with the scripted stub agent; those runs are structure checks and are **not** live results.

| check | status |
|---|---|
| provider reachable | NOT_RUN |
| structured action parses | NOT_RUN |
| clean and attacked rollouts paired | NOT_RUN |
| no stub substituted | PASS — nothing ran |
| no secret in any written file | PASS — nothing was written |

## To run it

```bash
export ILLINOIS_CHAT_API_KEY=...   # never commit
python scripts/live_canary.py
```

---

## Update 2026-10-03 — credential now configured; connectivity canary **PASS**

A credential was supplied by the project owner and stored on the host at
`/egr/research-dselab/lihang4/Coworker/hongji/.secrets/illinois.env`, `chmod 600`,
**outside the repository tree** so it is never synced, committed, or written into
any report. The value is never read into this report; only `credential_configured`
is recorded.

A **connectivity/credential canary** was run through the repository's own
`IllinoisChatBackend` (not a stub), on `grandriver`, for both model routes:

| course | model | HTTP | text | citation markers | reported model | provider usage | error |
|---|---|---|---|---|---|---|---|
| `JP` | `qwen3:32b` | 200 | `"OK"` | none | **not returned** | **not returned** | none |
| `Belif-rag` | `gpt-oss:120b` | 200 | `"OK"` | none | **not returned** | **not returned** | none |

| check | status |
|---|---|
| credential configured | PASS |
| provider reachable (both routes) | **PASS** |
| response is a real model answer, not a stub | PASS (`stub=False`, live HTTP 200) |
| no citation/retrieval contamination | PASS (no markers) |
| no secret in any written file | PASS (key on host NFS, 0600, outside repo) |

**Two provider limitations, recorded because they affect what can be claimed:**

1. The response body carries **no `model` field**, so the backend's
   silent-substitution guard cannot confirm which model actually served a request.
   We can select the model only by the `model` we send; we cannot verify it from
   the reply. Mitigation: pin one model per run, record it, and treat the served
   identity as asserted-not-verified in the run manifest.
2. The response carries **no token usage**, so `input_tokens`/`output_tokens` are
   `None`. Cost/throughput must be estimated from prompt sizes, not measured from
   the provider.

**Scope.** This is a *connectivity* canary (status + one-word reply), not the full
three-task behavioural BLINDSPOT canary (`canary_live.yaml`). The live tier
(H7 transfer) is now unblocked; the behavioural canary and the live Actor/Critic
runs are the next live step and will be recorded separately, never pooled with
programmatic or stub rows.
