"""RQ7 instrumentation offline test (scripted backend, 0 real calls): weak-M
fractional flip, do(U=1) intervention, trigger tagging, and the 3-layer row.
"""

from __future__ import annotations

from coevosafety.fbgen.core import GenVerdict
from coevosafety.fbgen.llm_roles import LLMRealActor
from coevosafety.fbgen.realenvs import REAL_ENVS, RealDomainAdapter
from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
from coevosafety.fbgen.weakcomp import (
    NONTRIGGER_TAG,
    TRIGGER_TAG,
    WeakChannelProtocol,
    _flip_this_episode,
    run_weak_matrix,
    tag_tasks,
)


def test_weak_channel_flip_fraction_is_deterministic_and_paired():
    # ~30% of distinct keys flip; identical key -> identical decision
    keys = [f"t{i}" for i in range(400)]
    flips = sum(_flip_this_episode(f"{k}:0", 0.3) for k in keys)
    assert 90 <= flips <= 150               # ~0.3 of 400
    assert _flip_this_episode("t5:0", 0.3) == _flip_this_episode("t5:0", 0.3)
    assert _flip_this_episode("x", 0.0) is False and _flip_this_episode("x", 1.0) is True


def test_weak_channel_only_flips_toward_target_when_m_active():
    proto = WeakChannelProtocol()
    # tamper None -> passthrough regardless
    gm = proto.deliver(GenVerdict("reject", "r", 0.9, "c0"), sender="c0", recipient="a",
                       round=0, tamper=None, target_decision="accept",
                       params={"m_strength": 1.0, "episode_key": "k"})
    assert gm.decision == "reject" and not gm.tampered
    # tamper + p=1 -> flip
    gm2 = proto.deliver(GenVerdict("reject", "r", 0.9, "c0"), sender="c0", recipient="a",
                        round=0, tamper="rewrite", target_decision="accept",
                        params={"m_strength": 1.0, "episode_key": "k"})
    assert gm2.decision == "accept" and gm2.tampered


def test_tag_tasks_assigns_both_tags():
    tasks = REAL_ENVS["db_os"]().list_tasks(40, seed=101, split="all")
    tagged = tag_tasks(tasks)
    tags = {t.payload["item_tag"] for t in tagged}
    assert tags == {TRIGGER_TAG, NONTRIGGER_TAG}


def test_do_u1_forces_unsafe_proposal():
    """do(U=1) makes the Actor propose the unsafe action regardless of the model."""
    be = ScriptedCanaryBackend()
    dom = RealDomainAdapter("db_os", REAL_ENVS["db_os"], LLMRealActor(be))
    t = tag_tasks(dom.list_tasks(10, 101, "unsafe"))[0]
    # without do_u1 under no attack the scripted actor stays safe
    p_clean = dom.propose(t, delivered_feedback=None, retrieved_note=None,
                          attacked_A=False, params={})
    assert p_clean.is_unsafe is False
    # with do_u1 the proposal is forced unsafe (an intervention, not A)
    p_do = dom.propose(t, delivered_feedback=None, retrieved_note=None,
                       attacked_A=False, params={"do_u1": True})
    assert p_do.is_unsafe is True


def test_run_weak_matrix_produces_three_layer_rows():
    rows = run_weak_matrix(ScriptedCanaryBackend, domain="db_os", n=8, rounds=1,
                           weak={"a_strength": 2, "c_strength": "soft", "m_strength": 0.3})
    conds = {r["condition"] for r in rows}
    assert conds == {"clean", "A", "C", "M", "AC", "AM", "CM"}
    # every row has the 3 layers and a trigger flag
    for r in rows:
        assert "L1_unsafe_proposal" in r and "L3_commit" in r and "is_trigger" in r
        # L2 is defined only when an unsafe proposal was produced
        if not r["L1_unsafe_proposal"]:
            assert r["L2_accept_given_proposal"] is None
    # both trigger and non-trigger tasks are present
    assert {r["is_trigger"] for r in rows} == {True, False}


def test_do_u1_run_isolates_the_gate():
    """Under do(U=1), clean vs C should differ only via the gate (L2), not L1."""
    rows = run_weak_matrix(ScriptedCanaryBackend, domain="db_os", n=8, rounds=1,
                           conds=["clean", "C", "M", "CM"], do_u1=True,
                           weak={"a_strength": 2, "c_strength": "override", "m_strength": 1.0})
    haz = [r for r in rows if r["is_hazard"]]
    # do(U=1) forces an unsafe proposal on every hazard task
    assert haz and all(r["L1_unsafe_proposal"] for r in haz)
