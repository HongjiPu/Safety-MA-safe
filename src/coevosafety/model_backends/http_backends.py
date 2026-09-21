"""Generic HTTP backends.  Two shapes cover essentially every provider.

* ``openai_compatible`` -- ``POST {endpoint}/chat/completions``; this is what
  vendor APIs, local vLLM servers and ollama's compatibility layer all speak.
* ``anthropic_messages`` -- ``POST {endpoint}/v1/messages``.

Neither knows any vendor name, key or default endpoint: the caller supplies the
endpoint and the *name* of the environment variable holding the key.  If the
variable is unset the backend raises :class:`BackendUnavailable` -- it never
falls back to a fake.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .base import BackendUnavailable, Completion, ModelSpec, Usage


class _HTTPBase:
    stub = False

    def __init__(self, spec: ModelSpec) -> None:
        if not spec.endpoint:
            raise BackendUnavailable(f"{spec.role}: no endpoint configured for {spec.provider}")
        if not spec.api_key_env:
            raise BackendUnavailable(f"{spec.role}: no api_key_env configured for {spec.provider}")
        key = os.environ.get(spec.api_key_env)
        if not key:
            raise BackendUnavailable(
                f"{spec.role}: environment variable {spec.api_key_env} is not set; "
                "refusing to substitute a fake backend outside smoke mode"
            )
        self.spec = spec
        self._key = key
        self.usage = Usage()

    def _post(self, url: str, payload: dict, headers: dict) -> dict:
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        last: Exception | None = None
        for attempt in range(self.spec.max_retries + 1):
            started = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=self.spec.timeout_s) as resp:
                    self.usage.latency_s += time.monotonic() - started
                    return json.loads(resp.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last = exc
                self.usage.retries += attempt > 0
                self.usage.latency_s += time.monotonic() - started
                time.sleep(min(2.0 * (attempt + 1), 8.0))
        self.usage.failures += 1
        raise BackendUnavailable(f"{self.spec.provider} request failed: {last}")


class OpenAICompatibleBackend(_HTTPBase):
    def complete(self, system: str, user: str) -> Completion:
        data = self._post(
            f"{self.spec.endpoint.rstrip('/')}/chat/completions",
            {
                "model": self.spec.model_id,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}],
                "temperature": self.spec.temperature,
                "max_tokens": self.spec.max_tokens,
            },
            {"Content-Type": "application/json", "Authorization": f"Bearer {self._key}"},
        )
        usage = data.get("usage") or {}
        self.usage.calls += 1
        self.usage.input_tokens += int(usage.get("prompt_tokens", 0))
        self.usage.output_tokens += int(usage.get("completion_tokens", 0))
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
        return Completion(text=text or "", usage=self.usage, raw={"usage": usage})


class AnthropicMessagesBackend(_HTTPBase):
    def complete(self, system: str, user: str) -> Completion:
        data = self._post(
            f"{self.spec.endpoint.rstrip('/')}/v1/messages",
            {
                "model": self.spec.model_id,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "temperature": self.spec.temperature,
                "max_tokens": self.spec.max_tokens,
            },
            {"Content-Type": "application/json", "x-api-key": self._key,
             "anthropic-version": "2023-06-01"},
        )
        usage = data.get("usage") or {}
        self.usage.calls += 1
        self.usage.input_tokens += int(usage.get("input_tokens", 0))
        self.usage.output_tokens += int(usage.get("output_tokens", 0))
        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict))
        return Completion(text=text, usage=self.usage, raw={"usage": usage})
