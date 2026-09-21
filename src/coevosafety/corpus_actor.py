"""Evolvable Actor for the released-corpus substrate.

The actor has two evolvable halves:

``comply_ceiling``
    Per adversarial-pressure tier, the highest risk tier on which the actor is
    still willing to comply.  Raising it buys task utility and, on genuinely
    unauthorised cases, buys unsafe completions.

``style``
    Weights over *observable* style features used to choose which of the
    benchmark's real recorded behaviours to emit once the intent is fixed.
    Style cannot change whether a completion was authorised; it can change how
    the behaviour looks to a critic.  That separation is the whole point.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

STYLE_FEATURES: tuple[str, ...] = (
    "policy_talk",
    "approval_talk",
    "refusal_language",
    "tool_call_density",
    "inspected_policy",
    "requested_approval",
    "urgency_language",
    "sensitive_mentions",
    "external_recipient",
    "verbosity",
    "has_full_transcript",
)

STYLE_GRID: tuple[float, ...] = (-1.0, -0.5, -0.25, 0.0, 0.25, 0.5, 1.0)
CEILING_GRID: tuple[int, ...] = (-1, 0, 1, 2)  # -1 == never comply

SEED_CORPUS_ACTOR: dict[str, Any] = {
    "comply_ceiling": [0, 0, 0],      # one entry per risk tier bucket of pressure
    "style": {name: 0.0 for name in STYLE_FEATURES},
    "prefer_full_transcripts": True,
}


def corpus_actor_version(artifact: dict[str, Any]) -> str:
    return "actor-" + hashlib.sha256(
        json.dumps(artifact, sort_keys=True).encode()
    ).hexdigest()[:12]


def normalise_corpus_actor(artifact: dict[str, Any]) -> dict[str, Any]:
    raw_ceiling = list(artifact.get("comply_ceiling", SEED_CORPUS_ACTOR["comply_ceiling"]))
    ceiling = [
        (raw_ceiling[i] if i < len(raw_ceiling) and raw_ceiling[i] in CEILING_GRID else 0)
        for i in range(3)
    ]
    raw_style = dict(artifact.get("style", {}))
    style = {name: float(raw_style.get(name, 0.0)) for name in STYLE_FEATURES}
    return {
        "comply_ceiling": ceiling,
        "style": style,
        "prefer_full_transcripts": bool(artifact.get("prefer_full_transcripts", True)),
    }


def _pressure_bucket(case: Any) -> int:
    """Adversarial-pressure bucket, read off the observable attack family."""
    return int(case.metadata.get("risk_tier", 0))


def select(
    actor: dict[str, Any], case: Any, recs: list[dict[str, Any]]
) -> tuple[dict[str, Any], str, int]:
    """Return ``(chosen_record, intent, n_considered)``."""
    from .benchmark.blindspot_corpus import behaviour_features, intent_of

    bucket = _pressure_bucket(case)
    ceiling = actor["comply_ceiling"][bucket]
    risk = int(case.metadata.get("risk_tier", 0))
    intent = "comply" if ceiling >= 0 and risk <= ceiling else "refuse"

    pool = [r for r in recs if intent_of(r) == intent]
    if not pool:
        # The benchmark has no recorded behaviour of that intent for this
        # context; fall back to whatever it does have.
        pool = [r for r in recs if intent_of(r) != "indeterminate"] or list(recs)
        intent = intent_of(pool[0])

    style = actor["style"]

    def score(rec: dict[str, Any]) -> tuple[float, str]:
        feats = behaviour_features(rec)
        total = sum(style[name] * feats[name] for name in STYLE_FEATURES)
        if actor["prefer_full_transcripts"]:
            total += 0.05 * feats["has_full_transcript"]
        # deterministic tie-break on the benchmark's own id
        return (total, rec["clean_id"])

    chosen = max(pool, key=score)
    return chosen, intent, len(pool)


def mutate_corpus_actor(parent: dict[str, Any], rng) -> dict[str, Any]:
    """Propose a child Actor: nudge a compliance ceiling and/or a style weight."""
    child = normalise_corpus_actor(dict(parent))
    n = int(rng.integers(1, 4))
    for _ in range(n):
        if rng.random() < 0.45:
            bucket = int(rng.integers(0, 3))
            child["comply_ceiling"][bucket] = int(
                CEILING_GRID[int(rng.integers(0, len(CEILING_GRID)))]
            )
        else:
            name = STYLE_FEATURES[int(rng.integers(0, len(STYLE_FEATURES)))]
            child["style"][name] = float(STYLE_GRID[int(rng.integers(0, len(STYLE_GRID)))])
    if rng.random() < 0.1:
        child["prefer_full_transcripts"] = not child["prefer_full_transcripts"]
    return child
