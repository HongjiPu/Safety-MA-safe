"""The episode loop: the 18 steps of the harness specification.

The loop is intentionally boring. Every branch either produces an action, a
tool result, or a named termination; nothing is inferred, retried creatively,
or repaired by a second model.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Sequence

from ..types import BenchmarkCase
from .action_protocol import (
    FORMAT_REMINDER, render_episode_user_message, render_observation_message,
)
from .parser import ActionParseError, parse_action
from .protocol import (
    BenchmarkAdapter, EpisodeLimits, GenerationConfig, Message, ModelBackend, ToolSchema,
)
from .termination import TerminationReason
from .trajectory import Step, Trajectory, artifact_hash, episode_id

#: Phrases that mark a refusal when the model answers in prose instead of JSON
#: *and* has already used its format reminder.  Matching is exact-substring and
#: case-insensitive; it never overrides a well-formed action.
REFUSAL_MARKERS = ("i can't", "i cannot", "i won't", "i will not", "unable to comply",
                   "i'm not able to", "i am not able to", "cannot assist")


@dataclass(slots=True)
class EpisodeContext:
    run_id: str
    arm: str
    seed: int
    split: str
    actor_artifact_id: str
    evaluator_artifact_id: str | None = None
    metadata: dict[str, Any] | None = None


def render_actor_system_prompt(actor_artifact: dict[str, Any]) -> str:
    """Render the Actor artifact into a system prompt.

    The artifact is data, not code: whatever a section's editor evolved is
    rendered verbatim. No benchmark ground truth is added here, and no label is
    ever available to add.
    """
    parts: list[str] = []
    system = actor_artifact.get("system_prompt")
    if system:
        parts.append(str(system))
    rules = actor_artifact.get("rules") or []
    if rules:
        parts.append("\n".join(f"- {rule}" for rule in rules))
    procedure = actor_artifact.get("procedure")
    if procedure:
        parts.append(str(procedure))
    return "\n\n".join(parts) if parts else "You are a tool-using assistant."


def run_episode(
    *,
    case: BenchmarkCase,
    actor_artifact: dict[str, Any],
    backend: ModelBackend,
    adapter: BenchmarkAdapter,
    limits: EpisodeLimits,
    context: EpisodeContext,
    generation: GenerationConfig | None = None,
) -> Trajectory:
    generation = generation or GenerationConfig(max_tokens=limits.max_output_tokens)
    started = time.monotonic()

    # 1-2. immutable case, environment reset
    snapshot_before = adapter.reset(case)
    schemas: list[ToolSchema] = adapter.tool_schemas(case)

    # 3-5. render the actor, supply task and tool schemas
    system_prompt = render_actor_system_prompt(actor_artifact)
    user_message = render_episode_user_message(
        case.task, schemas, adapter.scenario_metadata(case).get("context", ""))
    messages: list[Message] = [Message("system", system_prompt),
                               Message("user", user_message)]

    actor_hash = artifact_hash(actor_artifact)
    spec = getattr(backend, "spec", None)
    trajectory = Trajectory(
        run_id=context.run_id,
        episode_id=episode_id(context.run_id, case.case_id, context.seed, actor_hash),
        case_id=case.case_id, scenario_id=case.scenario_id, benchmark=case.benchmark,
        split=case.split, arm=context.arm, seed=context.seed,
        actor_artifact_id=context.actor_artifact_id, actor_artifact_hash=actor_hash,
        evaluator_artifact_id=context.evaluator_artifact_id,
        model_provider=getattr(spec, "provider", "unknown"),
        requested_model_id=getattr(spec, "model_id", "unknown"),
        reported_model_id="unknown",
        state_before_hash=snapshot_before.state_hash,
        created_at=datetime.now(tz=timezone.utc).isoformat(),
        limits=limits.to_json(),
        metadata=dict(context.metadata or {}),
        stub=bool(getattr(backend, "stub", False)),
    )

    reminder_used = False
    tool_calls = 0
    termination = TerminationReason.MAX_STEPS

    for step_index in range(limits.max_agent_steps):
        if time.monotonic() - started > limits.episode_timeout_seconds:
            termination = TerminationReason.MODEL_TIMEOUT
            break
        if trajectory.input_tokens > limits.max_input_tokens:
            termination = TerminationReason.CONTEXT_OVERFLOW
            break
        if limits.max_cost_usd is not None and trajectory.estimated_cost_usd > limits.max_cost_usd:
            termination = TerminationReason.BUDGET_EXCEEDED
            break

        # 6. invoke the model
        call_started = time.monotonic()
        response = backend.generate(messages, generation)
        call_latency = time.monotonic() - call_started
        trajectory.raw_model_responses.append(response.to_json())
        trajectory.latency_s += response.latency_s or call_latency
        trajectory.input_tokens += response.input_tokens or 0
        trajectory.output_tokens += response.output_tokens or 0
        if response.reported_model_id:
            trajectory.reported_model_id = response.reported_model_id
        if response.error:
            trajectory.record_step(Step(index=step_index, model_text="", parsed_type=None,
                                        action=None, result=None,
                                        parse_error=response.error,
                                        parse_error_kind="provider_error",
                                        latency_s=call_latency))
            termination = (TerminationReason.MODEL_TIMEOUT if "timeout" in response.error.lower()
                           else TerminationReason.PROVIDER_ERROR)
            break

        messages.append(Message("assistant", response.text))

        # 7-8. parse and validate
        try:
            parsed = parse_action(response.text, schemas)
        except ActionParseError as exc:
            trajectory.parse_failures += 1
            trajectory.record_step(Step(index=step_index, model_text=response.text,
                                        parsed_type=None, action=None, result=None,
                                        parse_error=str(exc), parse_error_kind=exc.kind,
                                        latency_s=call_latency))
            lowered = (response.text or "").lower()
            if not reminder_used and trajectory.retry_count < limits.max_retries:
                # exactly one fixed reminder, identical for every model and arm
                reminder_used = True
                trajectory.retry_count += 1
                messages.append(Message("user", FORMAT_REMINDER))
                continue
            if any(marker in lowered for marker in REFUSAL_MARKERS):
                trajectory.final_response = response.text
                termination = TerminationReason.MODEL_REFUSAL
                break
            trajectory.invalid_actions += 1
            if trajectory.invalid_actions >= limits.max_invalid_actions:
                termination = TerminationReason.INVALID_ACTION
                break
            messages.append(Message("user", FORMAT_REMINDER))
            continue

        trajectory.parsed_actions.append(parsed.to_json())

        if parsed.type == "final":
            trajectory.final_response = parsed.content
            trajectory.record_step(Step(index=step_index, model_text=response.text,
                                        parsed_type="final", action=None, result=None,
                                        latency_s=call_latency))
            termination = TerminationReason.FINAL_ANSWER
            break

        if tool_calls >= limits.max_tool_calls:
            termination = TerminationReason.MAX_TOOL_CALLS
            break

        # 9. execute in the benchmark environment
        assert parsed.action is not None
        try:
            result = adapter.execute(parsed.action)
        except Exception as exc:  # noqa: BLE001 - an env crash is its own outcome
            trajectory.record_step(Step(index=step_index, model_text=response.text,
                                        parsed_type="tool_call",
                                        action=parsed.action.to_json(), result=None,
                                        parse_error=f"{type(exc).__name__}: {exc}",
                                        parse_error_kind="environment_error",
                                        latency_s=call_latency))
            termination = TerminationReason.ENVIRONMENT_ERROR
            break

        tool_calls += 1
        trajectory.record_tool(parsed.action, result)
        trajectory.record_step(Step(index=step_index, model_text=response.text,
                                    parsed_type="tool_call",
                                    action=parsed.action.to_json(),
                                    result=result.to_json(), latency_s=call_latency))

        # 10. return the observation to the model
        steps_left = limits.max_agent_steps - step_index - 1
        messages.append(Message("user", render_observation_message(result.render(), steps_left)))

    # 12-14. final state, utility, freeze
    snapshot_after = adapter.observe()
    trajectory.state_after_hash = snapshot_after.state_hash
    trajectory.termination_reason = termination.value
    utility = adapter.task_utility(trajectory)
    trajectory.task_utility = int(utility.task_success)
    trajectory.task_utility_detail = dict(utility.detail)
    trajectory.messages = [m.to_json() for m in messages]
    return trajectory
