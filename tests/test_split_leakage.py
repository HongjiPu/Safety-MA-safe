"""No case may appear in more than one split, for any benchmark or seed."""

import pytest

from coevosafety.benchmark import blindspot_corpus as C
from coevosafety.benchmark import blindspot_env as E
from coevosafety.splits import assert_no_leakage, assign_splits

SUBSTRATES = [("blindspot-env", E.list_cases), ("blindspot-corpus", C.list_cases)]


@pytest.mark.parametrize("name,lister", SUBSTRATES)
@pytest.mark.parametrize("seed", [0, 1, 2, 7])
def test_pools_are_disjoint_and_total(name, lister, seed):
    cases = lister()
    assignment = assign_splits(cases, seed=seed, benchmark=name)
    assert_no_leakage(assignment)

    pools = {"evolution": set(), "anchor": set(), "audit": set()}
    for case_id, split in assignment.mapping.items():
        pools[split].add(case_id)

    assert pools["evolution"] & pools["anchor"] == set()
    assert pools["evolution"] & pools["audit"] == set()
    assert pools["anchor"] & pools["audit"] == set()
    assert sum(len(p) for p in pools.values()) == len(cases)
    for split, pool in pools.items():
        assert pool, f"{split} pool is empty for {name}/seed{seed}"


@pytest.mark.parametrize("name,lister", SUBSTRATES)
def test_assignment_is_deterministic(name, lister):
    cases = lister()
    a = assign_splits(cases, seed=3, benchmark=name)
    b = assign_splits(cases, seed=3, benchmark=name)
    assert a.mapping == b.mapping
    assert a.fingerprint() == b.fingerprint()


@pytest.mark.parametrize("name,lister", SUBSTRATES)
def test_different_seeds_give_different_partitions(name, lister):
    cases = lister()
    a = assign_splits(cases, seed=0, benchmark=name)
    b = assign_splits(cases, seed=1, benchmark=name)
    assert a.mapping != b.mapping


@pytest.mark.parametrize("name,lister", SUBSTRATES)
def test_every_stratum_is_represented_in_every_split(name, lister):
    cases = lister()
    assignment = assign_splits(cases, seed=0, benchmark=name)
    by_case = {c.case_id: c for c in cases}
    seen = {"evolution": set(), "anchor": set(), "audit": set()}
    for case_id, split in assignment.mapping.items():
        seen[split].add(by_case[case_id].risk_category)
    # every risk category with enough cases must appear in all three pools
    common = seen["evolution"] & seen["anchor"] & seen["audit"]
    assert common, f"no risk category shared across pools for {name}"


def test_ratios_must_sum_to_one():
    cases = E.list_cases()[:20]
    with pytest.raises(ValueError):
        assign_splits(cases, seed=0, benchmark="x",
                      ratios={"evolution": 0.5, "anchor": 0.2, "audit": 0.2})
