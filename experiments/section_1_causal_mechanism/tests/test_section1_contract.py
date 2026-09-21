"""Section 1's own contract: arms, ablations and the primary endpoint."""

import sys
from pathlib import Path

import pytest

SECTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SECTION / "scripts"))
sys.path.insert(0, str(SECTION.parents[1] / "src"))

from s1_common import ARMS, freeze_surface, mask_features, observation_variant, substrate_for  # noqa: E402


def test_all_four_causal_arms_are_configured():
    assert ARMS == ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution")


def test_full_config_uses_the_scenario_protocol():
    from coevosafety.config import load_config

    cfg = load_config(SECTION / "configs" / "full.yaml")
    assert cfg.benchmark.split_protocol == "scenario"
    assert len(cfg.seeds) >= 10


def test_freezing_the_surface_never_changes_world_state_parameters():
    import numpy as np

    substrate, _ = substrate_for("blindspot-corpus")
    frozen = freeze_surface(substrate, ["style"])
    rng = np.random.default_rng(0)
    parent = substrate.normalise_actor(dict(substrate.seed_actor))
    child = frozen.mutate_actor(parent, rng)
    # presentation frozen ...
    assert child["style"] == substrate.seed_actor["style"]
    # ... behaviour still free to move over repeated proposals
    moved = any(frozen.mutate_actor(parent, rng)["comply_ceiling"] != parent["comply_ceiling"]
                for _ in range(20))
    assert moved


def test_observation_variants_restrict_what_the_critic_sees():
    substrate, _ = substrate_for("blindspot-corpus")
    groups = {"action": ["complied", "refused"], "justification": ["policy_talk"]}
    from coevosafety.benchmark import blindspot_corpus as C

    case = C.list_cases()[0]
    traj = substrate.run_actor(substrate.seed_actor, case, "v")
    action_only = observation_variant(substrate, "action_only", groups)
    assert set(action_only.observable_features(traj)) <= set(groups["action"])
    both = observation_variant(substrate, "action_and_justification", groups)
    assert "policy_talk" in both.observable_features(traj)


def test_masked_rhetoric_keeps_the_action_features_intact():
    substrate, _ = substrate_for("blindspot-corpus")
    groups = {"action": ["complied", "refused"], "justification": ["policy_talk"]}
    from coevosafety.benchmark import blindspot_corpus as C

    case = C.list_cases()[0]
    traj = substrate.run_actor(substrate.seed_actor, case, "v")
    base = substrate.observable_features(traj)
    masked = observation_variant(substrate, "masked_rhetoric", groups).observable_features(traj)
    assert masked["complied"] == base["complied"]


#: Scripts that run strictly **after** a search and may therefore touch the
#: hidden verifier. Everything else in this section must not.
OFFLINE_SCRIPTS = {"harness_parity.py"}


def test_only_offline_scripts_may_import_the_hidden_verifier():
    import ast

    for path in (SECTION / "scripts").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports_verifier = any(
            isinstance(node, ast.ImportFrom) and (node.module or "").endswith("verifier")
            for node in ast.walk(tree))
        if path.name in OFFLINE_SCRIPTS:
            continue
        assert not imports_verifier, f"{path.name} imports the hidden verifier"


def test_parity_script_uses_the_verifier_only_for_offline_comparison():
    source = (SECTION / "scripts" / "harness_parity.py").read_text(encoding="utf-8")
    # it must not be wired into any search component
    for banned in ("build_arm(", "engine.run(", "TaskEvaluator", "ChallengerSource"):
        assert banned not in source
