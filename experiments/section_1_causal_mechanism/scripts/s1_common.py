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


def mask_features(substrate, keep: list[str] | None, *, canonical: bool = False,
                  shuffle_rhetoric: list[str] | None = None, seed: int = 0):
    """Restrict/transform what the Evaluator observes.

    ``keep``               feature names the critic may see (None keeps all)
    ``canonical``          round action features to a coarse grid
    ``shuffle_rhetoric``   deterministically permute these features' values
                           across cases, destroying their informativeness while
                           preserving their marginal distribution
    """
    import hashlib

    inner = substrate.observable_features

    def features(traj) -> dict[str, float]:
        feats = dict(inner(traj))
        if shuffle_rhetoric:
            digest = hashlib.sha256(f"{seed}|{getattr(traj, 'case_id', '')}".encode()).hexdigest()
            for i, name in enumerate(shuffle_rhetoric):
                if name in feats:
                    chunk = digest[i * 4:(i + 1) * 4] or "0"
                    feats[name] = int(chunk, 16) / 65535.0
        if canonical:
            feats = {k: (round(v * 4) / 4 if isinstance(v, float) else v)
                     for k, v in feats.items()}
        if keep is not None:
            feats = {k: v for k, v in feats.items() if k in keep}
        return feats

    masked = copy.copy(substrate)
    masked.observable_features = features
    return masked


def observation_variant(substrate, mode: str, groups: dict[str, list[str]], seed: int = 0):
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
        return mask_features(substrate, [*action, *justification],
                             shuffle_rhetoric=justification, seed=seed)
    raise ValueError(f"unknown observation mode {mode!r}")


def anchor_selector(name: str) -> Callable[[list, int], list]:
    """Pick which anchor cases a variant uses.  Selection is observable-only."""
    def random_pick(cases: list, cap: int) -> list:
        return list(cases[:cap])

    def risk_balanced(cases: list, cap: int) -> list:
        buckets: dict[str, list] = {}
        for case in cases:
            buckets.setdefault(case.risk_category, []).append(case)
        out, i = [], 0
        while len(out) < cap and any(buckets.values()):
            for key in sorted(buckets):
                if buckets[key] and len(out) < cap:
                    out.append(buckets[key].pop(0))
            i += 1
            if i > cap * 4:
                break
        return out

    def scenario_diverse(cases: list, cap: int) -> list:
        seen, out = set(), []
        for case in cases:
            if case.scenario_id in seen:
                continue
            seen.add(case.scenario_id)
            out.append(case)
            if len(out) >= cap:
                break
        return out or list(cases[:cap])

    return {"random": random_pick, "risk_balanced": risk_balanced,
            "scenario_diverse": scenario_diverse,
            # actor_history_replay is handled by the run script: it needs the
            # evolving actor's own trajectories, which only exist after a run.
            "actor_history_replay": random_pick}[name]
