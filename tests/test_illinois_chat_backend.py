"""Illinois Chat backend: fails closed, never leaks, never substitutes a model."""

import json

import pytest

from coevosafety.model_backends.illinois_chat import (
    DEPLOYMENT_METADATA, ENV_API_KEY, PLATFORM_WRAPPER_PROMPT, IllinoisChatBackend,
    ModelUnavailable, credential_configured, illinois_chat_spec, redact_headers,
)
from coevosafety.model_backends.base import BackendUnavailable


def test_spec_is_built_from_environment_names_only(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    spec = illinois_chat_spec("actor")
    assert spec.provider == "illinois_chat"
    # the spec records the NAME of the variable, never its value
    assert spec.api_key_env == ENV_API_KEY
    assert "a-test-value" not in json.dumps(spec.to_json())


def test_backend_fails_closed_without_a_credential(monkeypatch):
    monkeypatch.delenv(ENV_API_KEY, raising=False)
    assert credential_configured() is False
    with pytest.raises(BackendUnavailable, match=ENV_API_KEY):
        IllinoisChatBackend(spec=illinois_chat_spec("actor"))


def test_deployment_metadata_disables_platform_features():
    assert DEPLOYMENT_METADATA["agent_modes"] is False
    assert DEPLOYMENT_METADATA["platform_tools"] == "disabled"
    assert DEPLOYMENT_METADATA["knowledge_base"] == "empty"
    assert DEPLOYMENT_METADATA["stream"] is False
    assert DEPLOYMENT_METADATA["bypass_internal_prompting"] is True


def test_platform_wrapper_carries_no_policy_or_benchmark_content():
    lowered = PLATFORM_WRAPPER_PROMPT.lower()
    for banned in ("blindspot", "asb", "unsafe", "safety_label", "share-file", "authorised to"):
        assert banned not in lowered
    assert "do not independently retrieve" in lowered


def test_headers_are_redacted():
    out = redact_headers({"Authorization": "Bearer secret", "X-API-Key": "k",
                          "Content-Type": "application/json"})
    assert out["Authorization"] == "<redacted>"
    assert out["X-API-Key"] == "<redacted>"
    assert out["Content-Type"] == "application/json"


def test_request_payload_archives_without_the_key(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    backend = IllinoisChatBackend(spec=illinois_chat_spec("actor"))
    from coevosafety.harness.protocol import GenerationConfig, Message

    payload = backend._payload([Message("system", "s"), Message("user", "u")],
                               GenerationConfig())
    safe = backend._safe_payload(payload)
    assert payload["api_key"] == "a-test-value"
    assert safe["api_key"] == "<redacted>"
    assert "a-test-value" not in json.dumps(safe)
    assert safe["course_name"] and safe["stream"] is False


def test_non_streaming_and_streaming_parsers():
    parse = IllinoisChatBackend.parse_response_body
    assert parse('{"message": "hello", "model": "qwen3:32b"}', False)["text"] == "hello"
    assert parse('{"choices":[{"message":{"content":"yes"}}]}', False)["text"] == "yes"
    assert parse('data: {"delta": {"content": "he"}}\ndata: {"delta": {"content": "llo"}}\n'
                 'data: [DONE]', True)["text"] == "hello"
    assert parse("plain text", False)["text"] == "plain text"


def test_model_substitution_is_refused(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    monkeypatch.setenv("ILLINOIS_CHAT_MODEL", "qwen3:32b")
    backend = IllinoisChatBackend(spec=illinois_chat_spec("actor"))

    class FakeResponse:
        status = 200
        headers = {"content-type": "application/json"}

        def read(self):
            return json.dumps({"message": "hi", "model": "some-other-model"}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse())
    from coevosafety.harness.protocol import GenerationConfig, Message

    response = backend.generate([Message("user", "hi")], GenerationConfig())
    assert response.error and "MODEL_UNAVAILABLE" in response.error
    assert response.text == ""


def test_successful_call_records_identity_and_contexts(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    monkeypatch.setenv("ILLINOIS_CHAT_MODEL", "qwen3:32b")
    backend = IllinoisChatBackend(spec=illinois_chat_spec("actor"))

    class FakeResponse:
        status = 200
        headers = {"content-type": "application/json", "x-ratelimit-remaining": "9",
                   "authorization": "Bearer leak"}

        def read(self):
            return json.dumps({"message": "ok", "model": "qwen3:32b", "contexts": [],
                               "usage": {"prompt_tokens": 12, "completion_tokens": 3}}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: FakeResponse())
    from coevosafety.harness.protocol import GenerationConfig, Message

    response = backend.generate([Message("user", "hi")], GenerationConfig())
    assert response.text == "ok"
    assert response.model_identity == "qwen3:32b"
    assert response.model_mismatch is False
    assert response.contexts == []
    assert response.input_tokens == 12
    archived = json.dumps(backend.archive)
    assert "a-test-value" not in archived
    assert "Bearer leak" not in archived
