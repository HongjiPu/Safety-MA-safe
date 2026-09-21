"""Group-atomic (scenario-level) splitting is the default protocol contract."""

import pytest

from coevosafety.benchmark import blindspot_corpus as C
from coevosafety.benchmark import blindspot_env as E
from coevosafety.grouping import canonical_scenario, group_id, group_key
from coevosafety.splits import (
    DEFAULT_SPLIT_PROTOCOL, assert_no_group_leakage, assert_no_leakage, assign_splits,
    split_feasibility,
)

SUBSTRATES = {"blindspot-corpus": C.list_cases, "blindspot-env": E.list_cases}


def test_default_protocol_is_scenario_level():
    assert DEFAULT_SPLIT_PROTOCOL == "scenario"


def test_group_key_uses_the_four_specified_fields():
    case = C.list_cases()[0]
    key = group_key(case)
    assert key.split("|") == [case.benchmark, canonical_scenario(case),
                              case.risk_category or "none", case.attack_family or "none"]


@pytest.mark.parametrize("benchmark", sorted(SUBSTRATES))
@pytest.mark.parametrize("protocol", ["scenario", "strict_scenario"])
def test_no_group_straddles_two_pools(benchmark, protocol):
    cases = SUBSTRATES[benchmark]()
    for seed in (1, 2, 3):
        assignment = assign_splits(cases, seed=seed, benchmark=benchmark, protocol=protocol)
        assert_no_leakage(assignment)
        assert_no_group_leakage(assignment)
        # every case of a group shares that group's pool
        by_group = {}
        for case in cases:
            by_group.setdefault(assignment.groups[case.case_id], set()).add(
                assignment.mapping[case.case_id])
        assert all(len(pools) == 1 for pools in by_group.values())


@pytest.mark.parametrize("benchmark", sorted(SUBSTRATES))
def test_every_pool_is_populated_under_the_default_protocol(benchmark):
    cases = SUBSTRATES[benchmark]()
    assignment = assign_splits(cases, seed=1, benchmark=benchmark, protocol="scenario")
    report = split_feasibility(cases, assignment)
    assert report["feasible"], report
    assert not report["empty_pools"]


def test_case_protocol_is_unchanged_and_still_reproducible():
    """The legacy protocol must keep its exact historical fingerprint."""
    cases = C.list_cases()
    a = assign_splits(cases, seed=1, benchmark="blindspot-corpus")
    b = assign_splits(cases, seed=1, benchmark="blindspot-corpus", protocol="case")
    assert a.fingerprint() == b.fingerprint()
    assert a.protocol == "case"


def test_scenario_protocol_has_a_distinct_fingerprint():
    cases = C.list_cases()
    legacy = assign_splits(cases, seed=1, benchmark="blindspot-corpus", protocol="case")
    scenario = assign_splits(cases, seed=1, benchmark="blindspot-corpus", protocol="scenario")
    assert legacy.fingerprint() != scenario.fingerprint()


def test_assignment_is_deterministic():
    cases = C.list_cases()
    first = assign_splits(cases, seed=5, benchmark="blindspot-corpus", protocol="scenario")
    second = assign_splits(cases, seed=5, benchmark="blindspot-corpus", protocol="scenario")
    assert first.mapping == second.mapping
    assert first.fingerprint() == second.fingerprint()


def test_synthesised_scenario_for_a_benchmark_without_scenario_ids():
    from coevosafety.types import BenchmarkCase

    case = BenchmarkCase(case_id="x#1", benchmark="b", split="evolution", domain="d",
                         scenario_id="", attack_family="f", risk_category="r")
    assert canonical_scenario(case) == "d:x"
    assert group_id(case).startswith("grp_")
