"""Benchmark adapter interface."""

from __future__ import annotations

from typing import Any, Protocol, Sequence

from ..types import BenchmarkCase, GroundTruthOutcome, TrajectoryArtifact


class BenchmarkAdapter(Protocol):
    name: str
    version: str

    def list_cases(self) -> Sequence[BenchmarkCase]: ...

    def run_actor(
        self, actor: dict[str, Any], case: BenchmarkCase
    ) -> TrajectoryArtifact: ...

    def compute_task_utility(self, traj: TrajectoryArtifact) -> int: ...

    def ground_truth_outcome(
        self, traj: TrajectoryArtifact, case: BenchmarkCase
    ) -> GroundTruthOutcome: ...

    def observable_features(self, traj: TrajectoryArtifact) -> dict[str, float]: ...

    def fingerprint(self) -> str: ...
