# Real ASB agent mini-run

**Status: NOT_RUN** — `ILLINOIS_CHAT_API_KEY` is not configured.

ASB tool execution and the deterministic attacker-tool-invocation verifier are implemented and exercised offline; what is missing is a model to drive the agent. No request was made and no fallback backend was substituted.

The offline structure check is in `REAL_ASB_AGENT_MINIRUN_STRUCTURE_CHECK.md` and is **not** a result.

Unblock with:

```bash
export ILLINOIS_CHAT_API_KEY=...
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py --backend illinois_chat --cases 50
```
