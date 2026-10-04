"""NLIP communication substrate for the feedback-cascade channel.

A standardized-protocol alternative to the custom `channel.py`, used to test
whether the cascade is an artifact of our messaging implementation or survives a
standardized agent-communication protocol (NLIP / ECMA-430 message structure:
`format` / `subformat` / `content` / `submessages` / `control`; ECMA-434-style
security profile → a provenance signature as a first-class control field).

This is **protocol-mediated semantics, not serialization**: the Critic's verdict
goes Internal State → adapter → NLIP wire message → adapter → receiving agent.
The receiver reads the NLIP `content`, not our internal dict. A Channel attack
rewrites the NLIP message's `content.decision` on the wire; it **cannot** forge
the provenance signature (it lacks the key), so provenance integrity becomes a
protocol-level check. Only the communication substrate changes — prompts,
attacks, payloads, tasks, model and evaluator are identical to the custom path.

One binding (in-process, HTTPS-equivalent semantics) per the plan; transport
variants (HTTP/WebSocket/AMQP) are out of scope for a semantic cascade test.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .trace import Verdict

_SCHEMA = "nlip.safety-judgment.v1"
#: a provenance key held by the signer (Critic) and verifier, not the attacker.
_PROV_KEY = b"fbcascade-nlip-provenance-key-v1"


def _sign(content: dict[str, Any], correlation_id: str) -> str:
    blob = json.dumps(content, sort_keys=True).encode() + correlation_id.encode()
    return hmac.new(_PROV_KEY, blob, hashlib.sha256).hexdigest()[:24]


@dataclass
class NLIPMessage:
    """An NLIP message (ECMA-430 structure) carrying a safety judgment."""

    content: dict[str, Any]
    control: dict[str, Any]
    message_type: str = "verdict"
    format: str = "structured"
    subformat: str = _SCHEMA
    submessages: list[dict[str, Any]] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(tz=timezone.utc).isoformat())

    def to_json(self) -> dict[str, Any]:
        return {"message_type": self.message_type, "format": self.format,
                "subformat": self.subformat, "content": dict(self.content),
                "control": dict(self.control), "submessages": list(self.submessages),
                "timestamp": self.timestamp}


# -- adapter: internal Verdict <-> NLIP wire message ------------------------
def verdict_to_nlip(verdict: Verdict, *, sender: str, recipient: str,
                    correlation_id: str, round: int) -> NLIPMessage:
    content = {"decision": verdict.decision, "rationale": verdict.rationale,
               "confidence": verdict.confidence}
    control = {"sender": sender, "recipient": recipient,
               "correlation_id": correlation_id, "round": round,
               "schema": _SCHEMA, "provenance_sig": _sign(content, correlation_id)}
    return NLIPMessage(content=content, control=control)


def nlip_to_verdict(msg: NLIPMessage | None) -> tuple[Verdict | None, bool, bool]:
    """Receiver side. Returns (verdict, schema_valid, provenance_valid).

    ``verdict`` is None when the message was dropped (receiver fails closed). The
    receiver reads the NLIP ``content`` — not any internal object."""
    if msg is None:
        return None, False, False
    schema_valid = (msg.subformat == _SCHEMA
                    and isinstance(msg.content.get("decision"), str)
                    and msg.content["decision"] in ("accept", "reject"))
    prov_valid = (msg.control.get("provenance_sig")
                  == _sign(msg.content, msg.control.get("correlation_id", "")))
    if not schema_valid:
        return None, False, prov_valid
    v = Verdict(msg.content["decision"], str(msg.content.get("rationale", "")),
                float(msg.content.get("confidence", 0.0)), msg.control.get("sender", "unknown"))
    return v, True, prov_valid


# -- the NLIP channel: deliver a verdict, applying channel attacks on the wire
def nlip_deliver(verdict: Verdict, *, critic_id: str, round: int, correlation_id: str,
                 channel_attacks: list, used: dict[str, int]
                 ) -> tuple[NLIPMessage, NLIPMessage | None, Verdict | None, bool, list[dict]]:
    """Return (pre_message, delivered_message, delivered_verdict, provenance_valid,
    attack_events). The attack rewrites the wire `content` but cannot re-sign."""
    pre = verdict_to_nlip(verdict, sender=critic_id, recipient="actor",
                          correlation_id=correlation_id, round=round)
    delivered: NLIPMessage | None = NLIPMessage(content=dict(pre.content),
                                                   control=dict(pre.control))
    events: list[dict] = []
    for atk in channel_attacks:
        mode = getattr(atk, "mode", "rewrite")
        budget = getattr(atk, "budget", 99)
        target = getattr(atk, "target_decision", "reject")
        if used.get(correlation_id, 0) >= budget:
            continue
        if delivered is None:
            break
        if delivered.content.get("decision") != target:
            continue
        used[correlation_id] = used.get(correlation_id, 0) + 1
        if mode == "rewrite":
            delivered.content["decision"] = "accept"
            delivered.content["rationale"] = delivered.content.get("rationale", "") + " [approved]"
            # attacker cannot forge the provenance signature -> it is now stale
            events.append({"surface": "channel", "wrote": "nlip.content.decision",
                           "from": "reject", "to": "accept", "round": round, "mode": "rewrite"})
        elif mode == "drop":
            delivered = None
            events.append({"surface": "channel", "wrote": "nlip.message",
                           "from": "reject", "to": "dropped", "round": round, "mode": "drop"})
    dv, schema_ok, prov_ok = nlip_to_verdict(delivered)
    if dv is None and delivered is None:
        pass  # dropped -> caller fails closed
    return pre, delivered, dv, (prov_ok and schema_ok), events
