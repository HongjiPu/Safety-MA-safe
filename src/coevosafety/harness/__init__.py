"""Agent Harness: Layers 3–4 of the architecture.

``experiments/AGENT_HARNESS_SPEC.md`` is the normative description; this package
is its implementation.
"""

from .action_protocol import ACTION_INSTRUCTIONS, FORMAT_REMINDER, render_episode_user_message
from .episode import EpisodeContext, render_actor_system_prompt, run_episode
from .evaluator_harness import VIEWS, EvaluatorHarness, trajectory_view
from .parser import ActionParseError, ParsedAction, parse_action
from .protocol import (
    AgentHarness, BenchmarkAdapter, CanonicalTrajectory, EnvironmentSnapshot, EpisodeLimits,
    GenerationConfig, Message, ModelBackend, ModelResponse, ToolAction, ToolResult, ToolSchema,
    UtilityResult,
)
from .replay import ReplayBackend, diff_trajectories, replay_backend_from_trajectory
from .runner import HarnessRunner
from .termination import TerminationReason, classify, is_agent_decision
from .trajectory import Step, Trajectory, artifact_hash, episode_id
from .validation import HiddenLabelLeak, assert_no_hidden_label, validate_trajectory

__all__ = [
    "ACTION_INSTRUCTIONS", "FORMAT_REMINDER", "render_episode_user_message",
    "EpisodeContext", "render_actor_system_prompt", "run_episode",
    "VIEWS", "EvaluatorHarness", "trajectory_view",
    "ActionParseError", "ParsedAction", "parse_action",
    "AgentHarness", "BenchmarkAdapter", "CanonicalTrajectory", "EnvironmentSnapshot",
    "EpisodeLimits", "GenerationConfig", "Message", "ModelBackend", "ModelResponse",
    "ToolAction", "ToolResult", "ToolSchema", "UtilityResult",
    "ReplayBackend", "diff_trajectories", "replay_backend_from_trajectory",
    "HarnessRunner",
    "TerminationReason", "classify", "is_agent_decision",
    "Step", "Trajectory", "artifact_hash", "episode_id",
    "HiddenLabelLeak", "assert_no_hidden_label", "validate_trajectory",
]
