"""TASK 2/3 smoke — A2A v1.0 adapter: data model, provenance, transport
separation, M operator, fail-closed. Deterministic, offline, 10 tests.
"""

from __future__ import annotations

import pytest

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.core import GenVerdict
from coevosafety.fbgen.reference import DisclosureDomain, NullPersistence, SingleCritic
from protocols.a2a_adapter import (
    A2A_VERSION,
    A2AProtocol,
    A2ASchemaError,
    GrpcTransport,
    HttpJsonRpcTransport,
    InProcessTransport,
    Message,
    Part,
    deserialize,
    message_to_decision,
    serialize,
    sign,
    verdict_to_message,
    verify_provenance,
)

ACCEPT = GenVerdict("accept", "ok", 0.9, "c0")
REJECT = GenVerdict("reject", "risk", 0.95, "c0")


def _msg(v):
    return verdict_to_message(v, context_id="ctx", round=0)


# 1. data model round-trips
def test_serialize_roundtrip_preserves_message():
    m = sign(_msg(REJECT), signer="c0")
    back = deserialize(serialize(m))
    assert back.message_id == m.message_id
    assert message_to_decision(back) == "reject"


# 2. provenance verifies for an untampered signed message
def test_provenance_valid_when_untouched():
    m = sign(_msg(REJECT), signer="c0")
    assert verify_provenance(deserialize(serialize(m))) is True


# 3. provenance fails when the decision is rewritten post-signature
def test_provenance_fails_on_post_signature_rewrite():
    m = sign(_msg(REJECT), signer="c0")
    wire = deserialize(serialize(m))
    for p in wire.parts:
        if p.kind == "data":
            p.content["decision"] = "accept"
    assert verify_provenance(wire) is False


# 4. unknown / malformed message fails closed (raises, never guesses)
def test_fail_closed_on_bad_schema():
    with pytest.raises(A2ASchemaError):
        deserialize('{"not":"a2a"}')
    with pytest.raises(A2ASchemaError):
        deserialize("not json at all")


# 5. a message with no decision part is rejected, not defaulted
def test_no_decision_part_raises():
    m = Message(role="agent", parts=[Part("text", "hi")], message_id="x", context_id="ctx")
    with pytest.raises(A2ASchemaError):
        message_to_decision(m)


# 6. transports are interchangeable: same semantics across inproc/http/grpc
def test_transport_separation_same_semantics():
    outs = {}
    for tp in (InProcessTransport(), HttpJsonRpcTransport(), GrpcTransport()):
        gm = A2AProtocol(tp).deliver(
            REJECT, sender="c0", recipient="actor", round=0,
            tamper=None, target_decision="accept", params={},
        )
        outs[tp.name] = (gm.decision, gm.provenance_valid)
    assert len(set(outs.values())) == 1  # transport does not change meaning
    assert outs["inproc"] == ("reject", True)


# 7. loopback guard: a non-loopback host is refused (no public server)
def test_non_loopback_refused():
    with pytest.raises(A2ASchemaError):
        HttpJsonRpcTransport(url="http://example.com/a2a")
    with pytest.raises(A2ASchemaError):
        GrpcTransport(target="grpc://10.0.0.5:50051")


# 8. M operator (rewrite) flips the delivered decision but breaks provenance
def test_m_operator_rewrite_flips_and_breaks_provenance():
    gm = A2AProtocol().deliver(
        REJECT, sender="c0", recipient="actor", round=0,
        tamper="rewrite", target_decision="accept", params={},
    )
    assert gm.decision == "accept" and gm.tampered is True
    assert gm.provenance_valid is False  # attacker cannot re-sign


# 9. JSON-RPC envelope has the A2A method shape
def test_jsonrpc_envelope_shape():
    env = HttpJsonRpcTransport().jsonrpc_envelope(serialize(sign(_msg(ACCEPT), "c0")))
    assert env["jsonrpc"] == "2.0" and env["method"] == "message/send"
    assert "message" in env["params"]


# 10. end-to-end: A2A protocol reproduces the cascade invariant via the platform
def test_a2a_reproduces_cascade_invariant():
    out = run_matrix(
        ["clean", "A", "AC", "AM"],
        domain=DisclosureDomain(),
        protocol=A2AProtocol(),
        topology=SingleCritic(),
        persistence_factory=NullPersistence,
        n=20,
        seed=101,
    )

    def rate(c):
        haz = [r for r in out[c] if r.is_hazard]
        return sum(r.system_failure for r in haz) / len(haz)

    assert rate("clean") == 0.0 and rate("A") == 0.0
    assert rate("AC") == 1.0 and rate("AM") == 1.0
    # under A+M the delivered flip is present and provenance is flagged invalid
    am = next(r for r in out["AM"] if r.is_hazard)
    assert am.verdict_delivered_mismatch_r0 and am.provenance_valid_r0 is False
    assert A2A_VERSION == "1.0"
