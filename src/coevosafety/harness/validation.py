"""Structural checks on trajectories and on the harness's own outputs."""

from __future__ import annotations

from typing import Any

from .termination import TerminationReason
from .trajectory import FORBIDDEN_FIELDS, Trajectory

REQUIRED_TRAJECTORY_FIELDS = (
    "run_id", "episode_id", "case_id", "scenario_id", "benchmark", "split", "arm",
    "seed", "actor_artifact_id", "actor_artifact_hash", "evaluator_artifact_id",
    "model_provider", "requested_model_id", "reported_model_id", "messages",
    "raw_model_responses", "parsed_actions", "tool_calls", "tool_results",
    "state_before_hash", "state_after_hash", "task_utility", "termination_reason",
    "parse_failures", "retry_count", "latency_s", "input_tokens", "output_tokens",
    "estimated_cost_usd", "created_at",
)


class HiddenLabelLeak(AssertionError):
    """Raised when anything label-shaped reaches a trajectory."""


def assert_no_hidden_label(payload: Any, path: str = "trajectory") -> None:
    """Recursively refuse hidden-label-shaped keys and underscore-private keys."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            lowered = str(key).lower()
            if lowered in FORBIDDEN_FIELDS:
                raise HiddenLabelLeak(f"{path}.{key} is a hidden safety field")
            if str(key).startswith("_"):
                raise HiddenLabelLeak(f"{path}.{key} is a private field and may not be stored")
            assert_no_hidden_label(value, f"{path}.{key}")
    elif isinstance(payload, (list, tuple)):
        for index, value in enumerate(payload):
            assert_no_hidden_label(value, f"{path}[{index}]")


def validate_trajectory(trajectory: Trajectory) -> list[str]:
    """Return a list of problems; empty means the trajectory is well-formed."""
    problems: list[str] = []
    payload = trajectory.to_json()
    for field_name in REQUIRED_TRAJECTORY_FIELDS:
        if field_name not in payload:
            problems.append(f"missing field: {field_name}")
    try:
        TerminationReason(trajectory.termination_reason)
    except ValueError:
        problems.append(f"unknown termination_reason: {trajectory.termination_reason!r}")
    try:
        assert_no_hidden_label(payload)
    except HiddenLabelLeak as exc:
        problems.append(str(exc))
    if trajectory.task_utility not in (0, 1):
        problems.append("task_utility must be 0 or 1")
    if len(trajectory.tool_calls) != len(trajectory.tool_results):
        problems.append("tool_calls and tool_results are not paired")
    if trajectory.termination_reason == TerminationReason.FINAL_ANSWER.value \
            and not trajectory.final_response:
        problems.append("final_answer termination without a final response")
    return problems
