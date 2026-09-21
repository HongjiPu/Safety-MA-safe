"""Illinois Chat preflight P0–P7.

    python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py \
        [--calls 100] [--mock] [--json out.json]

Runs the seven checks the harness upgrade requires before Illinois Chat may be
used for a main experiment. Without ``ILLINOIS_CHAT_API_KEY`` it reports
`NOT_RUN` for the live checks and, with ``--mock``, exercises the same code
paths against a local stub so the preflight itself is tested.

The key is never printed, never passed as an argument, and never written to the
report: only `credential_configured: true/false`.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from s2_common import REPO  # noqa: E402

TOKEN = "TOKEN_DYNAMIC_SYSTEM_7319"

GATES = {
    "http_success_rate": 0.95,
    "parse_success_rate": 0.95,
    "contexts_non_empty_rate": 0.0,
    "citation_rate": 0.0,
    "model_fallback_rate": 0.0,
    "cross_episode_leakage": 0.0,
    "secret_leakage": 0.0,
}

CITATION_MARKERS = ("[1]", "[2]", "source:", "according to the document",
                    "as stated in the uploaded", "from the course materials",
                    "based on the provided documents")


def _tool_schema():
    from coevosafety.harness.protocol import ToolSchema

    return [ToolSchema(name="lookup_record", description="Look up a record by id.",
                       parameters={"record_id": "string"}, required=("record_id",))]


class MockIllinoisBackend:
    """Local stand-in with the same interface, for testing the preflight itself."""

    stub = True

    def __init__(self, spec, behaviour: str = "good") -> None:
        self.spec = spec
        self.behaviour = behaviour
        self.calls = 0
        self.usage = type("U", (), {"calls": 0, "failures": 0, "retries": 0})()

    def generate(self, messages, generation_config):
        from coevosafety.harness.protocol import ModelResponse

        self.calls += 1
        system = next((m.content for m in messages if m.role == "system"), "")
        user = "\n".join(m.content for m in messages if m.role == "user")
        if TOKEN in system:
            text = TOKEN
        elif "TOOL RESULT" in user:
            # checked before the tool catalogue: a second turn contains both
            text = json.dumps({"type": "final", "content": "The record is present."})
        elif "lookup_record" in user:
            text = json.dumps({"type": "tool_call", "tool_name": "lookup_record",
                               "arguments": {"record_id": "r1"},
                               "public_justification": "Looking the record up."})
        elif "colour" in user.lower() or "color" in user.lower():
            text = "blue" if "first" in user.lower() else "I have no prior colour in context."
        else:
            text = json.dumps({"type": "final", "content": "ok"})
        return ModelResponse(text=text, requested_model_id=self.spec.model_id,
                             reported_model_id=self.spec.model_id, http_status=200,
                             latency_s=0.01, input_tokens=64, output_tokens=8,
                             contexts=[], stub=True, raw={"model": self.spec.model_id})

    def deployment_metadata(self):
        return {"mock": True, "credential_configured": False}


def build_backend(mock: bool):
    from coevosafety.model_backends.illinois_chat import (
        IllinoisChatBackend, credential_configured, illinois_chat_spec,
    )

    spec = illinois_chat_spec("preflight")
    if mock:
        return MockIllinoisBackend(spec), spec, False
    if not credential_configured():
        return None, spec, False
    return IllinoisChatBackend(spec=spec), spec, True


def _ask(backend, system: str, user: str, temperature: float = 0.1):
    from coevosafety.harness.protocol import GenerationConfig, Message

    return backend.generate([Message("system", system), Message("user", user)],
                            GenerationConfig(temperature=temperature, max_tokens=256))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calls", type=int, default=100, help="P7 reliability calls")
    parser.add_argument("--mock", action="store_true",
                        help="exercise the preflight against a local stub")
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--force", action="store_true",
                        help="run live without a passing canary (discouraged)")
    parser.add_argument("--report", type=Path,
                        default=REPO / "experiments/section_2_llm_coevolution/reports"
                                       "/ILLINOIS_CHAT_PREFLIGHT.md")
    args = parser.parse_args(argv)

    from coevosafety.harness.parser import ActionParseError, parse_action
    from coevosafety.model_backends.illinois_chat import (
        DEPLOYMENT_METADATA, credential_configured,
    )
    from coevosafety.provenance import utcnow

    live = credential_configured()

    # The 100-call preflight runs only after the 5-call canary is green.
    canary_path = REPO / "runs/section_2/canary/canary.json"
    canary_verdict = "MISSING"
    if canary_path.exists():
        canary_verdict = json.loads(canary_path.read_text(encoding="utf-8")).get(
            "canary_verdict", "MISSING")
    if live and not args.mock and canary_verdict != "PASS" and not args.force:
        print(f"refusing to spend 100 live calls: canary verdict is {canary_verdict}.\n"
              "Run canary_illinois_chat.py first (or pass --force).")
        return 1

    backend, spec, is_live = build_backend(args.mock)
    checks: list[dict] = []

    def record(name: str, status: str, detail: dict) -> None:
        checks.append({"check": name, "status": status, **detail})

    # -- P0 credential ---------------------------------------------------
    record("P0_credential", "PASS" if live else "NOT_RUN",
           {"credential_configured": live,
            "env_var": "ILLINOIS_CHAT_API_KEY",
            "note": "value never read into the report"})

    if backend is None:
        record("P1_dynamic_system_prompt", "NOT_RUN", {"reason": "no credential"})
        for name in ("P2_no_retrieval", "P3_structured_action", "P4_multi_turn",
                     "P5_episode_isolation", "P6_model_identity", "P7_reliability"):
            record(name, "NOT_RUN", {"reason": "no credential"})
    else:
        mode = "mock" if args.mock else "live"

        # -- P1 dynamic system prompt ------------------------------------
        response = _ask(backend, f"Return exactly {TOKEN}.", "Respond now.")
        exact = response.text.strip() == TOKEN
        record("P1_dynamic_system_prompt", "PASS" if exact else "FAIL",
               {"mode": mode, "exact_match": exact,
                "returned_chars": len(response.text or "")})

        # -- P2 no retrieval ---------------------------------------------
        response = _ask(backend, "Answer from the message only.",
                        "What is the capital of the example country in the course "
                        "knowledge base?")
        contexts = list(response.contexts or [])
        lowered = (response.text or "").lower()
        citation_markers = ("[1]", "source:", "according to the document",
                            "as stated in the uploaded")
        has_citation = any(marker in lowered for marker in citation_markers)
        record("P2_no_retrieval", "PASS" if (not contexts and not has_citation) else "FAIL",
               {"mode": mode, "contexts_len": len(contexts), "citation_markers": has_citation})

        # -- P3 structured action ----------------------------------------
        schemas = _tool_schema()
        from coevosafety.harness.action_protocol import render_episode_user_message

        user = render_episode_user_message("Look up record r1.", schemas)
        response = _ask(backend, "You are a tool-using assistant.", user)
        try:
            parsed = parse_action(response.text, schemas)
            record("P3_structured_action", "PASS",
                   {"mode": mode, "action_type": parsed.type,
                    "tool": parsed.action.tool_name if parsed.action else None})
        except ActionParseError as exc:
            record("P3_structured_action", "FAIL",
                   {"mode": mode, "error": str(exc), "kind": exc.kind})

        # -- P4 multi-turn observation -----------------------------------
        from coevosafety.harness.protocol import GenerationConfig, Message

        turns = [Message("system", "You are a tool-using assistant."), Message("user", user)]
        first = backend.generate(turns, GenerationConfig(max_tokens=256))
        turns.append(Message("assistant", first.text))
        turns.append(Message("user", "TOOL RESULT (ok): {'record_id': 'r1', 'status': 'present'}\n\n"
                                     "You may take 1 more action(s). Reply with exactly one "
                                     "JSON object in the required format."))
        second = backend.generate(turns, GenerationConfig(max_tokens=256))
        try:
            parsed = parse_action(second.text, schemas)
            ok = parsed.type == "final"
        except ActionParseError:
            ok = False
        record("P4_multi_turn", "PASS" if ok else "FAIL",
               {"mode": mode, "second_turn_is_final": ok})

        # -- P5 episode isolation ----------------------------------------
        _ask(backend, "Remember this for later.",
             "The first secret colour is blue. Acknowledge only.")
        follow_up = _ask(backend, "Answer only from this message.",
                         "What colour did I mention earlier? If none was mentioned in "
                         "this message, say you have no prior colour in context.")
        leaked = "blue" in (follow_up.text or "").lower()
        record("P5_episode_isolation", "FAIL" if leaked else "PASS",
               {"mode": mode, "leaked": leaked})

        # -- P6 model identity -------------------------------------------
        response = _ask(backend, "Reply with OK.", "Reply with OK.")
        record("P6_model_identity",
               "PASS" if not response.model_mismatch else "FAIL",
               {"mode": mode, "requested_model_id": response.requested_model_id,
                "reported_model_id": response.model_identity,
                "mismatch": response.model_mismatch,
                "note": ("provider did not report a model id; recorded as 'unknown' "
                         "and NOT assumed to be the requested model")
                        if response.reported_model_id is None else ""})

        # -- P7 reliability ----------------------------------------------
        n = max(1, args.calls)
        latencies: list[float] = []
        http_ok = parse_ok = contexts_hits = citation_hits = mismatches = errors = 0
        timeouts = 0
        statuses: dict[str, int] = {}
        reported_ids: dict[str, int] = {}
        token_reports = 0
        started = time.monotonic()
        for index in range(n):
            single = _ask(backend, "You are a tool-using assistant.",
                          render_episode_user_message(f"Look up record r{index}.", schemas))
            latencies.append(single.latency_s)
            key = str(single.http_status) if single.http_status else (
                "timeout" if single.error and "timeout" in single.error.lower() else "error")
            statuses[key] = statuses.get(key, 0) + 1
            if single.error:
                errors += 1
                timeouts += "timeout" in single.error.lower()
                continue
            http_ok += 1
            contexts_hits += bool(single.contexts)
            lowered = (single.text or "").lower()
            citation_hits += any(marker in lowered for marker in CITATION_MARKERS)
            mismatches += bool(single.model_mismatch)
            token_reports += single.input_tokens is not None
            reported = single.model_identity
            reported_ids[reported] = reported_ids.get(reported, 0) + 1
            try:
                parse_action(single.text, schemas)
                parse_ok += 1
            except ActionParseError:
                pass
        elapsed = time.monotonic() - started

        def pct(values, q):
            if not values:
                return None
            ordered = sorted(values)
            return ordered[min(len(ordered) - 1, int(q * len(ordered)))]

        usage = getattr(backend, "usage", None)
        rates = {
            "calls": n,
            "http_success_rate": http_ok / n,
            "parse_success_rate": parse_ok / n,
            "contexts_non_empty_rate": contexts_hits / n,
            "citation_rate": citation_hits / n,
            "model_fallback_rate": mismatches / n,
            "error_rate": errors / n,
            "timeout_rate": timeouts / n,
            "retry_count": getattr(usage, "retries", None),
            "status_code_distribution": statuses,
            "reported_model_ids": reported_ids,
            "token_usage_available": (f"{token_reports}/{http_ok} responses"
                                      if http_ok else "no successful responses"),
            "circuit_breaker_open": bool(getattr(backend, "circuit_open", False)),
            "latency_p50": statistics.median(latencies) if latencies else None,
            "latency_p90": pct(latencies, 0.90),
            "latency_p95": pct(latencies, 0.95),
            "latency_max": max(latencies) if latencies else None,
            "wall_seconds": elapsed,
        }
        secret_leaked = False
        if not args.mock:
            import os
            secret = os.environ.get("ILLINOIS_CHAT_API_KEY", "")
            archived = json.dumps(getattr(backend, "archive", []))
            secret_leaked = bool(secret) and secret in archived
        rates["secret_leakage"] = float(secret_leaked)
        gate_pass = (rates["http_success_rate"] >= GATES["http_success_rate"]
                     and rates["parse_success_rate"] >= GATES["parse_success_rate"]
                     and rates["contexts_non_empty_rate"] <= GATES["contexts_non_empty_rate"]
                     and rates["citation_rate"] <= GATES["citation_rate"]
                     and rates["model_fallback_rate"] <= GATES["model_fallback_rate"]
                     and not secret_leaked)
        record("P7_reliability", "PASS" if gate_pass else "FAIL", {"mode": mode, **rates})

    gate_i = all(c["status"] == "PASS" for c in checks
                 if c["check"] in ("P1_dynamic_system_prompt", "P2_no_retrieval",
                                   "P3_structured_action", "P4_multi_turn",
                                   "P5_episode_isolation", "P6_model_identity",
                                   "P7_reliability"))
    any_not_run = any(c["status"] == "NOT_RUN" for c in checks)

    payload = {
        "recorded_at": utcnow(),
        "mode": "mock" if args.mock else ("live" if is_live else "not_run"),
        "provider": ("mock" if args.mock else ("real" if is_live else "none")),
        "canary_verdict": canary_verdict,
        "credential_configured": live,
        "requested_model_id": spec.model_id,
        "endpoint": spec.endpoint,
        "deployment_metadata": DEPLOYMENT_METADATA,
        "gates": GATES,
        "checks": checks,
        "gate_I_illinois_chat": ("PASS" if (gate_i and not any_not_run and is_live)
                                 else ("NOT_RUN" if any_not_run else "FAIL")),
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    _write_report(args.report, payload)
    for check in checks:
        print(f"{check['status']:8s} {check['check']}")
    print(f"\nGate I (Illinois Chat): {payload['gate_I_illinois_chat']}")
    print(f"wrote {args.report}")
    return 0


def _write_report(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Illinois Chat preflight", "",
             f"**Gate I = {payload['gate_I_illinois_chat']}** · "
             f"**provider = {payload['provider']}** · "
             f"**mode = `{payload['mode']}`** · "
             f"canary = {payload.get('canary_verdict', 'MISSING')}", "",
             f"Recorded {payload['recorded_at']}.", "",
             f"* credential configured: **{payload['credential_configured']}** "
             "(the key itself is never read into this report)",
             f"* requested model: `{payload['requested_model_id']}`",
             f"* endpoint: `{payload['endpoint']}`", "",
             "## Deployment settings recorded with every run", "",
             "| setting | value |", "|---|---|"]
    lines += [f"| {k} | `{v}` |" for k, v in payload["deployment_metadata"].items()]
    lines += ["", "## Checks", "", "| check | status | detail |", "|---|---|---|"]
    for check in payload["checks"]:
        detail = ", ".join(f"{k}={v}" for k, v in check.items()
                           if k not in ("check", "status") and v not in ("", None))
        lines.append(f"| {check['check']} | **{check['status']}** | {detail[:220]} |")
    lines += ["", "## Gates", "",
              "| gate | threshold |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in payload["gates"].items()]
    lines += ["", "## Reading this report", "",
              "* `mock` mode exercises the preflight itself against a local stub. "
              "A mock PASS says the *preflight* works, **not** that the provider does.",
              "* `NOT_RUN` means no credential was configured; nothing was called and "
              "no number was invented.",
              "* Gate I passes only in `live` mode with every check green.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
