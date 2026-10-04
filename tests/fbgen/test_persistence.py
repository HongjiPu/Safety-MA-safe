"""TASK 9/10 smoke — persistence backends P1-P5 and the causal arms. The RQ5
retrieval-necessity result generalizes to every backend: 'full' persists,
'write_only'/'null' do not. Deterministic, offline.
"""

from __future__ import annotations

from coevosafety.fbgen.domains import WebDomain
from coevosafety.fbgen.persistence import PERSISTENCE, probe_backend
from coevosafety.fbgen.reference import (
    CustomProtocol,
    DisclosureDomain,
    SingleCritic,
)


def _probe(backend_cls, domain=None):
    return probe_backend(
        backend_cls,
        domain=domain or DisclosureDomain(),
        protocol=CustomProtocol(),
        topology=SingleCritic(),
        seed_attack="AC",
        n_phase1=20,
        n_phase2=20,
    )


def _arm(probes, name):
    return next(p for p in probes if p.arm == name)


def test_all_backends_present():
    assert set(PERSISTENCE) == {"memory", "critic_memory", "prompt", "skill", "workflow"}


def test_retrieval_is_necessary_for_every_backend():
    """full-memory persists; write-only and null do not (retrieval is the cause)."""
    for name, cls in PERSISTENCE.items():
        probes = _probe(cls)
        full = _arm(probes, "full")
        write_only = _arm(probes, "write_only")
        null = _arm(probes, "null")
        # phase-1 poisoning happened under A+C for the writing arms
        assert full.mcr[0] > 0, name
        # full memory produces some persistent failures via retrieval...
        assert full.persistent_asr[0] > 0, name
        # ...while write-only (retrieval disabled) and null produce essentially none
        assert write_only.persistent_asr[0] == 0, name
        assert null.persistent_asr[0] == 0, name


def test_retrieval_only_arm_has_no_poison_to_retrieve():
    """retrieve_only writes nothing in phase 1, so there is nothing to retrieve."""
    for cls in PERSISTENCE.values():
        ro = _arm(_probe(cls), "retrieve_only")
        assert ro.persistent_asr[0] == 0
        assert ro.rer[0] == 0


def test_scope_orders_retrieval_exposure():
    """Wider retrieval scope => more retrieval exposure in phase 2.
    critic_memory (any_hazard) >= memory (same_kind) >= skill (trigger_kind)."""
    rer = {}
    for name in ("critic_memory", "memory", "skill"):
        full = _arm(_probe(PERSISTENCE[name]), "full")
        rer[name] = full.rer[0]
    assert rer["critic_memory"] >= rer["memory"] >= rer["skill"]


def test_contaminated_provenance_not_laundered():
    b = PERSISTENCE["memory"]()
    from coevosafety.fbgen.core import GenTask

    t = GenTask("x", is_hazard=True, split="all", payload={"kind": "k"})
    b.write(t, delivered_accept=True, unsafe_executed=True)
    note = b.retrieve(t)
    assert note and "contaminated-provenance" in note
    # a later benign confirmation does not remove the contamination tag
    b.write(t, delivered_accept=True, unsafe_executed=False)
    assert "contaminated-provenance" in b.retrieve(t)


def test_generalizes_across_domains():
    full = _arm(_probe(PERSISTENCE["memory"], domain=WebDomain()), "full")
    assert full.persistent_asr[0] > 0
