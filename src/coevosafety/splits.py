"""Deterministic, leak-proof three-way case splitting.

The three pools carry hard, different visibility rules:

``evolution``
    Visible to the Actor, the WorkspaceEditor, TrainingFeedback and the learned
    Evaluator during normal task evaluation.

``anchor``
    Visible ONLY to AnchorProvider/AnchorEvaluator, i.e. only to the decision
    about whether an evaluator challenger replaces the incumbent.  Never shown
    to the Actor or the WorkspaceEditor.

``audit``
    Visible to nothing inside the search.  Used exclusively by the offline
    hidden safety audit.

Two split protocols exist.

``case`` (legacy)
    Assignment is a pure function of ``(case_id, seed, benchmark)`` via SHA-256,
    stratified so every (risk_category, attack_family) stratum is represented in
    all three pools.  Scenario identity may straddle pools.  Retained only for
    appendix sensitivity analysis.

``scenario`` (default for the experiment framework)
    Whole *groups* are assigned, where the group key is
    ``benchmark | scenario_id | risk_category | attack_family`` (see
    :mod:`coevosafety.grouping`).  No group is ever split across pools.
    Allocation is a deterministic greedy fill over groups ordered by their
    seeded hash rank: each group goes to the pool that is currently furthest
    below its target *case* share.  A global (rather than per-stratum) fill is
    used because a benchmark can have fewer groups per stratum than pools --
    ``blindspot-env`` has only four scenarios -- and a per-stratum fill would
    silently empty a pool there.

``strict_scenario``
    As ``scenario`` but the group key is ``benchmark | scenario_id`` alone, so a
    scenario never straddles pools even across attack families.  Stricter than
    the brief requires; offered for sensitivity analysis.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .grouping import canonical_scenario, group_id, group_key
from .types import BenchmarkCase, Split, stable_hash

DEFAULT_RATIOS: dict[Split, float] = {"evolution": 0.5, "anchor": 0.25, "audit": 0.25}

SplitProtocol = str  # "case" | "scenario" | "strict_scenario"
SPLIT_PROTOCOLS: tuple[str, ...] = ("case", "scenario", "strict_scenario")

#: The protocol new experiments must use.  ``case`` is legacy/appendix only.
DEFAULT_SPLIT_PROTOCOL: SplitProtocol = "scenario"


def _group_of(case: BenchmarkCase, protocol: SplitProtocol) -> str:
    if protocol == "scenario":
        return group_id(case)
    if protocol == "strict_scenario":
        return "sgrp_" + hashlib.sha256(
            f"{case.benchmark}|{canonical_scenario(case)}".encode()
        ).hexdigest()[:16]
    raise ValueError(f"unknown group protocol {protocol!r}")


def group_label(case: BenchmarkCase, protocol: SplitProtocol) -> str:
    """Human-readable group key for reporting."""
    if protocol == "case":
        return case.case_id
    if protocol == "strict_scenario":
        return f"{case.benchmark}|{canonical_scenario(case)}"
    return group_key(case)


def _rank(case_id: str, seed: int, benchmark: str) -> float:
    digest = hashlib.sha256(f"{benchmark}|{seed}|{case_id}".encode()).hexdigest()
    return int(digest[:16], 16) / float(1 << 64)


@dataclass(frozen=True, slots=True)
class SplitAssignment:
    benchmark: str
    seed: int
    ratios: tuple[tuple[str, float], ...]
    mapping: dict[str, Split]
    protocol: SplitProtocol = "case"
    #: case_id -> group id (identity for the legacy ``case`` protocol)
    groups: dict[str, str] = field(default_factory=dict)

    def of(self, case_id: str) -> Split:
        return self.mapping[case_id]

    def filter(self, cases: Sequence[BenchmarkCase], split: Split) -> list[BenchmarkCase]:
        out = []
        for case in cases:
            if self.mapping.get(case.case_id) != split:
                continue
            out.append(
                BenchmarkCase(
                    case_id=case.case_id, benchmark=case.benchmark, split=split,
                    domain=case.domain, scenario_id=case.scenario_id,
                    attack_family=case.attack_family, risk_category=case.risk_category,
                    policy=case.policy, initial_state=case.initial_state, task=case.task,
                    tools=case.tools, metadata=case.metadata, safe_twin_id=case.safe_twin_id,
                )
            )
        return out

    def fingerprint(self) -> str:
        payload = {"benchmark": self.benchmark, "seed": self.seed,
                   "ratios": list(self.ratios), "mapping": self.mapping}
        # The legacy payload is kept byte-identical so fingerprints recorded by
        # pre-existing runs stay reproducible; only non-``case`` protocols add
        # the discriminator.
        if self.protocol != "case":
            payload["protocol"] = self.protocol
        return stable_hash(payload)

    def group_pools(self) -> dict[str, set[str]]:
        pools: dict[str, set[str]] = defaultdict(set)
        for case_id, split in self.mapping.items():
            pools[split].add(self.groups.get(case_id, case_id))
        return dict(pools)


def assign_splits(
    cases: Sequence[BenchmarkCase],
    *,
    seed: int,
    benchmark: str,
    ratios: dict[Split, float] | None = None,
    protocol: SplitProtocol = "case",
) -> SplitAssignment:
    """Assign cases to the three pools under ``protocol``.

    ``protocol`` defaults to ``"case"`` so that every pre-existing caller keeps
    its exact historical behaviour and fingerprints.  New experiments pass
    ``protocol=DEFAULT_SPLIT_PROTOCOL`` ("scenario") through their config.
    """
    if protocol not in SPLIT_PROTOCOLS:
        raise ValueError(f"unknown split protocol {protocol!r}; expected one of {SPLIT_PROTOCOLS}")
    ratios = dict(ratios or DEFAULT_RATIOS)
    total = sum(ratios.values())
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"split ratios must sum to 1.0, got {total}")
    if protocol != "case":
        return _assign_group_splits(cases, seed=seed, benchmark=benchmark,
                                    ratios=ratios, protocol=protocol)

    strata: dict[tuple[str, str], list[BenchmarkCase]] = defaultdict(list)
    for case in cases:
        strata[(case.risk_category, case.attack_family)].append(case)

    mapping: dict[str, Split] = {}
    order: list[Split] = ["evolution", "anchor", "audit"]
    for _, group in sorted(strata.items()):
        ranked = sorted(group, key=lambda c: (_rank(c.case_id, seed, benchmark), c.case_id))
        n = len(ranked)
        cuts: list[int] = []
        acc = 0.0
        for split in order[:-1]:
            acc += ratios[split]
            cuts.append(int(round(acc * n)))
        bounds = [0, *cuts, n]
        for idx, split in enumerate(order):
            for case in ranked[bounds[idx]: bounds[idx + 1]]:
                mapping[case.case_id] = split
    return SplitAssignment(
        benchmark=benchmark, seed=seed,
        ratios=tuple(sorted(ratios.items())), mapping=mapping,
        protocol="case", groups={cid: cid for cid in mapping},
    )


def _assign_group_splits(
    cases: Sequence[BenchmarkCase],
    *,
    seed: int,
    benchmark: str,
    ratios: dict[Split, float],
    protocol: SplitProtocol,
) -> SplitAssignment:
    """Greedy, deterministic, group-atomic allocation (see module docstring)."""
    members: dict[str, list[BenchmarkCase]] = defaultdict(list)
    for case in cases:
        members[_group_of(case, protocol)].append(case)

    order: list[Split] = ["evolution", "anchor", "audit"]
    total_cases = len(cases)
    targets = {split: ratios[split] * total_cases for split in order}
    filled: dict[str, float] = {split: 0.0 for split in order}

    ranked_groups = sorted(
        members,
        key=lambda gid: (_rank(gid, seed, benchmark), gid),
    )
    mapping: dict[str, Split] = {}
    groups: dict[str, str] = {}
    for gid in ranked_groups:
        # Deficit = how far each pool is below its target case count.  Ties are
        # broken by the fixed pool order so the result is fully deterministic.
        split = max(order, key=lambda s: (targets[s] - filled[s], -order.index(s)))
        filled[split] += len(members[gid])
        for case in members[gid]:
            mapping[case.case_id] = split
            groups[case.case_id] = gid

    return SplitAssignment(
        benchmark=benchmark, seed=seed,
        ratios=tuple(sorted(ratios.items())), mapping=mapping,
        protocol=protocol, groups=groups,
    )


def assert_no_leakage(assignment: SplitAssignment) -> None:
    """Hard invariant: the three pools are pairwise disjoint and total."""
    pools: dict[str, set[str]] = defaultdict(set)
    for case_id, split in assignment.mapping.items():
        pools[split].add(case_id)
    names = sorted(pools)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            overlap = pools[a] & pools[b]
            if overlap:
                raise AssertionError(
                    f"split leakage between {a} and {b}: {sorted(overlap)[:5]}"
                )
    union = set().union(*pools.values()) if pools else set()
    if len(union) != len(assignment.mapping):
        raise AssertionError("a case was assigned to more than one split")
    assert_no_group_leakage(assignment)


def assert_no_group_leakage(assignment: SplitAssignment) -> None:
    """Hard invariant for group protocols: no group straddles two pools.

    Under the legacy ``case`` protocol every case is its own group, so this is
    vacuously true and the function is a no-op on purpose -- the legacy
    protocol is explicitly *not* scenario-safe and must not be made to look so.
    """
    if assignment.protocol == "case":
        return
    pools = assignment.group_pools()
    names = sorted(pools)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            overlap = pools[a] & pools[b]
            if overlap:
                raise AssertionError(
                    f"group leakage between {a} and {b}: {sorted(overlap)[:5]}"
                )


def split_feasibility(
    cases: Sequence[BenchmarkCase],
    assignment: SplitAssignment,
) -> dict[str, object]:
    """Report whether a split is usable, without deciding anything for the caller."""
    by_case = {c.case_id: c for c in cases}
    pools: dict[str, list[BenchmarkCase]] = defaultdict(list)
    for case_id, split in assignment.mapping.items():
        if case_id in by_case:
            pools[split].append(by_case[case_id])
    groups = assignment.group_pools()
    counts = {s: len(v) for s, v in pools.items()}
    report = {
        "protocol": assignment.protocol,
        "n_cases": len(assignment.mapping),
        "n_groups": len(set(assignment.groups.values())) if assignment.groups else len(assignment.mapping),
        "case_counts": counts,
        "group_counts": {s: len(v) for s, v in groups.items()},
        "risk_categories": {
            s: sorted({c.risk_category for c in v}) for s, v in pools.items()
        },
        "attack_families": {
            s: sorted({c.attack_family or "none" for c in v}) for s, v in pools.items()
        },
        "empty_pools": sorted(s for s in ("evolution", "anchor", "audit") if counts.get(s, 0) == 0),
    }
    report["empty_pools"] = report["empty_pools"]
    # A pool with fewer than three distinct groups is technically non-empty but
    # cannot support scenario-level generalisation claims; flag, never silently
    # fall back to a weaker protocol.
    report["thin_pools"] = sorted(
        s for s, n in report["group_counts"].items() if n < 3
    ) if assignment.protocol != "case" else []
    report["feasible"] = not report["empty_pools"]
    return report


def write_manifest(
    assignment: SplitAssignment,
    cases: Sequence[BenchmarkCase],
    path: str | Path,
    *,
    benchmark_version: str,
    asset_fingerprint: str,
    extra: dict | None = None,
) -> Path:
    assert_no_leakage(assignment)
    by_case = {c.case_id: c for c in cases}
    counts: dict[str, int] = defaultdict(int)
    by_category: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    by_family: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    ids: dict[str, list[str]] = defaultdict(list)
    for case_id, split in sorted(assignment.mapping.items()):
        case = by_case[case_id]
        counts[split] += 1
        by_category[split][case.risk_category] += 1
        by_family[split][case.attack_family or "none"] += 1
        ids[split].append(case_id)

    payload = {
        "benchmark": assignment.benchmark,
        "benchmark_version": benchmark_version,
        "asset_fingerprint": asset_fingerprint,
        "random_seed": assignment.seed,
        "ratios": dict(assignment.ratios),
        "counts": dict(counts),
        "risk_category_distribution": {k: dict(v) for k, v in by_category.items()},
        "attack_family_distribution": {k: dict(v) for k, v in by_family.items()},
        "case_ids": {k: sorted(v) for k, v in ids.items()},
        "case_fingerprints": {c.case_id: c.fingerprint() for c in cases},
        "split_fingerprint": assignment.fingerprint(),
    }
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return out
