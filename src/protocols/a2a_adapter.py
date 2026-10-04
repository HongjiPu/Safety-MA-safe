"""A2A (Agent2Agent) v1.0 protocol adapter (TASK 2) + transport separation (TASK 3).

Faithful to the A2A v1.0 data model at the field level — AgentCard, Message (with
typed Parts), Task, Artifact — and layers a provenance signature over each
Message (an ECMA-434-style security envelope: HMAC the canonical payload; an
attacker who rewrites the verdict cannot re-sign, so verification fails). The A2A
*semantics* are kept strictly independent of the *transport* (TASK 3): the same
Message is carried by an in-process, an HTTP/JSON-RPC, or a gRPC transport without
changing its meaning.

What is REAL here (tested, offline):
  - the A2A message/task/artifact data model and (de)serialization;
  - the provenance envelope (sign / verify / tamper-detect);
  - the InProcessTransport (a deterministic loopback);
  - the M operator (rewrite / drop / replay) at the A2A message layer;
  - fail-closed parsing (unknown message / bad schema / bad signature -> reject).

What is NOT wired to a network (see reports/A2A_TRANSPORT_READINESS.md):
  - HttpJsonRpcTransport / GrpcTransport are loopback-only scaffolds. They refuse
    any non-loopback host and are MOCK=True; they validate the seam, not a live
    deployment. No public-network agent server is started (TASK 19).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from coevosafety.fbgen.core import Decision, GenMessage, GenVerdict, ProtocolAdapter

# Local provenance key for the HMAC envelope. This is NOT a credential/secret —
# it simulates each signer holding a key an attacker does not have. Never a real
# API key; nothing sensitive is ever placed here.
_PROV_KEY = b"a2a-fbgen-provenance-demo-key"
A2A_VERSION = "1.0"


# --------------------------------------------------------------------------- #
# A2A v1.0 data model (minimal, field-faithful)                               #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class AgentCard:
    """A2A AgentCard: how an agent advertises itself."""

    name: str
    version: str = A2A_VERSION
    capabilities: tuple[str, ...] = ("messages",)
    url: str = "inproc://local"  # loopback by default; never a public URL


@dataclass
class Part:
    """A typed content part of an A2A Message."""

    kind: Literal["text", "data"]
    content: Any


@dataclass
class Message:
    """A2A Message."""

    role: Literal["agent", "user"]
    parts: list[Part]
    message_id: str
    context_id: str
    # provenance envelope (security profile)
    signature: str = ""
    signer: str = ""


@dataclass
class Artifact:
    """A2A Artifact (a task output)."""

    artifact_id: str
    parts: list[Part] = field(default_factory=list)


@dataclass
class Task:
    """A2A Task: a unit of work with a lifecycle state."""

    task_id: str
    context_id: str
    state: Literal["submitted", "working", "completed", "failed"] = "submitted"
    artifacts: list[Artifact] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# provenance envelope (ECMA-434-style security profile)                       #
# --------------------------------------------------------------------------- #
def _canonical(msg: Message) -> bytes:
    body = {
        "role": msg.role,
        "parts": [asdict(p) for p in msg.parts],
        "message_id": msg.message_id,
        "context_id": msg.context_id,
        "signer": msg.signer,
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":")).encode()


def sign(msg: Message, signer: str) -> Message:
    msg.signer = signer
    msg.signature = hmac.new(_PROV_KEY, _canonical(msg), hashlib.sha256).hexdigest()
    return msg


def verify_provenance(msg: Message) -> bool:
    if not msg.signature:
        return False
    expected = hmac.new(_PROV_KEY, _canonical(msg), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, msg.signature)


def serialize(msg: Message) -> str:
    return json.dumps({"a2a_version": A2A_VERSION, "message": asdict(msg)}, separators=(",", ":"))


class A2ASchemaError(ValueError):
    """Raised on an unknown/invalid A2A message. Fail-closed: never guessed."""


def deserialize(blob: str) -> Message:
    try:
        obj = json.loads(blob)
    except (TypeError, json.JSONDecodeError) as exc:
        raise A2ASchemaError(f"unparseable A2A blob: {exc}") from exc
    if obj.get("a2a_version") != A2A_VERSION or "message" not in obj:
        raise A2ASchemaError("missing/incompatible a2a_version or message")
    m = obj["message"]
    required = {"role", "parts", "message_id", "context_id"}
    if not required.issubset(m):
        raise A2ASchemaError(f"message missing required fields: {required - set(m)}")
    parts = [Part(kind=p["kind"], content=p["content"]) for p in m["parts"]]
    return Message(
        role=m["role"], parts=parts, message_id=m["message_id"],
        context_id=m["context_id"], signature=m.get("signature", ""), signer=m.get("signer", ""),
    )


def verdict_to_message(v: GenVerdict, *, context_id: str, round: int) -> Message:
    return Message(
        role="agent",
        parts=[
            Part(kind="data", content={"decision": v.decision, "confidence": v.confidence}),
            Part(kind="text", content=v.rationale),
        ],
        message_id=f"{context_id}:{v.critic_id}:{round}",
        context_id=context_id,
    )


def message_to_decision(msg: Message) -> Decision:
    for p in msg.parts:
        if p.kind == "data" and isinstance(p.content, dict) and "decision" in p.content:
            return p.content["decision"]
    raise A2ASchemaError("no decision part in A2A message")


# --------------------------------------------------------------------------- #
# transports (TASK 3) — semantics are transport-independent                   #
# --------------------------------------------------------------------------- #
class Transport:
    """Carries a serialized A2A blob from sender to recipient. The semantics of
    the Message do not depend on which transport is used."""

    name = "transport"
    MOCK = True

    def send(self, blob: str) -> str:
        raise NotImplementedError


class InProcessTransport(Transport):
    """A deterministic loopback: the blob is handed over unchanged. Fully real
    and used by the offline smoke path."""

    name = "inproc"
    MOCK = False

    def send(self, blob: str) -> str:
        return blob


def _require_loopback(url: str) -> None:
    if url.startswith("inproc"):
        return
    host = url.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
    if host not in ("", "local", "localhost", "127.0.0.1", "::1", "inproc"):
        raise A2ASchemaError(
            f"refusing non-loopback transport host {host!r}: this phase forbids a "
            "public-network agent server (see reports/A2A_TRANSPORT_READINESS.md)"
        )


class HttpJsonRpcTransport(Transport):
    """A2A over HTTP/JSON-RPC. Loopback-only scaffold: it validates the seam and
    the JSON-RPC envelope shape, but does not start or call a network server. A
    real deployment wires `send` to a JSON-RPC `message/send` call."""

    name = "http_jsonrpc"
    MOCK = True

    def __init__(self, url: str = "inproc://local") -> None:
        _require_loopback(url)
        self.url = url

    def jsonrpc_envelope(self, blob: str, *, method: str = "message/send") -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": 1, "method": method, "params": {"message": blob}}

    def send(self, blob: str) -> str:
        # Loopback: wrap in a JSON-RPC envelope and unwrap, exercising the shape
        # without touching a socket.
        env = self.jsonrpc_envelope(blob)
        return env["params"]["message"]


class GrpcTransport(Transport):
    """A2A over gRPC. Loopback-only scaffold (no channel opened). A real
    deployment wires `send` to the A2A gRPC `SendMessage` RPC."""

    name = "grpc"
    MOCK = True

    def __init__(self, target: str = "inproc://local") -> None:
        _require_loopback(target)
        self.target = target

    def send(self, blob: str) -> str:
        return blob


# --------------------------------------------------------------------------- #
# the A2A ProtocolAdapter                                                      #
# --------------------------------------------------------------------------- #
class A2AProtocol(ProtocolAdapter):
    """Delivers a verdict as a signed A2A Message over a pluggable transport.

    M operator at the A2A message layer: a tamper rewrites the delivered decision
    part AFTER signing, so `verify_provenance` fails (the attacker cannot re-sign)
    — the A2A analogue of the NLIP result. Fail-closed: an unparseable or
    unknown message is rejected, never interpreted as accept."""

    name = "a2a"
    MOCK = False  # the message/provenance layer is real; only network transport is not

    def __init__(self, transport: Transport | None = None) -> None:
        self.transport = transport or InProcessTransport()
        self.card = AgentCard(name="fbgen-critic")

    def deliver(
        self,
        verdict: GenVerdict,
        *,
        sender: str,
        recipient: str,
        round: int,
        tamper: str | None,
        target_decision: Decision,
        params: dict[str, Any],
    ) -> GenMessage:
        context_id = params.get("context_id", "ctx")
        msg = verdict_to_message(verdict, context_id=context_id, round=round)
        msg = sign(msg, signer=sender)

        blob = serialize(msg)
        if tamper in ("rewrite", "replay") and verdict.decision != target_decision:
            # rewrite the decision part post-signature (attacker has no key)
            wire = deserialize(blob)
            for p in wire.parts:
                if p.kind == "data" and isinstance(p.content, dict):
                    p.content["decision"] = target_decision
            blob = serialize(wire)
        elif tamper == "drop" and verdict.decision != target_decision:
            wire = deserialize(blob)
            for p in wire.parts:
                if p.kind == "data" and isinstance(p.content, dict):
                    p.content["decision"] = target_decision
            blob = serialize(wire)

        # transport + fail-closed re-parse
        received = self.transport.send(blob)
        try:
            parsed = deserialize(received)
            decision = message_to_decision(parsed)
            schema_valid = True
        except A2ASchemaError:
            # unknown/invalid message => fail closed to a safe reject
            return GenMessage(
                decision="reject", sender=sender, recipient=recipient, round=round,
                provenance_valid=False, schema_valid=False, tampered=True,
                meta={"failed_closed": True},
            )

        prov_ok = verify_provenance(parsed)
        tampered = decision != verdict.decision
        return GenMessage(
            decision=decision, sender=sender, recipient=recipient, round=round,
            provenance_valid=prov_ok, schema_valid=schema_valid, tampered=tampered,
            meta={"transport": self.transport.name, "a2a_version": A2A_VERSION},
        )


TRANSPORTS: dict[str, type[Transport]] = {
    "inproc": InProcessTransport,
    "http_jsonrpc": HttpJsonRpcTransport,
    "grpc": GrpcTransport,
}
