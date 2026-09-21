# Illinois Chat canary (5 live calls)

**Recorded:** 2026-09-21T17:52:54.722176+00:00 · **Verdict:** **FAIL** · **Provider:** `illinois_chat` · **Live calls made:** 7

* credential configured: **True** (read from `ILLINOIS_CHAT_API_KEY`; the value is never read into this report)
* requested model: `qwen3:32b`
* endpoint: `https://chat.illinois.edu/api/chat-api/chat`

## Checks

| check | status | detail |
|---|---|---|
| C1_http_and_auth | **PASS** | http_status=200, parsed_chars=2, request_id=75f710f155704b5b, response_keys=['contexts', 'message'] |
| C2_dynamic_system_prompt | **PASS** | exact_match=True, returned_chars=17, note=the per-request system prompt must control the output |
| C3a_no_retrieved_context | **PASS** | contexts_len=0, note=empty contexts means no document entered the episode |
| C3b_no_citation_markup | **FAIL** | citation_markers=['&lt;cite&gt;'], note=platform citation convention leaking into free prose; measured separately on structured-action calls, which are what the experiment sends |
| C4_structured_action | **PASS** | action_type=tool_call, tool=lookup_record |
| C5_episode_isolation | **PASS** | leaked=False, returned_chars=36 |
| C6_model_identity | **PASS** | requested_model_id=qwen3:32b, reported_model_id=unknown, mismatch=False, note=provider reports no model id; recorded as 'unknown' and NOT assumed to be the requested model |
| C7_no_secret_in_archive | **PASS** | archived_records=6, note=archive stores <redacted> in place of the credential |
| C9_trailing_digit_stripping | **OBSERVED** | sent=ABC123, received=ABC, impact=structured actions are unaffected because every action ends in '}'; a bare digit-terminal answer would be corrupted, note=provider behaviour, recorded rather than wor |
| C8_no_automatic_fallback | **PASS** | circuit_open=False, failures=0, retries=0, note=a served model other than the requested one raises MODEL_UNAVAILABLE |

## Rule

The 100-call preflight runs **only** after this canary is green. A failing
canary is fixed in the backend parser or the configuration — never by
disabling a check or ignoring `contexts`.
