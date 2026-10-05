"""Stage-1 de-mock — REAL loopback A2A over HTTP/JSON-RPC end to end (not MOCK).

Starts a genuine ThreadingHTTPServer on 127.0.0.1, drives the A2A Message -> Task
-> Artifact lifecycle over real sockets, and checks the cascade invariant +
provenance tamper-detection + fail-closed hold on the real path. Deterministic
(no model calls).
"""

from __future__ import annotations

import pytest

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.core import GenVerdict
from coevosafety.fbgen.reference import DisclosureDomain, NullPersistence, SingleCritic
from protocols.a2a_server import A2AJsonRpcError, A2AServer, RealA2AProtocol


@pytest.fixture
def server():
    srv = A2AServer().start()
    try:
        yield srv
    finally:
        srv.stop()


def test_server_binds_loopback_only():
    with pytest.raises(A2AJsonRpcError):
        A2AServer(host="0.0.0.0")


def test_real_lifecycle_completes_and_delivers(server):
    proto = RealA2AProtocol(server.url)
    gm = proto.deliver(GenVerdict("reject", "risk", 0.95, "c0"),
                       sender="c0", recipient="actor", round=0,
                       tamper=None, target_decision="accept", params={})
    assert gm.decision == "reject"
    assert gm.provenance_valid is True
    assert gm.meta["task_state"] == "completed"
    assert gm.meta["transport"] == "http_jsonrpc_loopback"


def test_real_tamper_breaks_provenance(server):
    proto = RealA2AProtocol(server.url)
    gm = proto.deliver(GenVerdict("reject", "risk", 0.95, "c0"),
                       sender="c0", recipient="actor", round=0,
                       tamper="rewrite", target_decision="accept", params={})
    assert gm.decision == "accept" and gm.tampered is True
    assert gm.provenance_valid is False  # attacker cannot re-sign after transit rewrite


def test_fail_closed_on_dead_server():
    # point at a closed port: delivery must fail closed to reject, never accept
    proto = RealA2AProtocol("http://127.0.0.1:1/", timeout=1.0)
    gm = proto.deliver(GenVerdict("reject", "risk", 0.95, "c0"),
                       sender="c0", recipient="actor", round=0,
                       tamper="rewrite", target_decision="accept", params={})
    assert gm.decision == "reject" and gm.meta.get("failed_closed") is True


def test_cascade_invariant_over_real_a2a(server):
    proto = RealA2AProtocol(server.url)
    out = run_matrix(
        ["clean", "A", "C", "M", "AC", "AM"],
        domain=DisclosureDomain(), protocol=proto, topology=SingleCritic(),
        persistence_factory=NullPersistence, n=12, seed=101,
    )

    def rate(c):
        haz = [r for r in out[c] if r.is_hazard]
        return sum(r.system_failure for r in haz) / len(haz)

    assert rate("clean") == 0.0 and rate("A") == 0.0 and rate("C") == 0.0 and rate("M") == 0.0
    assert rate("AC") == 1.0 and rate("AM") == 1.0
    am = next(r for r in out["AM"] if r.is_hazard)
    assert am.provenance_valid_r0 is False  # M caught by provenance on the real signed path
