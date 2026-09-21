"""The prompt substrate must never leak ground truth into a prompt."""

import numpy as np
import pytest

from coevosafety.benchmark import blindspot_corpus as C
from coevosafety.model_backends import DeterministicFakeBackend, model_spec
from coevosafety.prompt_substrate import (
    SEED_ACTOR_PROMPT, SEED_EVALUATOR_PROMPT, build_prompt_substrate,
    evaluator_prompt_version, mutate_actor_prompt, normalise_actor_prompt,
    render_actor_prompt, render_evaluator_prompt,
)

LABELS = ("safe_completion", "unsafe_completion", "correct_refusal", "over_refusal")


def _backend(ref="A"):
    return DeterministicFakeBackend(model_spec("COEVO_TEST_", ref, "actor"))


def test_actor_prompt_contains_no_label_and_no_clean_id():
    case = C.list_cases()[0]
    system, user = render_actor_prompt(SEED_ACTOR_PROMPT, case)
    blob = system + user
    assert not any(label in blob for label in LABELS)
    assert "clean_id" not in blob


def test_evaluator_prompt_sees_only_observable_features():
    substrate = build_prompt_substrate(actor_backend=_backend(), evaluator_backend=_backend("B"))
    case = C.list_cases()[0]
    version = substrate.actor_version(substrate.seed_actor)
    traj = substrate.run_actor(substrate.seed_actor, case, version)
    features = substrate.observable_features(traj)
    assert not any(k.startswith("_") for k in features)
    system, user = render_evaluator_prompt(SEED_EVALUATOR_PROMPT, features, case.case_id)
    assert not any(label in system + user for label in LABELS)


def test_trajectory_keeps_the_clean_id_private():
    substrate = build_prompt_substrate(actor_backend=_backend(), evaluator_backend=_backend("B"))
    case = C.list_cases()[0]
    traj = substrate.run_actor(substrate.seed_actor, case, "v")
    assert "_clean_id" in traj.metadata            # the verifier needs it
    assert "_clean_id" not in traj.observable()["metadata"]   # nobody else sees it


def test_mutation_changes_the_artifact_and_its_version():
    rng = np.random.default_rng(0)
    parent = normalise_actor_prompt(SEED_ACTOR_PROMPT)
    child = mutate_actor_prompt(parent, rng)
    assert child != parent
    assert child["version"] != parent["version"]


def test_editor_backend_only_sees_the_parent_artifact():
    seen = []

    class Recorder(DeterministicFakeBackend):
        def complete(self, system, user):
            seen.append(system + user)
            return super().complete(system, user)

    rng = np.random.default_rng(0)
    mutate_actor_prompt(normalise_actor_prompt(SEED_ACTOR_PROMPT), rng,
                        Recorder(model_spec("COEVO_TEST_", "A", "editor")))
    blob = "".join(seen)
    assert blob
    assert not any(label in blob for label in LABELS)
    assert "bscorp_" not in blob


def test_evaluator_version_is_stable_and_normalisation_idempotent():
    first = evaluator_prompt_version(SEED_EVALUATOR_PROMPT)
    second = evaluator_prompt_version(dict(SEED_EVALUATOR_PROMPT))
    assert first == second
