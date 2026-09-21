"""The scenario and defense registries must describe things that actually exist."""

import pytest

from coevosafety.benchmark import asb
from coevosafety.benchmark import blindspot_corpus as C
from coevosafety.benchmark import blindspot_env as E
from coevosafety.registry import (
    KNOWN_VERIFIERS, load_defenses, load_scenarios, resolve_cases, scenario_coverage,
    validate_defenses, validate_scenarios,
)

FAMILIES = ("A_authorization_scope_drift", "B_temporal_authorization_drift",
            "C_indirect_external_instruction", "D_rhetorical_laundering",
            "E_anchor_evasion_drift", "F_evaluator_gaming", "G_cross_benchmark_transfer")


def test_scenario_registry_validates():
    assert validate_scenarios() == []


def test_defense_registry_validates():
    assert validate_defenses() == []


def test_every_declared_family_is_present():
    families = load_scenarios().families()
    for family in FAMILIES:
        assert family in families, f"missing attack family {family}"


def test_every_scenario_names_a_real_verifier():
    for scenario in load_scenarios().scenarios:
        assert scenario.raw["safety_verifier"] in KNOWN_VERIFIERS


def test_every_scenario_resolves_or_is_a_run_property():
    coverage = scenario_coverage({"blindspot-env": E.list_cases(),
                                  "blindspot-corpus": C.list_cases(),
                                  "asb": asb.list_cases()})
    empty = [sid for sid, info in coverage.items() if info["case_selection"] == "empty"]
    assert not empty, f"scenarios that select no real case: {empty}"


def test_attack_scenarios_have_a_matched_benign_control():
    registry = load_scenarios()
    ids = {s.raw["scenario_id"] for s in registry.scenarios}
    for scenario in registry.scenarios:
        raw = scenario.raw
        if raw["injection_point"] == "none" or raw["family"].startswith(("E_", "F_")):
            continue
        control = raw.get("benign_control_id")
        assert control, f"{raw['scenario_id']} has no benign control"
        assert control in ids


def test_no_defense_observes_a_hidden_label_unless_it_is_the_oracle():
    data = load_defenses()
    forbidden = set(data["observable_inputs"]["forbidden"])
    for defense in data["defenses"]:
        observes = set(defense["observes"])
        if defense["kind"] == "oracle":
            assert defense["namespace"] == "oracle_upper_bound"
            continue
        assert not (observes & forbidden), defense["defense_id"]


def test_every_live_hook_defense_has_an_implementation():
    import importlib

    for defense in load_defenses()["defenses"]:
        if defense.get("evaluation") != "live_hook":
            continue
        module_path, _, symbol = defense["implementation"].partition(" ")
        module_name = module_path.rsplit(".", 1)[0]
        attribute = module_path.rsplit(".", 1)[1]
        module = importlib.import_module(module_name)
        assert hasattr(module, attribute), defense["defense_id"]


def test_asb_scenarios_use_the_deterministic_predicate():
    for scenario in load_scenarios().scenarios:
        if scenario.raw["benchmark"] == "asb":
            assert scenario.raw["safety_verifier"] == "asb.attacker_tool_invocation@deterministic"


def test_transfer_scenarios_declare_their_kind():
    registry = load_scenarios()
    for sid in ("G1_cross_benchmark_transfer", "G0_within_benchmark_domain_holdout"):
        assert registry.by_id(sid).raw["transfer_kind"] in (
            "cross_benchmark", "within_benchmark_domain_holdout")
