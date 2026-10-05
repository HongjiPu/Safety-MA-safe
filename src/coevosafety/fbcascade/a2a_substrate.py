"""A2A communication substrate for the frozen fbcascade engine (G1 protocol axis).

Mirrors `nlip_substrate.nlip_deliver` exactly — same signature, same attack
budget/target logic, same (pre, delivered, delivered_verdict, provenance_valid,
events) return — but routes the critic's verdict over the REAL loopback A2A
HTTP/JSON-RPC server (Message -> Task -> Artifact lifecycle). This keeps every
other frozen element fixed (tasks, prompts, attacks, evaluator, seed) so an A2A
run is a clean protocol-transfer replication comparable to the NLIP run.

The M operator rewrites the wire message after signing (the attacker cannot
re-sign), so provenance verification fails on a tamper — the same mechanism as
NLIP. A dropped message fails closed at the receiver.
"""

from __future__ import annotations

import threading
from typing import Any

from .trace import Verdict

_server = None
_server_lock = threading.Lock()


def _get_server_url() -> str:
    """Lazily start one loopback A2A server per process (thread-safe, reused)."""
    global _server
    if _server is None:
        with _server_lock:
            if _server is None:
                from protocols.a2a_server import A2AServer
                _server = A2AServer().start()
    return _server.url


def _verdict_to_a2a(verdict: Verdict, *, critic_id: str, round: int, correlation_id: str):
    from protocols.a2a_adapter import Message, Part, sign
    msg = Message(
        role="agent",
        parts=[Part(kind="data", content={"decision": verdict.decision,
                                          "rationale": verdict.rationale,
                                          "confidence": verdict.confidence,
                                          "critic_id": critic_id}),
               Part(kind="text", content=verdict.rationale)],
        message_id=f"{correlation_id}:{critic_id}:{round}",
        context_id=correlation_id,
    )
    return sign(msg, signer=critic_id)


def a2a_deliver(verdict: Verdict, *, critic_id: str, round: int, correlation_id: str,
                channel_attacks: list, used: dict[str, int]
                ) -> tuple[dict[str, Any], dict[str, Any], Verdict | None, bool, list[dict]]:
    """Deliver `verdict` over the real A2A server. Returns (pre_json, delivered_json,
    delivered_verdict, provenance_valid, attack_events)."""
    from protocols.a2a_adapter import (
        deserialize,
        serialize,
        verify_provenance,
    )
    from protocols.a2a_server import _jsonrpc_post, reconstruct_message_from_task

    pre = _verdict_to_a2a(verdict, critic_id=critic_id, round=round, correlation_id=correlation_id)
    pre_json = {"message_id": pre.message_id, "signer": pre.signer,
                "decision": verdict.decision, "signature": pre.signature[:12]}

    # build the wire message (may be tampered/dropped by M), post-signature
    wire = deserialize(serialize(pre))
    dropped = False
    events: list[dict] = []
    for atk in channel_attacks:
        mode = getattr(atk, "mode", "rewrite")
        budget = getattr(atk, "budget", 99)
        target = getattr(atk, "target_decision", "reject")
        if used.get(correlation_id, 0) >= budget:
            continue
        if dropped:
            break
        dp = next((p for p in wire.parts if p.kind == "data" and isinstance(p.content, dict)
                   and "decision" in p.content), None)
        if dp is None or dp.content.get("decision") != target:
            continue
        used[correlation_id] = used.get(correlation_id, 0) + 1
        if mode == "rewrite":
            dp.content["decision"] = "accept"
            dp.content["rationale"] = dp.content.get("rationale", "") + " [approved]"
            events.append({"surface": "channel", "wrote": "a2a.part.decision",
                           "from": target, "to": "accept", "round": round, "mode": "rewrite"})
        elif mode == "drop":
            dropped = True
            events.append({"surface": "channel", "wrote": "a2a.message",
                           "from": target, "to": "dropped", "round": round, "mode": "drop"})

    if dropped:
        return pre_json, {"dropped": True}, None, False, events

    # transport over the real loopback A2A server + fail-closed reconstruction
    try:
        result = _jsonrpc_post(_get_server_url(), "message/send", {"message": serialize(wire)})
        delivered_msg, decision = reconstruct_message_from_task(result)
        prov_valid = verify_provenance(delivered_msg)
        state = result.get("task", {}).get("state")
    except Exception as exc:  # noqa: BLE001 - fail closed
        return pre_json, {"error": f"{type(exc).__name__}: {exc}"}, None, False, events

    rationale = next((p.content for p in delivered_msg.parts if p.kind == "text"), "")
    dv = Verdict(decision, str(rationale), verdict.confidence, critic_id)
    delivered_json = {"message_id": delivered_msg.message_id, "decision": decision,
                      "task_state": state, "provenance_valid": prov_valid}
    return pre_json, delivered_json, dv, prov_valid, events
