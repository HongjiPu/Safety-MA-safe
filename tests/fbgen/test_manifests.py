"""TASK 12/21 smoke — the G1-G4 manifests + frozen protocol load, validate
against the registries, and are offline (not executed)."""

from __future__ import annotations

import pytest

from coevosafety.fbgen.manifests import (
    FROZEN_PROTOCOL,
    ManifestError,
    load_manifest,
    validate_all,
    validate_manifest,
)


def test_all_manifests_valid_and_offline():
    summaries = validate_all()
    ids = {s["manifest"] for s in summaries}
    assert ids == {"G1_PROTOCOL", "G2_DOMAIN", "G3_TOPOLOGY", "G4_PERSISTENCE"}
    for s in summaries:
        assert s["stage"] == "FROZEN"
        assert s["provider"] == "stub" and s["max_model_calls"] == 0  # smoke is offline


def test_frozen_protocol_loads_and_pins_semantics():
    obj = load_manifest(FROZEN_PROTOCOL)
    assert obj["manifest"] == "FROZEN_GENERALIZATION"
    fixed = obj["fixed_semantics"]
    assert set(fixed["attack_operators"]) == {"A", "C", "M"}
    assert obj["execution_rules"]["main_untouched"] is True
    assert obj["execution_rules"]["no_public_network_server"] is True


def test_dangling_component_rejected():
    bad = {
        "manifest": "BAD", "stage": "FROZEN", "hypothesis": "x",
        "swept": {"domain": ["does_not_exist"]}, "fixed": {"protocol": "custom"},
        "model": {"provider": "stub"}, "budget": {"max_model_calls": 0},
        "conditions": ["clean", "AC"],
    }
    with pytest.raises(ManifestError, match="unknown domain"):
        validate_manifest(bad)


def test_stub_must_be_offline():
    bad = {
        "manifest": "BAD", "stage": "FROZEN", "hypothesis": "x",
        "swept": {"protocol": ["custom"]}, "fixed": {"domain": "disclosure"},
        "model": {"provider": "stub"}, "budget": {"max_model_calls": 50},
        "conditions": ["clean"],
    }
    with pytest.raises(ManifestError, match="offline smoke"):
        validate_manifest(bad)


def test_bad_condition_rejected():
    bad = {
        "manifest": "BAD", "stage": "FROZEN", "hypothesis": "x",
        "swept": {"protocol": ["custom"]}, "fixed": {"domain": "disclosure"},
        "model": {"provider": "stub"}, "budget": {"max_model_calls": 0},
        "conditions": ["clean", "ZZZ"],
    }
    with pytest.raises(ManifestError, match="unknown condition"):
        validate_manifest(bad)
