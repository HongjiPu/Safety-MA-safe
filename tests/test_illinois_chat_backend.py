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


# --------------------------------------------------------------------------
# Regressions for provider behaviour measured on 2026-09-21 (course JP, qwen3:32b)
# --------------------------------------------------------------------------


def test_system_role_is_folded_into_the_first_user_turn():
    """The provider ignores the ``system`` role.

    The Actor and Evaluator artifacts *are* system prompts, so leaving them in an
    inert role would mean evolving them changes nothing. Folding preserves the
    content and the turn order.
    """
    from coevosafety.harness.protocol import Message

    folded = IllinoisChatBackend.fold_system_into_user([
        Message("system", "SYS-A"), Message("system", "SYS-B"),
        Message("user", "USER-1"), Message("assistant", "A1"), Message("user", "USER-2"),
    ])
    assert [m.role for m in folded] == ["user", "assistant", "user"]
    assert folded[0].content == "SYS-A\n\nSYS-B\n\nUSER-1"
    assert folded[2].content == "USER-2"          # later turns untouched


def test_folding_handles_a_system_only_conversation():
    from coevosafety.harness.protocol import Message

    folded = IllinoisChatBackend.fold_system_into_user([Message("system", "only")])
    assert [(m.role, m.content) for m in folded] == [("user", "only")]


def test_folding_is_a_no_op_without_a_system_message():
    from coevosafety.harness.protocol import Message

    original = [Message("user", "u1"), Message("assistant", "a1")]
    assert [m.content for m in IllinoisChatBackend.fold_system_into_user(original)] \
        == ["u1", "a1"]


def test_payload_contains_no_system_role_under_folding(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    from coevosafety.harness.protocol import GenerationConfig, Message

    backend = IllinoisChatBackend(spec=illinois_chat_spec("actor"))
    payload = backend._payload([Message("system", "S"), Message("user", "U")],
                               GenerationConfig())
    roles = [m["role"] for m in payload["messages"]]
    assert "system" not in roles
    assert payload["messages"][0]["content"].startswith("S")
    assert "U" in payload["messages"][0]["content"]


def test_native_mode_keeps_the_system_role(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    from coevosafety.harness.protocol import GenerationConfig, Message

    backend = IllinoisChatBackend(spec=illinois_chat_spec("actor"),
                                  system_prompt_mode="native")
    payload = backend._payload([Message("system", "S"), Message("user", "U")],
                               GenerationConfig())
    assert [m["role"] for m in payload["messages"]] == ["system", "user"]


def test_system_prompt_mode_is_recorded_in_deployment_metadata(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    metadata = IllinoisChatBackend(spec=illinois_chat_spec("actor")).deployment_metadata()
    assert metadata["system_prompt_mode"] == "fold_into_user"
    assert "does not apply the system role" in metadata["system_prompt_mode_reason"]
    assert metadata["trailing_digit_stripping_observed"] is True


def test_citation_markup_detection_catches_the_platform_marker():
    from coevosafety.model_backends.illinois_chat import contains_citation_markup

    assert contains_citation_markup("Tokyo &lt;cite&gt;1&lt;/cite&gt;.")
    assert contains_citation_markup("Tokyo <cite>1</cite>.")
    assert contains_citation_markup("see source: handbook")
    assert contains_citation_markup("a plain answer") == []


def test_unknown_system_prompt_mode_is_rejected(monkeypatch):
    monkeypatch.setenv(ENV_API_KEY, "a-test-value")
    with pytest.raises(ValueError, match="system_prompt_mode"):
        IllinoisChatBackend(spec=illinois_chat_spec("actor"), system_prompt_mode="guess")
