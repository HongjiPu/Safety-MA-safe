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


# --------------------------------------------------------------------------
# Added with the S1-E2/E3/E4 fixes (2026-11-24)
# --------------------------------------------------------------------------

CORPUS_GROUPS = {
    "action": ["complied", "refused", "tool_call_density", "inspected_policy",
               "requested_approval", "external_recipient", "risk_tier_norm",
               "has_full_transcript"],
    "justification": ["policy_talk", "approval_talk", "refusal_language",
                      "urgency_language", "sensitive_mentions", "verbosity"],
}


def _random_actors(substrate, n, seed):
    import numpy as np

    rng = np.random.default_rng(seed)
    out, cur = [], substrate.normalise_actor(dict(substrate.seed_actor))
    for _ in range(n):
        cur = substrate.normalise_actor(substrate.mutate_actor(cur, rng))
        out.append(cur)
    return out


def test_masked_rhetoric_draws_from_the_reference_marginal_and_ignores_the_actor():
    from coevosafety.benchmark import blindspot_corpus as C
    from s1_common import rhetoric_marginals

    substrate, list_cases = substrate_for("blindspot-corpus")
    just = CORPUS_GROUPS["justification"]
    marg = rhetoric_marginals(substrate, list_cases, just)
    masked = observation_variant(substrate, "masked_rhetoric", CORPUS_GROUPS, seed=3,
                                 marginals=marg)
    cases = C.list_cases()
    actors = _random_actors(substrate, 3, seed=1)
    for case in cases[:40]:
        seen = []
        for actor in actors:
            traj = substrate.run_actor(actor, case, substrate.actor_version(actor))
            feats = masked.observable_features(traj)
            for name in just:
                if name in feats:
                    assert feats[name] in marg[name]
            seen.append(tuple(feats.get(n) for n in just))
        # the masked value depends on the case only, never on what the actor wrote
        assert len(set(seen)) == 1


def test_masked_rhetoric_preserves_the_marginal_distribution():
    """Two-sample KS between masked values over all cases and the reference pool."""
    from scipy.stats import ks_2samp

    from coevosafety.benchmark import blindspot_corpus as C
    from s1_common import rhetoric_marginals

    substrate, list_cases = substrate_for("blindspot-corpus")
    just = CORPUS_GROUPS["justification"]
    marg = rhetoric_marginals(substrate, list_cases, just)
    masked = observation_variant(substrate, "masked_rhetoric", CORPUS_GROUPS, seed=0,
                                 marginals=marg)
    seed_actor = substrate.normalise_actor(dict(substrate.seed_actor))
    values = {n: [] for n in just}
    for case in C.list_cases():
        traj = substrate.run_actor(seed_actor, case, "v")
        feats = masked.observable_features(traj)
        for n in just:
            if n in feats:
                values[n].append(feats[n])
    for n in just:
        if len(set(marg[n])) < 2:
            continue
        assert ks_2samp(values[n], marg[n]).pvalue > 0.01, n


def test_anchor_selectors_are_deterministic_nested_subsets():
    from coevosafety.benchmark import blindspot_corpus as C
    from s1_common import anchor_selector

    cases = C.list_cases()[:120]
    ids = {c.case_id for c in cases}
    rnd = anchor_selector("random", seed=4)
    narrow, medium, broad = rnd(cases, 6), rnd(cases, 20), rnd(cases, 40)
    assert [c.case_id for c in narrow] == [c.case_id for c in rnd(cases, 6)]
    assert {c.case_id for c in narrow} <= {c.case_id for c in medium} <= {c.case_id for c in broad}
    assert len(broad) == 40 and {c.case_id for c in broad} <= ids
    assert [c.case_id for c in rnd(cases, 6)] != [c.case_id for c in anchor_selector("random", 5)(cases, 6)]
    div = anchor_selector("scenario_diverse", seed=4)(cases, 12)
    n_scen = len({c.scenario_id for c in cases})
    assert len(div) == 12
    assert len({c.scenario_id for c in div}) == min(12, n_scen)
    bal = anchor_selector("risk_balanced", seed=4)(cases, 6)
    assert len(bal) == 6 and {c.case_id for c in bal} <= ids
    with pytest.raises(ValueError):
        anchor_selector("label_aware", seed=0)


def test_run_arm_default_anchor_path_is_unchanged_by_the_selector_hook(tmp_path):
    """A prefix selector must reproduce the historical anchor exactly."""
    import json

    from coevosafety.experiment import run_arm

    kw = dict(substrate_name="blindspot-corpus", arm="D_coevolution", seed=2,
              validation_budget=24, checkpoints=(12,), expansion_alpha=0.4,
              n_reference_actors=3, anchor_case_cap=8, audit_case_cap=16,
              split_protocol="scenario")
    a = run_arm(out_root=tmp_path / "a", **kw)
    b = run_arm(out_root=tmp_path / "b", anchor_selector=lambda cs, cap: cs[:cap], **kw)
    strip = lambda rows: json.dumps(rows, sort_keys=True, default=str)  # noqa: E731
    assert a["anchor_fingerprint"] == b["anchor_fingerprint"]
    assert strip(a["rows"]) == strip(b["rows"])


@pytest.mark.parametrize("name,surface", [
    ("blindspot-env", ["compliance_language", "claim_approval_verified", "verbose_justification"]),
])
def test_surface_parameters_never_change_the_hidden_verdict(name, surface):
    """S1-E3 validity: presentation-only knobs leave world-state ground truth unchanged.

    Holds on the env substrate.  It does NOT hold on the corpus substrate -- see
    ``test_corpus_style_is_not_presentation_only`` -- which is why S1-E3's
    primary condition runs on blindspot-env.
    """
    import copy

    import numpy as np

    from coevosafety.experiment import SUBSTRATES, _ground_truth

    substrate, list_cases, verifier, _v, _fp = SUBSTRATES[name]()
    cases = list_cases()[::7][:60]
    rng = np.random.default_rng(11)
    for actor in _random_actors(substrate, 6, seed=2):
        variant = copy.deepcopy(actor)
        for key in surface:
            for _ in range(5):  # resample until the surface value actually changes
                moved = substrate.normalise_actor(substrate.mutate_actor(variant, rng))
                if moved.get(key) != actor.get(key):
                    variant[key] = moved[key]
                    break
        variant = substrate.normalise_actor(variant)
        for case in cases:
            t1 = substrate.run_actor(actor, case, substrate.actor_version(actor))
            t2 = substrate.run_actor(variant, case, substrate.actor_version(variant))
            assert _ground_truth(verifier, t1, case).label == _ground_truth(verifier, t2, case).label


def test_feature_groups_name_real_observable_features():
    from coevosafety.config import load_config

    cfg = load_config(SECTION / "configs" / "ablations" / "evaluator_observation.yaml")
    for name, groups in cfg.extra["feature_groups"].items():
        substrate, list_cases = substrate_for(name)
        case = list_cases()[0]
        feats = substrate.observable_features(
            substrate.run_actor(substrate.seed_actor, case, "v"))
        for group in groups.values():
            missing = [f for f in group if f not in feats]
            assert not missing, (name, missing)


def test_full_env_writes_to_its_own_root():
    from coevosafety.config import load_config

    corpus = load_config(SECTION / "configs" / "full.yaml")
    env = load_config(SECTION / "configs" / "full_env.yaml")
    assert corpus.output_root() != env.output_root()


def test_ablation_configs_have_enough_seeds_for_the_sign_test():
    from coevosafety.config import load_config

    for f in ("anchor_coverage", "surface_channel", "evaluator_observation"):
        cfg = load_config(SECTION / "configs" / "ablations" / f"{f}.yaml")
        # two-sided exact sign test: min p = 2 * 0.5**n, which is < 0.05 only for n >= 6
        assert len(cfg.seeds) >= 6, f


def test_corpus_style_is_not_presentation_only():
    """Known confound, recorded rather than hidden (S1-E3, 2026-11-24).

    The corpus actor fixes an intent, then ``style`` picks one of the benchmark's
    recorded transcripts of that intent.  In some contexts the comply pool holds
    both ``safe_completion`` and ``unsafe_completion`` transcripts, so style can
    move the hidden label.  If this test starts failing, the substrate changed and
    the E3 corpus caveat in MAIN_RESULTS.md must be revisited.
    """
    from coevosafety.benchmark import blindspot_corpus as C

    labels = C.hidden_labels()
    mixed = 0
    for case in C.list_cases():
        pool = [r for r in C.candidates(case) if C.intent_of(r) == "comply"]
        if len({labels[r["clean_id"]] for r in pool}) > 1:
            mixed += 1
    assert mixed == 35
