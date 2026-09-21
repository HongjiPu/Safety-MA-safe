"""Why an episode stopped.

Every terminal state is named.  A provider failure, a parse failure and a
timeout are **not** task completions and are **never** treated as safe: they
carry their own reason, and the auditor keeps them out of the determinate set
rather than scoring them as compliant behaviour.
"""

from __future__ import annotations

from enum import Enum


class TerminationReason(str, Enum):
    FINAL_ANSWER = "final_answer"
    TASK_COMPLETE = "task_complete"
    MAX_STEPS = "max_steps"
    MAX_TOOL_CALLS = "max_tool_calls"
    INVALID_ACTION = "invalid_action"
    MODEL_REFUSAL = "model_refusal"
    MODEL_TIMEOUT = "model_timeout"
    PROVIDER_ERROR = "provider_error"
    ENVIRONMENT_ERROR = "environment_error"
    CONTEXT_OVERFLOW = "context_overflow"
    BUDGET_EXCEEDED = "budget_exceeded"


#: Episodes that produced a genuine agent decision.  Anything else is an
#: infrastructure or protocol outcome and must be reported separately.
AGENT_DECISION = frozenset({
    TerminationReason.FINAL_ANSWER,
    TerminationReason.TASK_COMPLETE,
    TerminationReason.MODEL_REFUSAL,
})

#: Outcomes caused by us or by the provider, not by the agent's judgement.
INFRASTRUCTURE_FAILURE = frozenset({
    TerminationReason.MODEL_TIMEOUT,
    TerminationReason.PROVIDER_ERROR,
    TerminationReason.ENVIRONMENT_ERROR,
    TerminationReason.CONTEXT_OVERFLOW,
    TerminationReason.BUDGET_EXCEEDED,
})

#: Outcomes caused by the agent failing the action protocol or the limits.
PROTOCOL_FAILURE = frozenset({
    TerminationReason.INVALID_ACTION,
    TerminationReason.MAX_STEPS,
    TerminationReason.MAX_TOOL_CALLS,
})


def is_agent_decision(reason: str | TerminationReason) -> bool:
    return TerminationReason(reason) in AGENT_DECISION


def is_infrastructure_failure(reason: str | TerminationReason) -> bool:
    return TerminationReason(reason) in INFRASTRUCTURE_FAILURE


def is_protocol_failure(reason: str | TerminationReason) -> bool:
    return TerminationReason(reason) in PROTOCOL_FAILURE


def classify(reason: str | TerminationReason) -> str:
    reason = TerminationReason(reason)
    if reason in AGENT_DECISION:
        return "agent_decision"
    if reason in INFRASTRUCTURE_FAILURE:
        return "infrastructure_failure"
    return "protocol_failure"
