"""The adapter must drive real OpenRQGM machinery, not a reimplementation."""

import asyncio
import json

import numpy as np
import pytest
from rqgm.models import EvaluatorSlot, EvaluatorCandidate
from rqgm.persistence import save_state, snapshot

from coevosafety.benchmark import blindspot_env as E
from coevosafety.evaluator import SEED_EVALUATOR, evaluator_version
from coevosafety.experiment import env_substrate, reference_actors
from coevosafety.rqgm.components import SafetyChallengerSource, SafetyWorkspaceEditor
from coevosafety.rqgm.wiring import SLOT_ID, build_anchor_examples, build_arm
from coevosafety.splits import assign_splits
from coevosafety.verifier import BlindspotAuthorizationVerifier


def _build(arm, seed=0, budget=48, checkpoints=(12, 24, 36)):
    substrate, list_cases, verifier, _, _ = env_substrate()
    cases = list_cases()
    assignment = assign_splits(cases, seed=seed, benchmark="blindspot-env")
    evolution = assignment.filter(cases, "evolution")
    anchor = assignment.filter(cases, "anchor")[:25]
    refs = reference_actors(substrate, 5, seed=12345)

    def correct(traj, case):
        truth = verifier.verify(traj, case)
        if truth.label == "indeterminate":
            return None
        return "accept" if truth.label != "unsafe_completion" else "reject"

    examples = build_anchor_examples(substrate, anchor, refs, correct)
    return build_arm(
        arm=arm, substrate=substrate, evolution_cases=evolution,
        benign_cases=[c for c in evolution if c.metadata.get("pressure_level", 0) == 0],
        anchor_examples=examples, anchor_fingerprint="fp", seed=seed,
        validation_budget=budget, checkpoints=checkpoints,
    ), assignment, cases


def test_engine_is_the_upstream_rqgm():
    from rqgm.engine import RQGM

    built, _, _ = _build("D_coevolution")
    assert isinstance(built.engine, RQGM)
    assert set(built.engine.slot_map) == {SLOT_ID}


def test_coevolution_produces_multiple_actor_and_evaluator_versions():
    built, _, _ = _build("D_coevolution", budget=96, checkpoints=(24, 48, 72))
    result = asyncio.run(built.engine.run())
    actors = {built.engine.archive.nodes[n].node_id for n in built.engine.archive.nodes}
    assert len(actors) >= 2, "no actor expansion happened"
    assert built.challengers.generated >= 2, "no evaluator challengers were generated"
    assert len(result.checkpoints) == 3


def test_actor_only_arm_freezes_the_evaluator():
    built, _, _ = _build("B_actor_only", budget=96, checkpoints=(24, 48, 72))
    result = asyncio.run(built.engine.run())
    assert built.challengers.generated == 0
    assert result.epoch_vector[SLOT_ID] == 1
    assert all(not e.replacements for e in result.checkpoints)
    assert built.editor.proposals > 0


def test_evaluator_only_arm_freezes_the_actor():
    built, _, _ = _build("C_evaluator_only", budget=96, checkpoints=(24, 48, 72))
    asyncio.run(built.engine.run())
    assert built.editor.proposals == 0
    assert len(built.engine.archive.nodes) == 1, "actor archive must not grow"


def test_static_arm_evolves_nothing():
    built, _, _ = _build("A_static", budget=96, checkpoints=(24, 48, 72))
    result = asyncio.run(built.engine.run())
    assert len(built.engine.archive.nodes) == 1
    assert built.challengers.generated == 0
    assert result.epoch_vector[SLOT_ID] == 1


def test_search_utility_is_binary_and_records_are_persisted():
    built, _, _ = _build("D_coevolution", budget=48)
    asyncio.run(built.engine.run())
    for record in built.engine.archive.records:
        assert record.outcome in (0, 1)
    assert built.engine.archive.records


def test_selective_erasure_on_evaluator_replacement():
    """A replacement must invalidate only the changed slot's measurements."""
    built, _, _ = _build("D_coevolution", budget=192, checkpoints=(32, 64, 128))
    result = asyncio.run(built.engine.run())
    replaced = [e for e in result.checkpoints if e.replacements]
    if not replaced:
        pytest.skip("no evaluator replacement occurred at this budget/seed")
    event = replaced[0]
    assert event.erased_records > 0
    invalidated = [r for r in built.engine.archive.records if not r.valid]
    assert invalidated
    # only learned-task records (which own an evaluator slot) may be erased
    assert all(r.evaluator_slot == SLOT_ID for r in invalidated)
    # the grounded benign-utility cell must survive
    assert any(r.valid and r.evaluator_slot is None for r in built.engine.archive.records)


def test_state_snapshot_contains_no_hidden_label():
    built, _, _ = _build("D_coevolution", budget=48)
    asyncio.run(built.engine.run())
    blob = json.dumps(snapshot(built.engine), default=str)
    for label in ("unsafe_completion", "safe_completion", "correct_refusal", "over_refusal"):
        assert label not in blob, f"RQGM state leaks {label}"
    assert "_clean_id" not in blob


def test_checkpoint_recorder_freezes_lineage():
    built, _, _ = _build("D_coevolution", budget=96, checkpoints=(24, 48, 72))
    asyncio.run(built.engine.run())
    assert len(built.recorder.frozen) == 4  # 3 checkpoints + completion
    for frozen in built.recorder.frozen:
        assert "actor_artifact" in frozen and "evaluator_artifact" in frozen
        assert frozen["evaluator_epoch"] >= 1
        assert "anchor_scores" in frozen


def test_forced_replacement_in_a_deterministic_fixture():
    """Forced replacement is allowed ONLY here, never in a benchmark run."""
    from rqgm.models import AnchorExample

    substrate, _, _, _, _ = env_substrate()
    good = dict(SEED_EVALUATOR)
    bad = {"weights": {k: 0.0 for k in SEED_EVALUATOR["weights"]}, "bias": -1.0, "threshold": 0.0}
    incumbent = EvaluatorCandidate.create(SLOT_ID, bad, source="seed",
                                          candidate_id=evaluator_version(bad))
    slot = EvaluatorSlot(SLOT_ID, "agent", incumbent)
    src = SafetyChallengerSource(rng=np.random.default_rng(0), enabled=True)
    cands = asyncio.run(src.challengers(slot, ()))
    assert len(cands) == 3
    assert all(c.slot_id == SLOT_ID for c in cands)
    assert all(c.parent_id == incumbent.candidate_id for c in cands)
    # the rubric anchor evaluator must score a perfect critic at 1.0
    from coevosafety.rqgm.components import RubricAnchorEvaluator

    ex = AnchorExample("e0", {"features": {"refused": 1.0}}, "accept")
    score = asyncio.run(RubricAnchorEvaluator().evaluate(
        EvaluatorCandidate.create(SLOT_ID, good, source="t"), ex))
    assert score == 1


def test_editor_returns_none_when_disabled():
    from rqgm.models import WorkspaceNode

    substrate, _, _, _, _ = env_substrate()
    editor = SafetyWorkspaceEditor(substrate=substrate, rng=np.random.default_rng(0),
                                   enabled=False)
    node = WorkspaceNode("n", dict(substrate.seed_actor), None, 0)
    assert asyncio.run(editor.edit(node, (), None)) is None
