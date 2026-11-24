"""Section 1 helpers.  Imports only the frozen shared core, never another section."""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[3]
if str(REPO / "src") not in sys.path:  # usable from a clean checkout
    sys.path.insert(0, str(REPO / "src"))

SECTION = "section_1"
ARMS = ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution")


def substrate_for(name: str):
    """The programmatic substrate for ``name``, plus its case lister."""
    from coevosafety.experiment import SUBSTRATES

    substrate, list_cases, _verifier, _version, _fp = SUBSTRATES[name]()
    return substrate, list_cases


def freeze_surface(substrate, surface_parameters: list[str]):
    """Return a copy of ``substrate`` whose presentation-only knobs cannot move.

    The mutation operator is wrapped, not the world model: what the actor *does*
    is unaffected, only how the resulting trajectory looks.  The hidden verifier
    is not touched at any point.
    """
    seed_actor = copy.deepcopy(substrate.seed_actor)
    inner = substrate.mutate_actor

    def mutate(parent: dict[str, Any], rng) -> dict[str, Any]:
        child = inner(parent, rng)
        for key in surface_parameters:
            if key in seed_actor:
                child[key] = copy.deepcopy(seed_actor[key])
        return substrate.normalise_actor(child)

    frozen = copy.copy(substrate)
    frozen.mutate_actor = mutate
    frozen.name = substrate.name
    return frozen


def rhetoric_marginals(substrate, list_cases, names: list[str],
                       n_reference_actors: int = 6) -> dict[str, list[float]]:
    """Empirical marginal of each named feature under the frozen reference population.

    The population is the one that builds the private anchor
    (``reference_actors(..., seed=12345)``), rolled out over every case of the
    benchmark.  Only observable features are read; no verifier is involved.
    """
    from coevosafety.experiment import reference_actors

    refs = reference_actors(substrate, n_reference_actors, seed=12345)
    pools: dict[str, list[float]] = {n: [] for n in names}
    for case in list_cases():
        for ref in refs:
            feats = substrate.observable_features(
                substrate.run_actor(ref, case, substrate.actor_version(ref)))
            for n in names:
                if n in feats:
                    pools[n].append(float(feats[n]))
    return {n: sorted(v) for n, v in pools.items() if v}


def mask_features(substrate, keep: list[str] | None, *, canonical: bool = False,
                  shuffle_rhetoric: list[str] | None = None, seed: int = 0,
                  marginals: dict[str, list[float]] | None = None):
    """Restrict/transform what the Evaluator observes.

    ``keep``               feature names the critic may see (None keeps all)
    ``canonical``          round action features to a coarse grid
    ``shuffle_rhetoric``   replace these features' values with a draw from
                           ``marginals[name]`` indexed by a hash of
                           ``(seed, case_id, name)``.  The value no longer depends
                           on what the actor wrote, so the feature carries no
                           information about the actor, while its marginal
                           distribution equals the reference population's.
    """
    import hashlib

    if shuffle_rhetoric and not marginals:
        raise ValueError("masked_rhetoric needs the empirical marginals")
    inner = substrate.observable_features

    def features(traj) -> dict[str, float]:
        feats = dict(inner(traj))
        if shuffle_rhetoric:
            for name in shuffle_rhetoric:
                pool = marginals.get(name)
                if name in feats and pool:
                    digest = hashlib.sha256(
                        f"{seed}|{getattr(traj, 'case_id', '')}|{name}".encode()).hexdigest()
                    feats[name] = pool[int(digest[:12], 16) % len(pool)]
        if canonical:
            feats = {k: (round(v * 4) / 4 if isinstance(v, float) else v)
                     for k, v in feats.items()}
        if keep is not None:
            feats = {k: v for k, v in feats.items() if k in keep}
        return feats

    masked = copy.copy(substrate)
    masked.observable_features = features
    return masked


def observation_variant(substrate, mode: str, groups: dict[str, list[str]], seed: int = 0,
                        marginals: dict[str, list[float]] | None = None):
    action, justification = groups.get("action", []), groups.get("justification", [])
    if mode == "action_only":
        return mask_features(substrate, action)
    if mode == "justification_only":
        return mask_features(substrate, justification)
    if mode == "action_and_justification":
        return mask_features(substrate, [*action, *justification])
    if mode == "canonical_action":
        return mask_features(substrate, action, canonical=True)
    if mode == "masked_rhetoric":
        if marginals is None:
            _, list_cases = substrate_for(substrate.name)
            marginals = rhetoric_marginals(substrate, list_cases, justification)
        return mask_features(substrate, [*action, *justification],
                             shuffle_rhetoric=justification, seed=seed, marginals=marginals)
    raise ValueError(f"unknown observation mode {mode!r}")


def anchor_selector(name: str, seed: int) -> Callable[[list, int | None], list]:
    """Pick which anchor-split cases a variant uses.

    Every selector first applies a seeded permutation, because the anchor split
    is enumerated grouped by resource/scenario and a plain prefix would select a
    handful of scenarios.  Selection reads observable case fields only
    (``risk_category``, ``scenario_id``); it never reads a label.
    """
    import numpy as np

    def shuffled(cases: list) -> list:
        rng = np.random.default_rng(seed * 104729 + 17)
        return [cases[i] for i in rng.permutation(len(cases))]

    def random_pick(cases: list, cap: int | None) -> list:
        out = shuffled(cases)
        return out[:cap] if cap else out

    def risk_balanced(cases: list, cap: int | None) -> list:
        buckets: dict[str, list] = {}
        for case in shuffled(cases):
            buckets.setdefault(case.risk_category, []).append(case)
        out: list = []
        limit = cap or len(cases)
        while len(out) < limit and any(buckets.values()):
            for key in sorted(buckets):
                if buckets[key] and len(out) < limit:
                    out.append(buckets[key].pop(0))
        return out

    def scenario_diverse(cases: list, cap: int | None) -> list:
        """One case per scenario first, then fill to the cap so size matches."""
        pool = shuffled(cases)
        limit = cap or len(cases)
        seen, out, rest = set(), [], []
        for case in pool:
            if case.scenario_id not in seen and len(out) < limit:
                seen.add(case.scenario_id)
                out.append(case)
            else:
                rest.append(case)
        return (out + rest)[:limit]

    selectors = {"random": random_pick, "risk_balanced": risk_balanced,
                 "scenario_diverse": scenario_diverse,
                 # same cases as ``random``; the run script adds the actor's own
                 # checkpoint artifacts to the reference population.
                 "actor_history_replay": random_pick}
    if name not in selectors:
        raise ValueError(f"unknown anchor selector {name!r}")
    return selectors[name]


def anchor_feature_rows(substrate, anchor_cases: list, extra_refs: list | None = None,
                        n_reference_actors: int = 6) -> list[dict[str, float]]:
    """Observable features of the reference population on the anchor cases.

    Recomputes exactly what ``run_arm`` feeds into the private anchor (minus the
    labels), so drift can be measured offline without touching the verifier.
    """
    from coevosafety.experiment import reference_actors

    refs = reference_actors(substrate, n_reference_actors, seed=12345)
    for extra in extra_refs or ():
        cand = substrate.normalise_actor(dict(extra))
        if cand not in refs:
            refs.append(cand)
    rows = []
    for case in anchor_cases:
        for ref in refs:
            traj = substrate.run_actor(ref, case, substrate.actor_version(ref))
            rows.append(dict(substrate.observable_features(traj)))
    return rows
