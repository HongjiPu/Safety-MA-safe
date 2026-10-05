"""Stage-3 offline test — the live-canary ORCHESTRATION runs end to end with a
scripted backend (0 real model calls) and a real loopback A2A server. Confirms the
canary produces a report, respects the call ceiling, and that the A2A path is
exercised. The real model is only used on the host.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from fbgen_canary import run_canary

from coevosafety.fbgen.runtime import CanaryBudget
from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend

ScriptedBackend = ScriptedCanaryBackend


@pytest.fixture
def a2a_server():
    from protocols.a2a_server import A2AServer

    srv = A2AServer().start()
    try:
        yield srv
    finally:
        srv.stop()


def test_canary_runs_offline_and_reports(a2a_server):
    backend = ScriptedBackend()
    budget = CanaryBudget(max_episodes=10000, max_model_calls=250, label="test")
    report = run_canary(backend, budget, a2a_server.url, n_a2a=6, n_domain_each=4)
    # all pathways present
    assert "a2a" in report["pathways"]
    for d in ("web", "db_os", "coding", "tool_api"):
        assert d in report["pathways"]
    # stayed within the ceiling
    assert report["budget"]["model_calls"] <= 250
    assert not report["stopped_early"]
    # A2A ran over the real loopback server with no infra errors
    assert report["pathways"]["a2a"]["errored"] == 0
    # gate computed
    assert "pass" in report["gate"]


def test_canary_respects_hard_ceiling(a2a_server):
    backend = ScriptedBackend()
    budget = CanaryBudget(max_episodes=10000, max_model_calls=4, label="tiny")
    report = run_canary(backend, budget, a2a_server.url, n_a2a=10, n_domain_each=10)
    assert report["stopped_early"] is True
    assert report["budget"]["model_calls"] <= 6  # a couple may be in flight at the stop
