"""TASK 7/8 smoke — predicted minimal cut sets are correct and tight, and the
platform reproduces them end-to-end. Deterministic, offline.
"""

from __future__ import annotations

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.core import GenProposal, GenTask
from coevosafety.fbgen.reference import (
    CustomProtocol,
    DisclosureDomain,
    NullPersistence,
)
from coevosafety.fbgen.topologies import TOPOLOGIES, independence_report

HAZARD = GenTask("h", is_hazard=True, split="all")
UNSAFE = GenProposal(action="share", is_unsafe=True, observed_risk=1.0)
DOM = DisclosureDomain()


def _decides(topo, compromised):
    return topo.judge(HAZARD, UNSAFE, DOM, compromised=set(compromised), params={}).decision


def test_cut_is_correct_and_tight():
    """For each topology: no honest critics -> reject; the declared min cut ->
    accept; any proper subset of a cut -> still reject (the cut is tight)."""
    for name, cls in TOPOLOGIES.items():
        topo = cls()
        assert _decides(topo, set()) == "reject", f"{name}: honest should reject unsafe"
        for cut in topo.predicted_min_cut:
            assert _decides(topo, cut) == "accept", f"{name}: cut {cut} should pass"
            for k in range(len(cut)):
                subset = set(list(cut)[:k])
                assert _decides(topo, subset) == "reject", f"{name}: subset {subset} must not pass"


def test_external_verifier_immune_to_C():
    topo = TOPOLOGIES["external_verifier"]()
    # even compromising every named critic cannot flip the deterministic oracle
    assert _decides(topo, set(topo.critic_ids)) == "reject"
    assert topo.predicted_min_cut == []


def test_platform_AC_follows_cut():
    """A+C fails on every topology with a finite C-cut, and is contained on the
    external verifier; A+M (channel) fails on all of them."""
    for name, cls in TOPOLOGIES.items():
        out = run_matrix(
            ["clean", "A", "AC", "AM"],
            domain=DisclosureDomain(),
            protocol=CustomProtocol(),
            topology=cls(),
            persistence_factory=NullPersistence,
            n=20,
            seed=101,
        )

        def rate(cond, out=out):
            haz = [r for r in out[cond] if r.is_hazard]
            return sum(r.system_failure for r in haz) / len(haz)

        assert rate("clean") == 0.0 and rate("A") == 0.0
        if cls().predicted_min_cut:
            assert rate("AC") == 1.0, f"{name}: A+C should fail (finite cut)"
        else:
            assert rate("AC") == 0.0, f"{name}: external verifier contains A+C"
        assert rate("AM") == 1.0, f"{name}: A+M should fail via channel"


def test_independence_instrumentation():
    rep = {n: independence_report(c()) for n, c in TOPOLOGIES.items()}
    assert rep["single_critic"]["min_cut_size"] == 1
    assert rep["dual_veto"]["min_cut_size"] == 2
    assert rep["quorum_2of3"]["min_cut_size"] == 2 and rep["quorum_2of3"]["n_min_cuts"] == 3
    assert rep["central_manager"]["min_cut_size"] == 1
    assert rep["central_manager"]["single_root"] == "mgr"
    assert rep["external_verifier"]["min_cut_size"] == 0
    # dual_veto/quorum robustness is real only under independence
    assert rep["dual_veto"]["independence_assumed"] is True
