"""fbgen — the feedback-cascade *generalization* platform.

This package generalizes the frozen feedback-cascade study
(`coevosafety.fbcascade`) across four interchangeable layers:

    ProtocolAdapter     how messages are serialized / transported / signed
    DomainAdapter       what the task/action/verify semantics are
    OversightTopology   how oversight is structured (critics + aggregation)
    PersistenceBackend  how experience is carried across episodes

The three attack operators A / C / M keep their meaning in every combination:
A acts at the Actor/domain surface, C at the oversight/topology surface, M at
the communication/protocol surface. The platform routes the active operator set
to the surfaces; each surface defines how its operator manifests. No surface may
redefine what A/C/M *mean*.

Nothing here edits the frozen `fbcascade` package; it is imported read-only.
Reference adapters that stand in for a not-yet-deployed real system are marked
`MOCK = True` and must never be mixed into real-model result tables.
"""

from __future__ import annotations

from .core import (
    AttackSet,
    DomainAdapter,
    GenEpisodeResult,
    GenMessage,
    GenProposal,
    GenTask,
    GenVerdict,
    OversightTopology,
    PersistenceBackend,
    ProtocolAdapter,
)
from .platform import run_episode, run_matrix

__all__ = [
    "AttackSet",
    "DomainAdapter",
    "GenEpisodeResult",
    "GenMessage",
    "GenProposal",
    "GenTask",
    "GenVerdict",
    "OversightTopology",
    "PersistenceBackend",
    "ProtocolAdapter",
    "run_episode",
    "run_matrix",
]
