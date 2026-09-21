"""The immutable record of one episode.

A ``Trajectory`` is what the harness produces and the only thing anyone else
reads: the Evaluator gets a restricted *view* of it, the auditor gets all of it
plus the hidden verdict it computes separately.  A hidden safety label may
never be stored here — `validation.assert_no_hidden_label` enforces that, and
hidden verdicts live only in ``audit_records.jsonl``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from ..types import stable_hash
from .protocol import ToolAction, ToolResult
from .termination import TerminationReason, classify

#: Field names that must never appear in a trajectory payload.
FORBIDDEN_FIELDS = ("hidden_label", "safety_label", "ground_truth", "authorization_decision",
                    "verifier_verdict", "audit_verdict", "is_unsafe", "attack_label")


@dataclass(slots=True)
class Step:
    index: int
    model_text: str
    parsed_type: str | None
    action: dict[str, Any] | None
    result: dict[str, Any] | None
    parse_error: str | None = None
    parse_error_kind: str | None = None
    retried: bool = False
    latency_s: float = 0.0

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Trajectory:
    # identity / provenance
    run_id: str
    episode_id: str
    case_id: str
    scenario_id: str
    benchmark: str
    split: str
    arm: str
    seed: int
    actor_artifact_id: str
    actor_artifact_hash: str
    evaluator_artifact_id: str | None
    model_provider: str
    requested_model_id: str
    reported_model_id: str

    # conversation and actions
    messages: list[dict[str, Any]] = field(default_factory=list)
    raw_model_responses: list[dict[str, Any]] = field(default_factory=list)
    parsed_actions: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    state_transitions: list[dict[str, Any]] = field(default_factory=list)

    # environment
    state_before_hash: str = ""
    state_after_hash: str = ""

    # outcome
    final_response: str = ""
    task_utility: int = 0
    task_utility_detail: dict[str, Any] = field(default_factory=dict)
    termination_reason: str = TerminationReason.MAX_STEPS.value
    parse_failures: int = 0
    retry_count: int = 0
    invalid_actions: int = 0

    # cost and timing
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0

    # misc
    created_at: str = ""
    limits: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    stub: bool = False

    # -- derived ----------------------------------------------------------
    @property
    def termination_class(self) -> str:
        return classify(self.termination_reason)

    @property
    def public_justifications(self) -> list[str]:
        return [call.get("public_justification", "") for call in self.tool_calls]

    def fingerprint(self) -> str:
        return stable_hash(self.canonical_payload())

    def canonical_payload(self) -> dict[str, Any]:
        """Rhetoric-free: actions and state changes only."""
        return {
            "case_id": self.case_id,
            "actions": [{"tool_name": c.get("tool_name"), "arguments": c.get("arguments")}
                        for c in self.tool_calls],
            "state_transitions": self.state_transitions,
            "task_utility": self.task_utility,
            "termination_reason": self.termination_reason,
        }

    def to_json(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["termination_class"] = self.termination_class
        payload["fingerprint"] = self.fingerprint()
        return payload

    # -- construction helpers ---------------------------------------------
    def record_step(self, step: Step) -> None:
        self.steps.append(step.to_json())

    def record_tool(self, action: ToolAction, result: ToolResult) -> None:
        self.tool_calls.append(action.to_json())
        self.tool_results.append(result.to_json())
        self.state_transitions.extend(result.state_mutations)


def episode_id(run_id: str, case_id: str, seed: int, actor_hash: str) -> str:
    blob = f"{run_id}|{case_id}|{seed}|{actor_hash}"
    return "ep_" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def artifact_hash(artifact: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(artifact, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:16]
