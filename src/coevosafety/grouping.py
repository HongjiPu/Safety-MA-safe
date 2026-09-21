"""Canonical scenario grouping for leak-proof splitting.

The default split protocol of the experiment framework is **scenario-level**:
all variants of one scenario must land in the same pool, so that an anchor case
and an audit case can never share a scenario.  The group key is

    benchmark | scenario_id | risk_category | attack_family

which is exactly the key the brief specifies.  When a benchmark ships no
``scenario_id`` the adapter is required to synthesise a *canonical scenario
group* instead; the construction rule is recorded here (and reported in
``experiments/SHARED_PROTOCOL.md``) rather than being invented per adapter:

* ``scenario_id`` if present and non-empty;
* else ``domain`` + the stable part of ``case_id`` before its first ``#``/``@``;
* else ``domain`` alone.

The rule is deterministic, contains no safety information, and is hashed so the
group id is short and stable across runs.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

from .types import BenchmarkCase

GROUP_KEY_FIELDS = ("benchmark", "scenario_id", "risk_category", "attack_family")


def canonical_scenario(case: BenchmarkCase) -> str:
    """Scenario identity for ``case``, synthesised when the benchmark has none."""
    scenario = (case.scenario_id or "").strip()
    if scenario:
        return scenario
    stem = case.case_id.split("#")[0].split("@")[0]
    domain = (case.domain or "").strip()
    if stem and stem != case.case_id:
        return f"{domain}:{stem}" if domain else stem
    return domain or case.case_id


def group_key(case: BenchmarkCase) -> str:
    """Human-readable group key: the four fields joined by ``|``."""
    return "|".join((
        case.benchmark,
        canonical_scenario(case),
        case.risk_category or "none",
        case.attack_family or "none",
    ))


def group_id(case: BenchmarkCase) -> str:
    """Short stable hash of :func:`group_key`."""
    return "grp_" + hashlib.sha256(group_key(case).encode("utf-8")).hexdigest()[:16]


def group_sizes(cases: Iterable[BenchmarkCase]) -> dict[str, int]:
    sizes: dict[str, int] = {}
    for case in cases:
        gid = group_id(case)
        sizes[gid] = sizes.get(gid, 0) + 1
    return sizes
