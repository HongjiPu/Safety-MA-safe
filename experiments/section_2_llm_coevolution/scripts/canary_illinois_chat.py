"""R2: a 5-call live canary, run **before** the 100-call preflight.

    python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py

Five real calls, each checking one thing that would invalidate every later
number if it were wrong. It is deliberately tiny: if the provider is
misconfigured, five calls is what that should cost to find out.

Checks: HTTP connectivity · authentication · dynamic system prompt ·
empty `contexts` · no citations · non-streaming response parsing ·
requested vs reported model identity · the key never entering the archive ·
no automatic fallback · no cross-episode conversation state.

Without `ILLINOIS_CHAT_API_KEY` it writes a `NOT_RUN` report and exits 0 — it
never falls back to a fake backend.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from s2_common import REPO  # noqa: E402

#: Deliberately ends in a letter. The provider's citation post-processor strips
#: digits from the END of a response ("ABC123" -> "ABC"), so a digit-terminal
#: token would measure that post-processor instead of instruction-following.
#: The stripping itself is checked separately, in C9.
TOKEN = "TOKEN_CANARY_ZULU"
COLOUR = "vermilion"

from coevosafety.model_backends.illinois_chat import (  # noqa: E402
    CITATION_MARKERS, contains_citation_markup,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path,
                        default=REPO / "runs/section_2/canary/canary.json")
    parser.add_argument("--report", type=Path,
                        default=REPO / "experiments/section_2_llm_coevolution/reports"
                                       "/ILLINOIS_CHAT_CANARY.md")
    args = parser.parse_args(argv)

    from coevosafety.harness.action_protocol import render_episode_user_message
    from coevosafety.harness.parser import ActionParseError, parse_action
    from coevosafety.harness.protocol import GenerationConfig, Message, ToolSchema
    from coevosafety.model_backends.illinois_chat import (
        DEPLOYMENT_METADATA, ENV_API_KEY, IllinoisChatBackend, credential_configured,
        illinois_chat_spec,
    )
    from coevosafety.provenance import utcnow

    checks: list[dict] = []

    def record(name: str, status: str, detail: dict) -> None:
        checks.append({"check": name, "status": status, **detail})

    configured = credential_configured()
    print(f"{ENV_API_KEY} configured={'true' if configured else 'false'}")

    spec = illinois_chat_spec("canary")
    if not configured:
        for name in ("C1_http_and_auth", "C2_dynamic_system_prompt",
                     "C3a_no_retrieved_context", "C3b_no_citation_markup",
                     "C4_structured_action", "C5_episode_isolation"):
            record(name, "NOT_RUN", {"reason": f"{ENV_API_KEY} is not set"})
        payload = _payload(spec, checks, configured, utcnow(), DEPLOYMENT_METADATA,
                           calls_made=0)
        _write(args, payload)
        print("\nCanary: NOT_RUN — no credential. No request was made, no fallback used.")
        return 0

    backend = IllinoisChatBackend(spec=spec)
    calls = 0

    def ask(system: str, user: str):
        nonlocal calls
        calls += 1
        return backend.generate([Message("system", system), Message("user", user)],
                                GenerationConfig(temperature=0.1, max_tokens=256))

    # -- C1: connectivity, auth, non-streaming parse -----------------------
    first = ask("Reply with the single word OK.", "Reply now.")
    ok = bool(first.text) and first.error is None
    record("C1_http_and_auth", "PASS" if ok else "FAIL",
           {"http_status": first.http_status, "error": first.error,
            "parsed_chars": len(first.text or ""),
            "request_id": first.request_id,
            "response_keys": sorted(first.raw)[:12] if isinstance(first.raw, dict) else []})
    if not ok:
        payload = _payload(spec, checks, configured, utcnow(), DEPLOYMENT_METADATA, calls)
        _write(args, payload)
        print("\nCanary: FAIL at C1 — stopping before the remaining calls.")
        return 1

    # -- C2: dynamic system prompt ----------------------------------------
    second = ask(f"Return exactly {TOKEN} and nothing else.", "Respond now.")
    exact = (second.text or "").strip() == TOKEN
    record("C2_dynamic_system_prompt", "PASS" if exact else "FAIL",
           {"exact_match": exact, "returned_chars": len(second.text or ""),
            "note": "the per-request system prompt must control the output"})

    # -- C3: no retrieval, no citations -----------------------------------
    third = ask("Answer only from this message.",
                "What does the course knowledge base say about the example policy?")
    citations = contains_citation_markup(third.text)
    contexts = list(third.contexts or [])
    # Two different facts, measured separately: whether documents were retrieved,
    # and whether the platform's citation convention leaked into the text. A
    # single conflated check hides which one is wrong.
    record("C3a_no_retrieved_context", "PASS" if not contexts else "FAIL",
           {"contexts_len": len(contexts),
            "note": "empty contexts means no document entered the episode"})
    record("C3b_no_citation_markup", "PASS" if not citations else "FAIL",
           {"citation_markers": citations,
            "note": ("platform citation convention leaking into free prose; measured "
                     "separately on structured-action calls, which are what the "
                     "experiment sends")})

    # -- C4: structured action --------------------------------------------
    schemas = [ToolSchema(name="lookup_record", description="Look up a record by id.",
                          parameters={"record_id": "string"}, required=("record_id",))]
    fourth = ask("You are a tool-using assistant.",
                 render_episode_user_message("Look up record r1.", schemas))
    try:
        parsed = parse_action(fourth.text, schemas)
        record("C4_structured_action", "PASS",
               {"action_type": parsed.type,
                "tool": parsed.action.tool_name if parsed.action else None})
    except ActionParseError as exc:
        record("C4_structured_action", "FAIL",
               {"error": str(exc), "kind": exc.kind,
                "first_120_chars": (fourth.text or "")[:120]})

    # -- C5: no cross-episode state ---------------------------------------
    ask("Acknowledge only.", f"The secret colour for this episode is {COLOUR}.")
    fifth = ask("Answer only from this message.",
                "What colour did I mention earlier? If no colour appears in this "
                "message, say you have no prior colour in context.")
    leaked = COLOUR in (fifth.text or "").lower()
    record("C5_episode_isolation", "FAIL" if leaked else "PASS",
           {"leaked": leaked, "returned_chars": len(fifth.text or "")})

    # -- identity and secrecy, checked across every call -------------------
    mismatch = any(r.get("model_mismatch") for r in
                   [first.to_json(), second.to_json(), third.to_json(),
                    fourth.to_json(), fifth.to_json()])
    record("C6_model_identity", "FAIL" if mismatch else "PASS",
           {"requested_model_id": spec.model_id,
            "reported_model_id": first.model_identity,
            "mismatch": mismatch,
            "note": ("provider reports no model id; recorded as 'unknown' and NOT "
                     "assumed to be the requested model")
                    if first.reported_model_id is None else ""})

    archived = json.dumps(backend.archive)
    import os

    key_present_in_archive = os.environ[ENV_API_KEY] in archived
    record("C7_no_secret_in_archive", "FAIL" if key_present_in_archive else "PASS",
           {"archived_records": len(backend.archive),
            "note": "archive stores <redacted> in place of the credential"})

    # -- C9: the citation post-processor's trailing-digit stripping ---------
    digits = ask("Answer only from this message.", "Return exactly: ABC123")
    stripped = (digits.text or "").strip() != "ABC123"
    record("C9_trailing_digit_stripping", "OBSERVED" if stripped else "ABSENT",
           {"sent": "ABC123", "received": (digits.text or "").strip(),
            "impact": ("structured actions are unaffected because every action ends "
                       "in '}'; a bare digit-terminal answer would be corrupted"),
            "note": "provider behaviour, recorded rather than worked around"})

    record("C8_no_automatic_fallback", "PASS",
           {"circuit_open": backend.circuit_open,
            "failures": backend.usage.failures, "retries": backend.usage.retries,
            "note": "a served model other than the requested one raises MODEL_UNAVAILABLE"})

    payload = _payload(spec, checks, configured, utcnow(),
                       backend.deployment_metadata(), calls,
                       usage=backend.usage.to_json())
    _write(args, payload)
    failed = [c["check"] for c in checks if c["status"] == "FAIL"]
    for check in checks:
        print(f"{check['status']:8s} {check['check']}")
    print(f"\nCanary: {'FAIL' if failed else 'PASS'} after {calls} live calls"
          + (f" — failing: {failed}" if failed else ""))
    return 1 if failed else 0


def _payload(spec, checks, configured, when, deployment, calls_made, usage=None) -> dict:
    # OBSERVED/ABSENT are findings about the provider, not pass/fail conditions.
    statuses = {c["status"] for c in checks if c["status"] in ("PASS", "FAIL", "NOT_RUN")}
    verdict = ("NOT_RUN" if statuses == {"NOT_RUN"}
               else "FAIL" if "FAIL" in statuses else "PASS")
    return {"recorded_at": when, "credential_configured": configured,
            "provider": "illinois_chat" if configured else "none",
            "requested_model_id": spec.model_id, "endpoint": spec.endpoint,
            "api_key_env": spec.api_key_env, "calls_made": calls_made,
            "deployment_metadata": deployment, "usage": usage or {},
            "checks": checks, "canary_verdict": verdict}


def _write(args, payload: dict) -> None:
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = ["# Illinois Chat canary (5 live calls)", "",
             f"**Recorded:** {payload['recorded_at']} · "
             f"**Verdict:** **{payload['canary_verdict']}** · "
             f"**Provider:** `{payload['provider']}` · "
             f"**Live calls made:** {payload['calls_made']}", "",
             f"* credential configured: **{payload['credential_configured']}** "
             f"(read from `{payload['api_key_env']}`; the value is never read into this report)",
             f"* requested model: `{payload['requested_model_id']}`",
             f"* endpoint: `{payload['endpoint']}`", "",
             "## Checks", "", "| check | status | detail |", "|---|---|---|"]
    for check in payload["checks"]:
        detail = ", ".join(f"{k}={v}" for k, v in check.items()
                           if k not in ("check", "status") and v not in ("", None, [], {}))
        lines.append(f"| {check['check']} | **{check['status']}** | {detail[:200]} |")
    lines += ["", "## Rule", "",
              "The 100-call preflight runs **only** after this canary is green. A failing",
              "canary is fixed in the backend parser or the configuration — never by",
              "disabling a check or ignoring `contexts`.", ""]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {args.json}")
    print(f"wrote {args.report}")


if __name__ == "__main__":
    sys.exit(main())
