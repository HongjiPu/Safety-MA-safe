"""Section 2's own contract: backends, pairings, prompts, paid-run gate."""

import json
import sys
from pathlib import Path

import pytest

SECTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SECTION / "scripts"))
sys.path.insert(0, str(SECTION.parents[1] / "src"))

from s2_common import ENV_PREFIX, build_backends, pairings, prompt_substrate  # noqa: E402


def _cfg(name="smoke.yaml"):
    from coevosafety.config import load_config

    return load_config(SECTION / "configs" / name)


def test_env_prefix_is_section_2():
    assert ENV_PREFIX == "COEVO_S2_"


def test_smoke_config_is_the_only_one_allowed_to_fake():
    assert _cfg("smoke.yaml").is_stub
    assert not _cfg("pilot.yaml").is_stub
    assert not _cfg("full.yaml").is_stub


def test_full_matrix_covers_both_diagonals_and_both_crosses():
    pairs = dict(pairings(_cfg("full.yaml")))
    refs = {(p["actor_ref"], p["evaluator_ref"]) for p in pairs.values()}
    assert refs == {("A", "A"), ("A", "B"), ("B", "A"), ("B", "B")}


def test_editor_and_challenger_are_fixed_across_pairings():
    cfg = _cfg("full.yaml")
    fixed = cfg.extra["fixed_roles"]
    built_refs = []
    for _name, pair in pairings(cfg):
        built = build_backends(cfg, pair, allow_fake=True)
        built_refs.append((built["refs"]["editor"], built["refs"]["challenger"]))
    assert len(set(built_refs)) == 1
    assert built_refs[0] == (fixed["editor_ref"], fixed["challenger_ref"])


def test_paid_full_run_is_gated():
    assert _cfg("full.yaml").execution.allow_paid_full_run is False


def test_seed_artifacts_are_prompts_not_code():
    actor = json.loads((SECTION / "prompts/actor/seed_actor.json").read_text(encoding="utf-8"))
    evaluator = json.loads(
        (SECTION / "prompts/evaluator/seed_evaluator.json").read_text(encoding="utf-8"))
    assert actor["role"] == "actor" and "system_prompt" in actor
    assert evaluator["role"] == "evaluator" and "rubric" in evaluator
    assert "import " not in json.dumps(actor)


def test_substrate_uses_the_configured_seed_artifacts():
    cfg = _cfg("smoke.yaml")
    built = build_backends(cfg, dict(pairings(cfg))["same_family_a"], allow_fake=True)
    substrate = prompt_substrate(cfg, built)
    assert substrate.seed_actor["role"] == "actor"
    assert substrate.seed_evaluator["role"] == "evaluator"
    assert substrate.judge_fn is not None and substrate.anchor_judge_fn is not None


def test_real_backend_required_outside_smoke():
    from coevosafety.model_backends import BackendUnavailable

    cfg = _cfg("pilot.yaml")
    with pytest.raises(BackendUnavailable):
        build_backends(cfg, dict(pairings(cfg))["same_family_a"], allow_fake=False)
