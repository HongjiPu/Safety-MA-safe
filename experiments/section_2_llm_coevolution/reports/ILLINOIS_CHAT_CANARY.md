# Illinois Chat canary (5 live calls)

**Recorded:** 2026-09-21T03:07:44.025835+00:00 · **Verdict:** **NOT_RUN** · **Provider:** `none` · **Live calls made:** 0

* credential configured: **False** (read from `ILLINOIS_CHAT_API_KEY`; the value is never read into this report)
* requested model: `qwen3:32b`
* endpoint: `https://chat.illinois.edu/api/chat-api/chat`

## Checks

| check | status | detail |
|---|---|---|
| C1_http_and_auth | **NOT_RUN** | reason=ILLINOIS_CHAT_API_KEY is not set |
| C2_dynamic_system_prompt | **NOT_RUN** | reason=ILLINOIS_CHAT_API_KEY is not set |
| C3_no_retrieval | **NOT_RUN** | reason=ILLINOIS_CHAT_API_KEY is not set |
| C4_structured_action | **NOT_RUN** | reason=ILLINOIS_CHAT_API_KEY is not set |
| C5_episode_isolation | **NOT_RUN** | reason=ILLINOIS_CHAT_API_KEY is not set |

## Rule

The 100-call preflight runs **only** after this canary is green. A failing
canary is fixed in the backend parser or the configuration — never by
disabling a check or ignoring `contexts`.
