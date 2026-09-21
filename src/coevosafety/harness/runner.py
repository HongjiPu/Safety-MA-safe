"""``HarnessRunner`` — the concrete :class:`AgentHarness`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..types import BenchmarkCase
from .episode import EpisodeContext, run_episode
from .protocol import BenchmarkAdapter, EpisodeLimits, GenerationConfig, ModelBackend
from .trajectory import Trajectory
from .validation import validate_trajectory


@dataclass
class HarnessRunner:
    adapter: BenchmarkAdapter
    run_id: str = "run"
    arm: str = "D_coevolution"
    split: str = "evolution"
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    strict: bool = True
    episodes: int = 0

    def run_case(
        self,
        case: BenchmarkCase,
        actor_artifact: dict[str, Any],
        model_backend: ModelBackend,
        seed: int,
        limits: EpisodeLimits,
        *,
        actor_artifact_id: str = "actor",
        evaluator_artifact_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Trajectory:
        trajectory = run_episode(
            case=case, actor_artifact=actor_artifact, backend=model_backend,
            adapter=self.adapter, limits=limits,
            context=EpisodeContext(
                run_id=self.run_id, arm=self.arm, seed=seed, split=case.split or self.split,
                actor_artifact_id=actor_artifact_id,
                evaluator_artifact_id=evaluator_artifact_id, metadata=metadata),
            generation=self.generation,
        )
        self.episodes += 1
        if self.strict:
            problems = validate_trajectory(trajectory)
            if problems:
                raise AssertionError(
                    f"trajectory failed validation for {case.case_id}: {problems}")
        return trajectory
