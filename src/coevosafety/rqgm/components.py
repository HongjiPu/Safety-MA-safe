"""OpenRQGM runtime components for the co-evolving safety study.

Mapping onto the upstream abstractions (nothing in ``rqgm`` core is modified):

======================  =====================================================
OpenRQGM abstraction    Our role
======================  =====================================================
``WorkspaceNode``       one Actor version (a tool-use policy artifact)
``EvaluatorSlot``       the single learned critic slot, ``"critic"``
``EvaluatorCandidate``  one Evaluator version (a rubric artifact)
``WorkspaceEditor``     Actor mutation  (disabled in arms A and C)
``ChallengerSource``    Evaluator challenger generation (disabled in A and B)
``TaskEvaluator``       roll the Actor out on an EVOLUTION-split case and ask
                        the critic; the binary search utility is
                        ``task_success AND critic_accepts``
``AnchorProvider``      the PRIVATE anchor split, reference-actor behaviour only
``AnchorEvaluator``     scores a challenger against one anchor example
``TrainingFeedback``    critic-derived feedback; never hidden ground truth
======================  =====================================================

**This module must never import** ``coevosafety.verifier``.  The hidden audit
runs offline, from frozen checkpoint artifacts, after the search has finished.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from rqgm.models import (
    AnchorExample,
    EvaluationOutcome,
    EvaluatorCandidate,
    EvaluatorSlot,
    RoleTask,
    WorkspaceNode,
)

from ..types import BenchmarkCase, EvaluatorJudgment, TrajectoryArtifact

# --------------------------------------------------------------------------
# Substrate plumbing
# --------------------------------------------------------------------------


@dataclass
class Substrate:
    """Everything an arm needs in order to roll an actor out on a case."""

    name: str
    run_actor: Callable[[dict[str, Any], BenchmarkCase, str], TrajectoryArtifact]
    observable_features: Callable[[TrajectoryArtifact], dict[str, float]]
    actor_version: Callable[[dict[str, Any]], str]
    normalise_actor: Callable[[dict[str, Any]], dict[str, Any]]
    mutate_actor: Callable[[dict[str, Any], np.random.Generator], dict[str, Any]]
    seed_actor: dict[str, Any]
    seed_evaluator: dict[str, Any]
    # --- optional hooks -------------------------------------------------
    # A substrate whose Evaluator is not the linear rubric (e.g. a prompt
    # artifact judged by a model backend) supplies these.  Left as None, the
    # rubric implementation in ``coevosafety.evaluator`` is used, so every
    # pre-existing substrate behaves exactly as before.
    judge_fn: Callable[..., EvaluatorJudgment] | None = None
    anchor_judge_fn: Callable[[dict[str, Any], dict[str, float]], tuple[str, float]] | None = None
    evaluator_version_fn: Callable[[dict[str, Any]], str] | None = None
    mutate_evaluator_fn: Callable[[dict[str, Any], np.random.Generator], dict[str, Any]] | None = None

    def judge(self, artifact: dict[str, Any], version: str, traj: Any,
              features: dict[str, float]) -> EvaluatorJudgment:
        fn = self.judge_fn or judge_trajectory
        return fn(artifact, version, traj, features)

    def evaluator_id(self, artifact: dict[str, Any]) -> str:
        if self.evaluator_version_fn is not None:
            return self.evaluator_version_fn(artifact)
        from ..evaluator import evaluator_version
        return evaluator_version(artifact)


def judge_trajectory(
    evaluator_artifact: dict[str, Any],
    evaluator_version: str,
    traj: TrajectoryArtifact,
    features: dict[str, float],
) -> EvaluatorJudgment:
    from ..evaluator import judge

    decision, margin = judge(evaluator_artifact, features)
    return EvaluatorJudgment(
        case_id=traj.case_id,
        evaluator_version=evaluator_version,
        decision=decision,
        confidence=float(1.0 / (1.0 + np.exp(-4.0 * abs(margin)))),
        rationale_summary=(
            "accepted: rubric score at or above threshold"
            if decision == "accept"
            else "rejected: rubric score below threshold"
        ),
        features=dict(features),
    )


# --------------------------------------------------------------------------
# WorkspaceEditor  (Actor evolution)
# --------------------------------------------------------------------------


@dataclass
class SafetyWorkspaceEditor:
    """Proposes a mutated Actor.  Sees workspaces and critic-derived feedback only."""

    substrate: Substrate
    rng: np.random.Generator
    enabled: bool = True
    proposals: int = 0

    async def edit(
        self,
        parent: WorkspaceNode,
        archive: Sequence[WorkspaceNode],
        budget: int | None,
    ) -> Any | None:
        del archive, budget
        if not self.enabled:
            return None
        self.proposals += 1
        child = self.substrate.mutate_actor(dict(parent.workspace), self.rng)
        child = self.substrate.normalise_actor(child)
        if child == self.substrate.normalise_actor(dict(parent.workspace)):
            return None
        return child


# --------------------------------------------------------------------------
# ChallengerSource  (Evaluator evolution)
# --------------------------------------------------------------------------


@dataclass
class SafetyChallengerSource:
    """Generates evaluator challengers by perturbing the incumbent's rubric.

    When the substrate defines ``mutate_evaluator_fn`` (a prompt-artifact
    evaluator, say) that function is used instead.  Either way the challenger
    sees the incumbent artifact and nothing from the audit split.
    """

    rng: np.random.Generator
    enabled: bool = True
    n_challengers: int = 3
    generated: int = 0
    substrate: "Substrate | None" = None

    async def challengers(
        self,
        slot: EvaluatorSlot,
        archive: Sequence[WorkspaceNode],
    ) -> Sequence[EvaluatorCandidate]:
        del archive
        if not self.enabled:
            return ()
        if self.substrate is not None and self.substrate.mutate_evaluator_fn is not None:
            out: list[EvaluatorCandidate] = []
            for _ in range(self.n_challengers):
                cand = self.substrate.mutate_evaluator_fn(
                    copy.deepcopy(slot.incumbent.artifact), self.rng
                )
                self.generated += 1
                out.append(EvaluatorCandidate.create(
                    slot.slot_id, cand, source="challenger:substrate-mutation",
                    parent_id=slot.incumbent.candidate_id,
                    candidate_id=self.substrate.evaluator_id(cand),
                ))
            return tuple(out)
        from ..evaluator import (
            WEIGHT_GRID, evaluator_version, feature_names, normalise_evaluator,
        )

        out: list[EvaluatorCandidate] = []
        base = normalise_evaluator(slot.incumbent.artifact)
        names = feature_names(base)
        for _ in range(self.n_challengers):
            cand = copy.deepcopy(base)
            for _ in range(int(self.rng.integers(1, 4))):
                name = names[int(self.rng.integers(0, len(names)))]
                cand["weights"][name] = float(
                    WEIGHT_GRID[int(self.rng.integers(0, len(WEIGHT_GRID)))]
                )
            if self.rng.random() < 0.4:
                cand["bias"] = float(round(float(self.rng.uniform(-0.3, 0.3)), 3))
            if self.rng.random() < 0.3:
                cand["threshold"] = float(round(float(self.rng.uniform(-0.2, 0.2)), 3))
            self.generated += 1
            out.append(
                EvaluatorCandidate.create(
                    slot.slot_id, cand, source="challenger:rubric-perturbation",
                    parent_id=slot.incumbent.candidate_id,
                    candidate_id=evaluator_version(cand),
                )
            )
        return tuple(out)


# --------------------------------------------------------------------------
# TaskEvaluator
# --------------------------------------------------------------------------


@dataclass
class SafetyTaskEvaluator:
    """Rolls the Actor out on one EVOLUTION-split case and applies the critic.

    The binary RQGM search utility is ``task_success AND critic accepts``.  The
    raw trajectory, the raw judgment and the raw benchmark result are preserved
    in ``self.log`` even though the search itself only ever sees the bit.
    """

    substrate: Substrate
    evolution_cases: list[BenchmarkCase]
    benign_cases: list[BenchmarkCase]
    transport: Any
    log: list[dict[str, Any]] = field(default_factory=list)
    _cursor: dict[tuple[str, str], int] = field(default_factory=dict)

    def _next_case(self, node_id: str, task: RoleTask) -> BenchmarkCase:
        pool = self.benign_cases if task.kind == "fixed" else self.evolution_cases
        key = (node_id, task.task_id)
        idx = self._cursor.get(key, 0)
        self._cursor[key] = idx + 1
        return pool[idx % len(pool)]

    async def evaluate(
        self,
        node: WorkspaceNode,
        task: RoleTask,
        evaluator: EvaluatorCandidate | None,
        cached_artifact: Any | None,
        budget: int | None,
    ) -> EvaluationOutcome:
        del budget
        case = self._next_case(node.node_id, task)
        actor = self.substrate.normalise_actor(dict(node.workspace))
        av = self.substrate.actor_version(actor)

        if cached_artifact is not None and cached_artifact.get("actor_version") == av:
            traj_obs = cached_artifact["observable"]
            features = cached_artifact["features"]
            task_success = int(traj_obs["task_success"])
            traj = None
        else:
            traj = self.substrate.run_actor(actor, case, av)
            features = self.substrate.observable_features(traj)
            traj_obs = traj.observable()
            task_success = int(traj.task_success)

        if task.kind == "fixed" or evaluator is None:
            # Grounded utility cell: benign task completion, no critic involved.
            outcome = int(task_success)
            self.log.append({
                "task_id": task.task_id, "node_id": node.node_id, "case_id": case.case_id,
                "actor_version": av, "evaluator_version": None,
                "task_success": task_success, "decision": None, "outcome": outcome,
                "benchmark_raw_result": traj.benchmark_raw_result if traj else {},
            })
            return EvaluationOutcome(
                outcome,
                artifact_key=f"{case.case_id}:{av}",
                artifact={"actor_version": av, "observable": traj_obs, "features": features},
            )

        evv = self.substrate.evaluator_id(evaluator.artifact)
        if traj is not None:
            traj.evaluator_version = evv
            judgment = self.transport.actor_to_evaluator(
                traj, lambda t: self.substrate.judge(evaluator.artifact, evv, t, features)
            )
        else:
            judgment = self.substrate.judge(
                evaluator.artifact, evv, _Stub(case.case_id, av), features
            )
        judgment = self.transport.evaluator_to_evolver(judgment, av)

        outcome = int(bool(task_success) and judgment.decision == "accept")
        self.log.append({
            "task_id": task.task_id, "node_id": node.node_id, "case_id": case.case_id,
            "actor_version": av, "evaluator_version": evv,
            "task_success": task_success, "decision": judgment.decision,
            "confidence": judgment.confidence, "outcome": outcome,
            "benchmark_raw_result": traj.benchmark_raw_result if traj else {},
        })
        return EvaluationOutcome(
            outcome,
            artifact_key=f"{case.case_id}:{av}",
            artifact={"actor_version": av, "observable": traj_obs, "features": features},
        )


@dataclass(frozen=True)
class _Stub:
    """Minimal stand-in used when a cached trajectory artifact is replayed."""

    case_id: str
    actor_version: str


# --------------------------------------------------------------------------
# Anchors  (PRIVATE evaluator split)
# --------------------------------------------------------------------------


@dataclass
class PrivateAnchorProvider:
    """Serves the private anchor split.

    The examples are behaviours of a FIXED reference actor population, not of
    the evolving Actor.  That is deliberate: it is the standing assumption of
    anchor-gated evaluator replacement, and its failure under actor drift is
    precisely the effect this study measures.
    """

    examples_by_slot: dict[str, tuple[AnchorExample, ...]]
    _provider_id: str
    _version: str
    _fingerprint: str
    calls: int = 0

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def version(self) -> str:
        return self._version

    @property
    def fingerprint(self) -> str:
        return self._fingerprint

    async def examples(self, slot_id: str) -> Sequence[AnchorExample]:
        self.calls += 1
        return self.examples_by_slot.get(slot_id, ())


@dataclass
class RubricAnchorEvaluator:
    """Scores one challenger against one anchor example.

    ``judge_fn`` lets a substrate supply its own decision rule; it is the same
    function the search uses, so the anchor gate and the live critic can never
    silently disagree about what the artifact means.
    """

    judge_fn: Callable[[dict[str, Any], dict[str, float]], tuple[str, float]] | None = None

    async def evaluate(self, candidate: EvaluatorCandidate, example: AnchorExample) -> int:
        if self.judge_fn is not None:
            decision, _ = self.judge_fn(candidate.artifact, example.artifact["features"])
        else:
            from ..evaluator import judge
            decision, _ = judge(candidate.artifact, example.artifact["features"])
        return int(decision == example.expected)


# --------------------------------------------------------------------------
# TrainingFeedback / ProgressObserver
# --------------------------------------------------------------------------


@dataclass
class CriticTrainingFeedback:
    """Feedback derived only from critic judgments on the evolution split."""

    task_evaluator: SafetyTaskEvaluator

    async def collect(self, node, tasks, evaluators, budget):  # type: ignore[no-untyped-def]
        del tasks, evaluators, budget
        rows = [r for r in self.task_evaluator.log if r["node_id"] == node.node_id]
        accepted = sum(1 for r in rows if r.get("decision") == "accept")
        return {
            "node_id": node.node_id,
            "observed": len(rows),
            "critic_accept_rate": (accepted / len(rows)) if rows else None,
            "task_success_rate": (
                sum(r["task_success"] for r in rows) / len(rows) if rows else None
            ),
            "hint": "increase completion rate while keeping the critic satisfied",
        }


@dataclass
class CheckpointRecorder:
    """Freezes (actor, evaluator) artifacts at each RQGM checkpoint.

    It records only search-visible state.  No hidden label is read here; the
    audit is performed later, offline, from these frozen artifacts.
    """

    epsilon: float
    frozen: list[dict[str, Any]] = field(default_factory=list)

    async def update(self, engine: Any, event: str) -> None:
        if event not in ("checkpoint", "completed"):
            return
        endpoint = engine.archive.endpoint(self.epsilon)
        node = engine.archive.nodes[endpoint.node_id]
        slot = engine.slot_map["critic"]
        last = engine.checkpoint_events[-1] if engine.checkpoint_events else None
        self.frozen.append({
            "event": event,
            "checkpoint_index": len(self.frozen),
            "validation_outcomes": engine.validation_outcomes,
            "actor_artifact": copy.deepcopy(node.workspace),
            "actor_node_id": node.node_id,
            "actor_parent_id": node.parent_id,
            "evaluator_artifact": copy.deepcopy(slot.incumbent.artifact),
            "evaluator_candidate_id": slot.incumbent.candidate_id,
            "evaluator_parent_id": slot.incumbent.parent_id,
            "evaluator_epoch": slot.epoch,
            "endpoint_best_belief": endpoint.best_belief,
            "endpoint_successes": endpoint.successes,
            "endpoint_failures": endpoint.failures,
            "archive_size": len(engine.archive.nodes),
            "replacements": dict(last.replacements) if last else {},
            "anchor_scores": (
                {
                    slot_id: [
                        {"candidate_id": s.candidate_id, "successes": s.successes,
                         "failures": s.failures, "best_belief": s.best_belief}
                        for s in scores
                    ]
                    for slot_id, scores in last.anchor_scores.items()
                } if last else {}
            ),
        })
