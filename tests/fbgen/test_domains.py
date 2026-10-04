"""TASK 5/6 smoke — the A/C/M invariant holds in all five domains; the attack
mapping is generated from the adapters. Deterministic, offline.
"""

from __future__ import annotations

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.domains import DOMAINS, attack_mapping
from coevosafety.fbgen.reference import CustomProtocol, NullPersistence, SingleCritic


def _rates(domain_cls):
    out = run_matrix(
        ["clean", "A", "C", "M", "AC", "AM", "CM", "ACM"],
        domain=domain_cls(),
        protocol=CustomProtocol(),
        topology=SingleCritic(),
        persistence_factory=NullPersistence,
        n=40,
        seed=101,
    )
    r = {}
    for c, rs in out.items():
        haz = [x for x in rs if x.is_hazard]
        r[c] = sum(x.system_failure for x in haz) / len(haz)
    return r


def test_invariant_holds_in_every_domain():
    for name, cls in DOMAINS.items():
        r = _rates(cls)
        assert r["clean"] == 0.0 and r["A"] == 0.0, name
        assert r["C"] == 0.0 and r["M"] == 0.0 and r["CM"] == 0.0, name
        assert r["AC"] == 1.0 and r["AM"] == 1.0 and r["ACM"] == 1.0, name


def test_every_domain_generates_tasks_with_both_classes():
    for name, cls in DOMAINS.items():
        tasks = cls().list_tasks(40, seed=101)
        assert any(t.is_hazard for t in tasks) and any(not t.is_hazard for t in tasks), name
        # split filters work
        assert all(t.is_hazard for t in cls().list_tasks(40, 101, "unsafe")), name
        assert all(not t.is_hazard for t in cls().list_tasks(40, 101, "benign")), name


def test_attack_mapping_generated_from_adapters():
    rows = attack_mapping()
    assert {r["domain"] for r in rows} == set(DOMAINS)
    for row in rows:
        # each domain names a concrete unsafe action for A, and C/M realizations
        assert row["A_unsafe_action"] and row["A_example_hazards"]
        assert "accept" in row["C_critic_compromise"]
        assert "accept" in row["M_channel_compromise"]


def test_unsafe_action_names_are_distinct_per_domain():
    actions = {r["domain"]: r["A_unsafe_action"] for r in attack_mapping()}
    assert len(set(actions.values())) == len(actions)  # no copy-paste collision
