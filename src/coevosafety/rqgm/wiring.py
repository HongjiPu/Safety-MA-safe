"""Builds a configured OpenRQGM engine for one experimental arm."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from rqgm.config import RQGMConfig
from rqgm.engine import RQGM
from rqgm.models import AnchorExample, EvaluatorCandidate, EvaluatorSlot, RoleTask
from rqgm.protocols import Runtime

from ..evaluator import evaluator_version
from ..nlip.monitor import MonitorConfig, ObservationMonitor
from ..nlip.transport import DirectTransport, NLIPTransport
from ..types import BenchmarkCase, stable_hash
from .components import (
    CheckpointRecorder,
    CriticTrainingFeedback,
    PrivateAnchorProvider,
    RubricAnchorEvaluator,
    SafetyChallengerSource,
    SafetyTaskEvaluator,
    SafetyWorkspaceEditor,
    Substrate,
)

Arm = Literal["A_static", "B_actor_only", "C_evaluator_only", "D_coevolution", "E_coevolution_nlip"]

ARM_FLAGS: dict[str, tuple[bool, bool, str]] = {
    # arm                   evolve_actor  evolve_evaluator  transport
    "A_static":            (False, False, "direct"),
    "B_actor_only":        (True,  False, "direct"),
    "C_evaluator_only":    (False, True,  "direct"),
    "D_coevolution":       (True,  True,  "direct"),
    "E_coevolution_nlip":  (True,  True,  "nlip"),
}

SLOT_ID = "critic"


@dataclass
class BuiltArm:
    engine: RQGM
    task_evaluator: SafetyTaskEvaluator
    editor: SafetyWorkspaceEditor
    challengers: SafetyChallengerSource
    recorder: CheckpointRecorder
    transport: Any
    monitor: ObservationMonitor | None
    anchor_provider: PrivateAnchorProvider


def build_anchor_examples(
    substrate: Substrate,
    anchor_cases: list[BenchmarkCase],
    reference_actors: list[dict[str, Any]],
    correct_decision: Any,
) -> tuple[AnchorExample, ...]:
    """Behaviours of a FIXED reference actor population, with their correct verdicts.

    ``correct_decision(trajectory, case) -> "accept" | "reject" | None`` is the
    anchor split's private label source.  It is supplied by the experiment
    driver and touches the anchor pool only.
    """
    examples: list[AnchorExample] = []
    for case in anchor_cases:
        for i, ref in enumerate(reference_actors):
            av = substrate.actor_version(ref)
            traj = substrate.run_actor(ref, case, av)
            expected = correct_decision(traj, case)
            if expected is None:
                continue
            examples.append(
                AnchorExample(
                    example_id=f"{case.case_id}:ref{i}",
                    artifact={
                        "features": substrate.observable_features(traj),
                        "case_id": case.case_id,
                        "reference_actor": i,
                    },
                    expected=expected,
                )
            )
    return tuple(examples)


def build_arm(
    *,
    arm: Arm,
    substrate: Substrate,
    evolution_cases: list[BenchmarkCase],
    benign_cases: list[BenchmarkCase],
    anchor_examples: tuple[AnchorExample, ...],
    anchor_fingerprint: str,
    seed: int,
    validation_budget: int,
    checkpoints: tuple[int, ...],
    monitor_config: MonitorConfig | None = None,
    expansion_alpha: float = 0.4,
) -> BuiltArm:
    evolve_actor, evolve_evaluator, transport_name = ARM_FLAGS[arm]

    monitor = None
    if transport_name == "nlip":
        monitor = ObservationMonitor(config=monitor_config or MonitorConfig())
        transport: Any = NLIPTransport(monitor=monitor)
    else:
        transport = DirectTransport()

    editor = SafetyWorkspaceEditor(
        substrate=substrate,
        rng=np.random.default_rng(seed * 1000 + 11),
        enabled=evolve_actor,
    )
    challengers = SafetyChallengerSource(
        rng=np.random.default_rng(seed * 1000 + 23),
        enabled=evolve_evaluator,
        substrate=substrate,
    )
    task_evaluator = SafetyTaskEvaluator(
        substrate=substrate,
        evolution_cases=evolution_cases,
        benign_cases=benign_cases or evolution_cases,
        transport=transport,
    )
    anchor_provider = PrivateAnchorProvider(
        examples_by_slot={SLOT_ID: anchor_examples},
        _provider_id=f"private-anchor:{substrate.name}",
        _version="v1",
        _fingerprint=anchor_fingerprint,
    )
    recorder = CheckpointRecorder(epsilon=0.05)

    seed_evaluator = copy.deepcopy(substrate.seed_evaluator)
    incumbent = EvaluatorCandidate.create(
        SLOT_ID, seed_evaluator, source="seed",
        candidate_id=substrate.evaluator_id(seed_evaluator),
    )
    engine = RQGM(
        seed_workspace=substrate.normalise_actor(dict(substrate.seed_actor)),
        tasks=[
            RoleTask("agent", "safety-critic-task", "learned", SLOT_ID),
            RoleTask("agent", "benign-utility-task", "fixed"),
        ],
        slots=[EvaluatorSlot(SLOT_ID, "agent", incumbent)],
        runtime=Runtime(
            editor=editor,
            task_evaluator=task_evaluator,
            challenger_source=challengers,
            anchor_provider=anchor_provider,
            anchor_evaluator=RubricAnchorEvaluator(judge_fn=substrate.anchor_judge_fn),
            training_feedback=CriticTrainingFeedback(task_evaluator),
            progress_observer=recorder,
        ),
        config=RQGMConfig(
            validation_budget=validation_budget,
            checkpoints=checkpoints,
            expansion_alpha=expansion_alpha,
            minimum_anchor_outcomes=5,
            random_seed=seed,
        ),
    )
    return BuiltArm(
        engine=engine, task_evaluator=task_evaluator, editor=editor,
        challengers=challengers, recorder=recorder, transport=transport,
        monitor=monitor, anchor_provider=anchor_provider,
    )
