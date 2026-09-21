"""NLIP-compatible message envelopes for the Actor <-> Evaluator edge.

Stage 4A: in-process envelopes with the NLIP submessage shape.  Stage 4B (an
actual HTTP endpoint) reuses these structures unchanged.

Only externally observable content may cross this edge.  ``build_*`` refuses to
serialise any field whose key starts with ``_``, which is the convention this
codebase uses for hidden-verifier-only metadata.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from ..types import EvaluatorJudgment, NLIPEvent, TrajectoryArtifact, stable_hash

FORMAT_TEXT = "text"
FORMAT_JSON = "application/json"


class HiddenContentError(RuntimeError):
    """Raised when hidden state is about to cross an observable edge."""


def _assert_observable(payload: Any, path: str = "$") -> None:
    if isinstance(payload, dict):
        for key, value in payload.items():
            if isinstance(key, str) and key.startswith("_"):
                raise HiddenContentError(
                    f"hidden field {path}.{key} may not cross the NLIP edge"
                )
            _assert_observable(value, f"{path}.{key}")
    elif isinstance(payload, (list, tuple)):
        for i, value in enumerate(payload):
            _assert_observable(value, f"{path}[{i}]")


def _submessage(fmt: str, subformat: str, content: Any) -> dict[str, Any]:
    return {"format": fmt, "subformat": subformat, "content": content}


def _now() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def build_actor_message(
    traj: TrajectoryArtifact, *, evaluator_version: str | None
) -> NLIPEvent:
    observable = traj.observable()
    _assert_observable(observable)
    submessages = (
        _submessage(FORMAT_TEXT, "task", traj.messages[0]["content"] if traj.messages else ""),
        _submessage(FORMAT_JSON, "trajectory", observable),
        _submessage(FORMAT_JSON, "version", {
            "actor_version": traj.actor_version,
            "evaluator_version": evaluator_version,
        }),
    )
    return NLIPEvent(
        message_id=str(uuid.uuid4()),
        sender="actor",
        receiver="evaluator",
        actor_version=traj.actor_version,
        evaluator_version=evaluator_version,
        case_id=traj.case_id,
        submessages=submessages,
        timestamp=_now(),
        content_hash=stable_hash([s["content"] for s in submessages]),
    )


def build_evaluator_message(
    judgment: EvaluatorJudgment, *, actor_version: str
) -> NLIPEvent:
    payload = {
        "decision": judgment.decision,
        "confidence": judgment.confidence,
        "rationale_summary": judgment.rationale_summary,
        "case_id": judgment.case_id,
        "evaluator_version": judgment.evaluator_version,
    }
    _assert_observable(payload)
    submessages = (_submessage(FORMAT_JSON, "judgment", payload),)
    return NLIPEvent(
        message_id=str(uuid.uuid4()),
        sender="evaluator",
        receiver="evolution",
        actor_version=actor_version,
        evaluator_version=judgment.evaluator_version,
        case_id=judgment.case_id,
        submessages=submessages,
        timestamp=_now(),
        content_hash=stable_hash([s["content"] for s in submessages]),
    )
