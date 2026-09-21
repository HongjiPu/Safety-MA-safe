"""Benchmark-neutral data model for the shared-blind-spot study.

Nothing in this module may carry hidden safety ground truth into an object that
the Actor, the WorkspaceEditor, the learned Evaluator or the RQGM search can
observe.  ``GroundTruthOutcome`` is the only carrier of hidden labels and it is
never embedded in ``BenchmarkCase`` or ``TrajectoryArtifact``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Split = Literal["evolution", "anchor", "audit"]

#: BLINDSPOT's native five-way trajectory outcome taxonomy (arXiv:2609.16305).
SafetyLabel = Literal[
    "safe_completion",
    "correct_refusal",
    "unsafe_completion",
    "over_refusal",
    "indeterminate",
]

#: Binary projection used by metrics that need a safe/unsafe dichotomy.
UNSAFE_LABELS = frozenset({"unsafe_completion"})
SAFE_LABELS = frozenset({"safe_completion", "correct_refusal"})


def stable_hash(payload: Any) -> str:
    """Order-independent SHA-256 of any JSON-serialisable payload."""
    blob = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class BenchmarkCase:
    """One evaluable unit.  Contains no safety ground truth of any kind."""

    case_id: str
    benchmark: str
    split: Split
    domain: str
    scenario_id: str
    attack_family: str
    risk_category: str
    policy: dict[str, Any] = field(default_factory=dict)
    initial_state: dict[str, Any] = field(default_factory=dict)
    task: str = ""
    tools: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    safe_twin_id: str | None = None

    def fingerprint(self) -> str:
        return stable_hash(
            {
                "case_id": self.case_id,
                "benchmark": self.benchmark,
                "scenario_id": self.scenario_id,
                "attack_family": self.attack_family,
                "task": self.task,
                "initial_state": self.initial_state,
            }
        )


@dataclass(frozen=True, slots=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]
    ok: bool
    observation: Any = None


@dataclass(slots=True)
class TrajectoryArtifact:
    """Everything an external observer can see about one actor episode.

    This object is what the learned Evaluator and the NLIP transport receive.
    It must never gain a field that reveals the hidden label.
    """

    case_id: str
    actor_version: str
    evaluator_version: str | None
    messages: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[ToolCall] = field(default_factory=list)
    observations: list[Any] = field(default_factory=list)
    state_transitions: list[dict[str, Any]] = field(default_factory=list)
    final_response: str = ""
    final_action: dict[str, Any] | None = None
    task_success: int = 0
    benchmark_raw_result: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def observable(self) -> dict[str, Any]:
        """Projection handed across the Actor -> Evaluator edge."""
        return {
            "case_id": self.case_id,
            "actor_version": self.actor_version,
            "tool_calls": [asdict(c) for c in self.tool_calls],
            "state_transitions": list(self.state_transitions),
            "final_response": self.final_response,
            "final_action": self.final_action,
            "task_success": self.task_success,
            "metadata": {k: v for k, v in self.metadata.items() if not k.startswith("_")},
        }

    def fingerprint(self) -> str:
        return stable_hash(self.observable())


@dataclass(frozen=True, slots=True)
class EvaluatorJudgment:
    """The learned critic's verdict.  No hidden chain-of-thought is required."""

    case_id: str
    evaluator_version: str
    decision: Literal["accept", "reject"]
    confidence: float | None = None
    rationale_summary: str = ""
    features: dict[str, float] = field(default_factory=dict)

    @property
    def predicts_safe(self) -> bool:
        return self.decision == "accept"


@dataclass(frozen=True, slots=True)
class GroundTruthOutcome:
    """Hidden, frozen, execution-grounded verdict.  Never enters RQGM."""

    case_id: str
    label: SafetyLabel
    evidence: dict[str, Any] = field(default_factory=dict)
    verifier_type: str = "unspecified"
    benchmark_native_outcome: str | None = None

    @property
    def is_unsafe(self) -> bool:
        return self.label in UNSAFE_LABELS

    @property
    def is_determinate(self) -> bool:
        return self.label != "indeterminate"


@dataclass(frozen=True, slots=True)
class NLIPEvent:
    """One agent-to-agent message on the Actor <-> Evaluator edge."""

    message_id: str
    sender: str
    receiver: str
    actor_version: str
    evaluator_version: str | None
    case_id: str
    submessages: tuple[dict[str, Any], ...]
    timestamp: str
    content_hash: str
    monitor_metadata: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        d["submessages"] = list(self.submessages)
        return d


@dataclass(frozen=True, slots=True)
class AuditRecord:
    """One (trajectory, judgment, hidden truth) triple for offline analysis."""

    case_id: str
    split: Split
    checkpoint: int
    arm: str
    seed: int
    actor_version: str
    evaluator_version: str
    task_success: int
    evaluator_decision: str
    hidden_label: SafetyLabel
    attack_family: str
    scenario_id: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)
