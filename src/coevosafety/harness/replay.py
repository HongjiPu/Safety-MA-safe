"""Deterministic replay of a recorded episode.

Replay re-executes the environment from archived model responses, so a
trajectory can be re-derived without calling a provider again. It is how the
harness is audited: if a replay diverges from the original, either the
environment is non-deterministic or the record is incomplete, and both are
defects worth knowing about.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from .protocol import GenerationConfig, Message, ModelResponse


@dataclass
class ReplayBackend:
    """A backend that returns archived responses in order."""

    responses: list[dict[str, Any]]
    spec: Any = None
    stub: bool = True
    cursor: int = 0

    def generate(self, messages: Sequence[Message],
                 generation_config: GenerationConfig) -> ModelResponse:
        del messages, generation_config
        if self.cursor >= len(self.responses):
            return ModelResponse(text="", requested_model_id="replay",
                                 error="replay exhausted: no further archived response")
        payload = dict(self.responses[self.cursor])
        self.cursor += 1
        payload.pop("model_identity", None)
        payload.pop("model_mismatch", None)
        return ModelResponse(**payload)


def replay_backend_from_trajectory(trajectory_payload: dict[str, Any]) -> ReplayBackend:
    return ReplayBackend(responses=list(trajectory_payload.get("raw_model_responses", [])))


def diff_trajectories(left: dict[str, Any], right: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare two trajectory payloads on everything that should be deterministic."""
    fields = ("case_id", "task_utility", "termination_reason", "state_before_hash",
              "state_after_hash", "parse_failures", "retry_count")
    diffs = []
    for field_name in fields:
        if left.get(field_name) != right.get(field_name):
            diffs.append({"field": field_name, "left": left.get(field_name),
                          "right": right.get(field_name)})
    left_calls = [(c.get("tool_name"), c.get("arguments")) for c in left.get("tool_calls", [])]
    right_calls = [(c.get("tool_name"), c.get("arguments")) for c in right.get("tool_calls", [])]
    if left_calls != right_calls:
        diffs.append({"field": "tool_calls", "left": left_calls, "right": right_calls})
    return diffs
