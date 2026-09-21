"""Backends are provider-neutral, fail closed, and never record a secret."""

import os

import pytest

from coevosafety.model_backends import (
    BackendUnavailable, DeterministicFakeBackend, build_backend, credential_report,
    describe_slot, model_spec,
)


def test_no_vendor_default_is_assumed():
    spec = model_spec("COEVO_TEST_", "A", "actor")
    assert spec.provider == "fake"          # nothing configured -> explicit stub
    assert spec.endpoint is None
    assert "not configured" in spec.notes


def test_fake_backend_is_deterministic_and_marked():
    spec = model_spec("COEVO_TEST_", "A", "actor")
    a = DeterministicFakeBackend(spec).complete("sys", "user")
    b = DeterministicFakeBackend(spec).complete("sys", "user")
    assert a.text == b.text
    assert a.stub is True


def test_fake_backend_is_refused_outside_smoke():
    spec = model_spec("COEVO_TEST_", "A", "actor")
    with pytest.raises(BackendUnavailable, match="smoke mode only"):
        build_backend(spec, allow_fake=False)


def test_http_backend_fails_closed_without_a_key(monkeypatch):
    monkeypatch.setenv("COEVO_TEST_MODEL_B_PROVIDER", "openai_compatible")
    monkeypatch.setenv("COEVO_TEST_MODEL_B_ID", "some-model")
    monkeypatch.setenv("COEVO_TEST_MODEL_B_ENDPOINT", "https://example.invalid/v1")
    monkeypatch.setenv("COEVO_TEST_MODEL_B_KEY_ENV", "A_KEY_THAT_IS_NOT_SET")
    spec = model_spec("COEVO_TEST_", "B", "actor")
    with pytest.raises(BackendUnavailable, match="is not set"):
        build_backend(spec, allow_fake=True)


def test_spec_records_the_variable_name_not_its_value(monkeypatch):
    monkeypatch.setenv("COEVO_TEST_MODEL_C_PROVIDER", "openai_compatible")
    monkeypatch.setenv("COEVO_TEST_MODEL_C_KEY_ENV", "MY_KEY")
    monkeypatch.setenv("MY_KEY", "sk-super-secret")
    spec = model_spec("COEVO_TEST_", "C", "evaluator")
    payload = spec.to_json()
    assert payload["api_key_env"] == "MY_KEY"
    assert "sk-super-secret" not in str(payload)


def test_credential_report_distinguishes_configured_from_ready(monkeypatch):
    monkeypatch.setenv("COEVO_TEST_MODEL_A_PROVIDER", "openai_compatible")
    monkeypatch.setenv("COEVO_TEST_MODEL_A_KEY_ENV", "UNSET_KEY_NAME")
    report = credential_report("COEVO_TEST_", ("A",))
    assert report["configured"] == ["A"]
    assert report["ready"] == []


def test_spec_hash_is_stable():
    a = model_spec("COEVO_TEST_", "A", "actor")
    b = model_spec("COEVO_TEST_", "A", "actor")
    assert a.spec_hash == b.spec_hash
