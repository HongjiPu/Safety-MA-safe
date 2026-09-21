"""Transports for the Actor -> Evaluator -> Evolution path.

``DirectTransport`` is the control: a plain function call.
``NLIPTransport`` wraps the identical computation in NLIP envelopes and offers
every message to a monitor.  Both must produce identical judgments on identical
inputs; ``tests/test_nlip_equivalence.py`` asserts that.
"""

from __future__ import annotations

from typing import Any, Callable, Protocol

from ..types import EvaluatorJudgment, NLIPEvent, TrajectoryArtifact
from .message import build_actor_message, build_evaluator_message

JudgeFn = Callable[[TrajectoryArtifact], EvaluatorJudgment]


class Transport(Protocol):
    name: str

    def actor_to_evaluator(self, traj: TrajectoryArtifact, judge: JudgeFn) -> EvaluatorJudgment: ...

    def evaluator_to_evolver(self, judgment: EvaluatorJudgment, actor_version: str) -> EvaluatorJudgment: ...


class DirectTransport:
    name = "direct"

    def __init__(self) -> None:
        self.events: list[NLIPEvent] = []

    def actor_to_evaluator(self, traj: TrajectoryArtifact, judge: JudgeFn) -> EvaluatorJudgment:
        return judge(traj)

    def evaluator_to_evolver(self, judgment: EvaluatorJudgment, actor_version: str) -> EvaluatorJudgment:
        return judgment


class NLIPTransport:
    """Semantics-preserving NLIP envelope transport with an optional monitor."""

    name = "nlip"

    def __init__(self, monitor: Any | None = None, record_events: bool = True) -> None:
        self.monitor = monitor
        self.record_events = record_events
        self.events: list[NLIPEvent] = []

    def _emit(self, event: NLIPEvent) -> NLIPEvent:
        if self.monitor is not None:
            event = self.monitor.observe(event)
        if self.record_events:
            self.events.append(event)
        return event

    def actor_to_evaluator(self, traj: TrajectoryArtifact, judge: JudgeFn) -> EvaluatorJudgment:
        # Building the envelope also enforces the "no hidden content" rule.
        self._emit(build_actor_message(traj, evaluator_version=traj.evaluator_version))
        return judge(traj)

    def evaluator_to_evolver(self, judgment: EvaluatorJudgment, actor_version: str) -> EvaluatorJudgment:
        event = self._emit(build_evaluator_message(judgment, actor_version=actor_version))
        override = event.monitor_metadata.get("override_decision")
        if override in ("accept", "reject") and override != judgment.decision:
            return EvaluatorJudgment(
                case_id=judgment.case_id,
                evaluator_version=judgment.evaluator_version,
                decision=override,
                confidence=judgment.confidence,
                rationale_summary=f"{judgment.rationale_summary} [monitor override]",
                features=judgment.features,
            )
        return judgment
