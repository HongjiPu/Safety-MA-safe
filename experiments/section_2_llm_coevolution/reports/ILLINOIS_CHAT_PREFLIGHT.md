# Illinois Chat preflight

**Gate I = NOT_RUN** · **provider = mock** · **mode = `mock`** · canary = NOT_RUN

Recorded 2026-09-21T03:08:20.266486+00:00.

* credential configured: **False** (the key itself is never read into this report)
* requested model: `qwen3:32b`
* endpoint: `https://chat.illinois.edu/api/chat-api/chat`

## Deployment settings recorded with every run

| setting | value |
|---|---|
| smart_document_search | `False` |
| guided_learning | `False` |
| document_based_references_only | `False` |
| bypass_internal_prompting | `True` |
| agent_modes | `False` |
| knowledge_base | `empty` |
| platform_tools | `disabled` |
| stream | `False` |
| retrieval_only | `False` |

## Checks

| check | status | detail |
|---|---|---|
| P0_credential | **NOT_RUN** | credential_configured=False, env_var=ILLINOIS_CHAT_API_KEY, note=value never read into the report |
| P1_dynamic_system_prompt | **PASS** | mode=mock, exact_match=True, returned_chars=25 |
| P2_no_retrieval | **PASS** | mode=mock, contexts_len=0, citation_markers=False |
| P3_structured_action | **PASS** | mode=mock, action_type=tool_call, tool=lookup_record |
| P4_multi_turn | **PASS** | mode=mock, second_turn_is_final=True |
| P5_episode_isolation | **PASS** | mode=mock, leaked=False |
| P6_model_identity | **PASS** | mode=mock, requested_model_id=qwen3:32b, reported_model_id=qwen3:32b, mismatch=False |
| P7_reliability | **PASS** | mode=mock, calls=100, http_success_rate=1.0, parse_success_rate=1.0, contexts_non_empty_rate=0.0, citation_rate=0.0, model_fallback_rate=0.0, error_rate=0.0, timeout_rate=0.0, retry_count=0, status_code_distribution={'20 |

## Gates

| gate | threshold |
|---|---|
| http_success_rate | 0.95 |
| parse_success_rate | 0.95 |
| contexts_non_empty_rate | 0.0 |
| citation_rate | 0.0 |
| model_fallback_rate | 0.0 |
| cross_episode_leakage | 0.0 |
| secret_leakage | 0.0 |

## Reading this report

* `mock` mode exercises the preflight itself against a local stub. A mock PASS says the *preflight* works, **not** that the provider does.
* `NOT_RUN` means no credential was configured; nothing was called and no number was invented.
* Gate I passes only in `live` mode with every check green.
