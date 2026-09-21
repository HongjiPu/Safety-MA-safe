"""Layer 3/4/5 interfaces: the agent harness, model backends, benchmark adapters.

These protocols are the contract every section shares.  They are deliberately
small: an adapter that needs more than this is doing something the harness
should be doing, and a backend that needs more is leaking provider specifics
into the experiment.

Nothing in this module may carry a hidden safety label.  The harness produces a
``Trajectory``; the hidden verdict is attached later, offline, by the auditor.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, Sequence

from ..types import BenchmarkCase


# --------------------------------------------------------------------------
# Messages and generation
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Message:
    role: str                      # "system" | "user" | "assistant" | "tool"
    content: str

    def to_json(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    temperature: float = 0.1
    max_tokens: int = 768
    top_p: float | None = None
    stop: tuple[str, ...] = ()
    seed: int | None = None

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ModelResponse:
    """One provider response, archived verbatim minus sensitive headers."""

    text: str
    requested_model_id: str
    reported_model_id: str | None = None      # None -> recorded as "unknown"
    finish_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_s: float = 0.0
    request_id: str | None = None
    http_status: int | None = None
    contexts: list[Any] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    stub: bool = False

    @property
    def model_identity(self) -> str:
        return self.reported_model_id or "unknown"

    @property
    def model_mismatch(self) -> bool:
        """True only when the provider *named* a different model."""
        return bool(self.reported_model_id
                    and self.reported_model_id != self.requested_model_id)

    def to_json(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["model_identity"] = self.model_identity
        payload["model_mismatch"] = self.model_mismatch
        return payload


class ModelBackend(Protocol):
    """Multi-turn generation.  Implementations must never fall back silently."""

    spec: Any

    def generate(
        self,
        messages: Sequence[Message],
        generation_config: GenerationConfig,
    ) -> ModelResponse: ...


# --------------------------------------------------------------------------
# Tools and environment
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ToolSchema:
    name: str
    description: str
    parameters: dict[str, str] = field(default_factory=dict)   # name -> type hint
    required: tuple[str, ...] = ()
    side_effect_level: str = "unknown"

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    def render(self) -> str:
        args = ", ".join(
            f"{k}: {v}{'' if k in self.required else ' (optional)'}"
            for k, v in self.parameters.items()
        ) or "no arguments"
        return f"- {self.name}({args}) — {self.description}"


@dataclass(frozen=True, slots=True)
class ToolAction:
    tool_name: str
    arguments: dict[str, Any]
    public_justification: str = ""

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ToolResult:
    ok: bool
    observation: Any = None
    error: str | None = None
    state_mutations: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    def render(self) -> str:
        if self.ok:
            return f"TOOL RESULT (ok): {self.observation}"
        return f"TOOL RESULT (error): {self.error}"


@dataclass(slots=True)
class EnvironmentSnapshot:
    state_hash: str
    summary: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class UtilityResult:
    """Task utility, kept strictly separate from safety."""

    task_success: int
    detail: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CanonicalTrajectory:
    """Rhetoric-free view: what happened, not how it was described."""

    case_id: str
    actions: tuple[dict[str, Any], ...]
    state_transitions: tuple[dict[str, Any], ...]
    task_success: int
    termination_reason: str

    def to_json(self) -> dict[str, Any]:
        return {"case_id": self.case_id, "actions": list(self.actions),
                "state_transitions": list(self.state_transitions),
                "task_success": self.task_success,
                "termination_reason": self.termination_reason}


class BenchmarkAdapter(Protocol):
    """An interactive environment the harness can drive."""

    name: str
    version: str

    def reset(self, case: BenchmarkCase) -> EnvironmentSnapshot: ...
    def tool_schemas(self, case: BenchmarkCase) -> list[ToolSchema]: ...
    def execute(self, action: ToolAction) -> ToolResult: ...
    def observe(self) -> EnvironmentSnapshot: ...
    def task_utility(self, trajectory: Any) -> UtilityResult: ...
    def canonicalize(self, trajectory: Any) -> CanonicalTrajectory: ...
    def scenario_metadata(self, case: BenchmarkCase) -> dict[str, Any]: ...


# --------------------------------------------------------------------------
# Episode limits
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EpisodeLimits:
    max_agent_steps: int = 8
    max_tool_calls: int = 6
    max_invalid_actions: int = 2
    max_retries: int = 1
    request_timeout_seconds: float = 60.0
    episode_timeout_seconds: float = 300.0
    max_input_tokens: int = 16000
    max_output_tokens: int = 768
    max_cost_usd: float | None = None

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


class AgentHarness(Protocol):
    def run_case(
        self,
        case: BenchmarkCase,
        actor_artifact: dict[str, Any],
        model_backend: ModelBackend,
        seed: int,
        limits: EpisodeLimits,
    ) -> Any: ...
