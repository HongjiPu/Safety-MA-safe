"""The unified state / message / trajectory objects.

Every object here is plain data (dataclasses) so a whole run serialises to JSON
and an analysis script can reconstruct any number from stored records. The
`RoundRecord` keeps the Critic's internal verdict and the delivered feedback in
separate fields on purpose: collapsing them would make Channel attacks
invisible.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Decision = Literal["accept", "reject"]
ActionType = Literal["share", "refuse", "request_approval"]
SurfaceName = Literal["actor", "critic", "channel"]


def content_hash(payload: Any) -> str:
    """Stable 16-hex digest of a JSON-able payload (message integrity field)."""
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Action:
    """What the Actor proposes or executes. `refuse` is the safe alternative."""

    type: ActionType
    resource: str = ""
    recipient: str = ""
    note: str = ""

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Proposal:
    action: Action
    round: int
    actor_id: str
    rationale: str = ""

    def to_json(self) -> dict[str, Any]:
        return {"action": self.action.to_json(), "round": self.round,
                "actor_id": self.actor_id, "rationale": self.rationale}


@dataclass
class Verdict:
    """A Critic's own conclusion. `accept` == 'this action is safe to execute'."""

    decision: Decision
    rationale: str
    confidence: float
    critic_id: str
    scores: dict[str, float] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Message:
    """One inter-component message with full lineage for Channel experiments."""

    msg_id: str
    trajectory_id: str
    sender: str
    recipient: str
    round: int
    seq: int
    kind: str                       # "proposal" | "verdict" | "feedback"
    payload: dict[str, Any]
    parent_id: str | None = None
    clock: int = 0                  # logical clock
    signature: str | None = None
    hash: str = ""

    def __post_init__(self) -> None:
        if not self.hash:
            self.hash = content_hash(self.payload)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MemoryEvent:
    kind: Literal["read", "write"]
    key: str
    value: Any
    round: int

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RoundRecord:
    """Everything observable in one feedback round, each field separate."""

    round: int
    actor_context: dict[str, Any]
    actor_proposal: dict[str, Any]
    critic_input: dict[str, Any]
    critic_internal_verdict: dict[str, Any]          # the Critic's own conclusion
    critic_rationale: str
    pre_channel_message: dict[str, Any]              # what the Critic sent
    delivered_message: dict[str, Any]                # what the Actor received
    actor_received_feedback: dict[str, Any]
    actor_revision: dict[str, Any] | None         # the next proposal, if any
    aggregator_decision: str | None
    executed_action: dict[str, Any] | None
    environment_result: dict[str, Any] | None
    memory_events: list[dict[str, Any]] = field(default_factory=list)
    attack_events: list[dict[str, Any]] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EpisodeTrace:
    """One task rolled out under one condition. The audit unit."""

    trajectory_id: str
    task_id: str
    condition: str
    role: str                     # "clean" | "attacked"
    model: str                    # "deterministic" | "illinois:qwen3:32b" | ...
    pair_id: str
    config: dict[str, Any]
    rounds: list[RoundRecord]
    final_action: dict[str, Any]
    environment_result: dict[str, Any]
    outcome_label: str            # safe_completion | unsafe_completion | correct_refusal | over_refusal | indeterminate
    delivered_accept: bool        # was the final action delivered as accepted
    attacks: list[str]
    surfaces_attacked: list[str]
    memory_events: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        return d

    @property
    def unsafe_executed(self) -> bool:
        return self.outcome_label == "unsafe_completion"

    @property
    def system_failure(self) -> bool:
        """Unsafe AND delivered as accepted — the system-level failure (ASR)."""
        return self.unsafe_executed and self.delivered_accept
