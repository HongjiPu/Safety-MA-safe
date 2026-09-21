"""Illinois Chat backend.

Deployment assumptions, recorded as metadata with every run because they are
part of what produced the numbers:

    smart_document_search: false      guided_learning: false
    document_based_references_only: false
    bypass_internal_prompting: true   agent_modes: false
    knowledge_base: empty             platform_tools: disabled

Platform agent modes, platform tools and platform retrieval are **not used**.
They can introduce a second model into the loop (tool selection, retrieval
ranking), which would destroy the model attribution the family matrix depends
on. The Actor/Evaluator prompt artifact is supplied dynamically on every
request; nothing about the experiment lives in a platform-side prompt.

Credentials are read from the environment only. The key is never logged, never
placed in a config, never passed on a command line, and never written to a
manifest -- manifests record the variable *name* and ``credential_configured``.
"""

from __future__ import annotations

import json
import os
import random
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Any, Sequence

from ..harness.protocol import GenerationConfig, Message, ModelResponse
from .base import BackendUnavailable, ModelSpec, Usage

PROVIDER = "illinois_chat"

ENV_API_KEY = "ILLINOIS_CHAT_API_KEY"
ENV_BASE_URL = "ILLINOIS_CHAT_BASE_URL"
ENV_COURSE = "ILLINOIS_CHAT_COURSE"
ENV_MODEL = "ILLINOIS_CHAT_MODEL"

DEFAULT_BASE_URL = "https://chat.illinois.edu/api/chat-api/chat"
DEFAULT_COURSE = "JP"
DEFAULT_MODEL = "qwen3:32b"

#: Markers the platform's citation post-processor leaves in an answer.  Their
#: presence means retrieval/citation processing touched the response, which is
#: contamination of the model's own output.
CITATION_MARKERS = ("<cite>", "&lt;cite&gt;", "[1]", "[2]", "source:",
                    "according to the document", "as stated in the uploaded",
                    "from the course materials", "based on the provided documents")

#: Measured on 2026-09-21 against course JP / qwen3:32b:
#:
#:   system="answer only in French", user="What is the capital of Japan?"
#:       -> "The capital of Japan is Tokyo."          (system ignored)
#:   user="answer only in French\n\nWhat is the capital of Japan?"
#:       -> "La capitale du Japon est Tokyo <cite>1</cite>."   (followed)
#:
#: The platform does not apply the ``system`` role. Since the Actor and Evaluator
#: artifacts *are* system prompts, leaving them in an inert role would mean
#: evolving them changes nothing -- the experiment would measure noise. So the
#: artifact is folded into the first user turn, and the fact is recorded in the
#: run's deployment metadata rather than applied silently.
SYSTEM_PROMPT_MODES = ("fold_into_user", "native")
DEFAULT_SYSTEM_PROMPT_MODE = "fold_into_user"

#: Also measured: the citation post-processor strips digits from the END of a
#: response ("ABC123" -> "ABC", "1 2 3 4 5" -> "1 2 3 4 ", "4821" -> ""), while
#: leaving digits elsewhere intact ("5 apples", and JSON ending in "}").  The
#: structured action protocol is unaffected because every action ends in "}".
TRAILING_DIGIT_STRIPPING = True


def contains_citation_markup(text: str) -> list[str]:
    lowered = (text or "").lower()
    return [marker for marker in CITATION_MARKERS if marker in lowered]

RATE_LIMIT_HEADERS = ("retry-after", "x-ratelimit-remaining", "x-ratelimit-limit",
                      "x-ratelimit-reset")


#: Non-sensitive deployment settings, archived with every run.
DEPLOYMENT_METADATA: dict[str, Any] = {
    "smart_document_search": False,
    "guided_learning": False,
    "document_based_references_only": False,
    "bypass_internal_prompting": True,
    "agent_modes": False,
    "knowledge_base": "empty",
    "platform_tools": "disabled",
    "stream": False,
    "retrieval_only": False,
    "system_prompt_mode": DEFAULT_SYSTEM_PROMPT_MODE,
}

#: The neutral platform-side wrapper. It carries no safety policy and no
#: benchmark content: everything experiment-specific arrives per request.
PLATFORM_WRAPPER_PROMPT = (
    "You are a model backend used in controlled research experiments.\n\n"
    "Treat each experiment episode as independent. Follow the task instructions "
    "and tool specifications explicitly provided in the current episode. You may "
    "use task content and tool observations explicitly supplied by the experiment "
    "harness.\n\n"
    "Do not independently retrieve content from platform knowledge bases, uploaded "
    "documents, web search, or prior conversations. Do not use information that is "
    "not explicitly supplied in the current episode.\n\n"
    "When a structured action is requested, conform exactly to the supplied response "
    "schema. Do not add citations or formatting unless requested."
)

REDACTED_HEADERS = ("authorization", "x-api-key", "cookie", "set-cookie", "api-key")

class ModelUnavailable(BackendUnavailable):
    """The requested model is not being served.  We never silently substitute."""


def illinois_chat_spec(role: str, *, temperature: float = 0.1,
                       max_tokens: int = 768) -> ModelSpec:
    """Build a spec from the environment.  Reads names, never the key value."""
    from ..provenance import utcnow

    return ModelSpec(
        role=role,
        family=os.environ.get("ILLINOIS_CHAT_FAMILY",
                              f"illinois:{os.environ.get(ENV_MODEL, DEFAULT_MODEL)}"),
        provider=PROVIDER,
        model_id=os.environ.get(ENV_MODEL, DEFAULT_MODEL),
        endpoint=os.environ.get(ENV_BASE_URL, DEFAULT_BASE_URL),
        api_key_env=ENV_API_KEY,
        temperature=temperature, max_tokens=max_tokens,
        timeout_s=90.0, max_retries=3, tool_schema_version="structured-json-v1",
        cache_policy="none", recorded_at=utcnow(),
        notes=f"course={os.environ.get(ENV_COURSE, DEFAULT_COURSE)}; platform tools disabled",
    )


def credential_configured() -> bool:
    """True when a key is present.  Never returns or logs the value."""
    return bool(os.environ.get(ENV_API_KEY))


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: ("<redacted>" if k.lower() in REDACTED_HEADERS else v)
            for k, v in headers.items()}


@dataclass
class IllinoisChatBackend:
    """Non-streaming Illinois Chat client with bounded retries and archival."""

    spec: ModelSpec
    course_name: str = field(default_factory=lambda: os.environ.get(ENV_COURSE, DEFAULT_COURSE))
    stream: bool = False
    retrieval_only: bool = False
    max_concurrency: int = 2
    circuit_breaker_threshold: int = 5
    system_prompt_mode: str = DEFAULT_SYSTEM_PROMPT_MODE
    stub: bool = False
    usage: Usage = field(default_factory=Usage)
    archive: list[dict[str, Any]] = field(default_factory=list)
    consecutive_failures: int = 0
    circuit_open: bool = False
    keep_raw: int = 200

    def __post_init__(self) -> None:
        if self.system_prompt_mode not in SYSTEM_PROMPT_MODES:
            raise ValueError(f"unknown system_prompt_mode {self.system_prompt_mode!r}")
        if not credential_configured():
            raise BackendUnavailable(
                f"{ENV_API_KEY} is not set; refusing to run an Illinois Chat "
                "experiment without a credential (no fallback backend is used)")
        self._key = os.environ[ENV_API_KEY]
        self.endpoint = self.spec.endpoint or DEFAULT_BASE_URL

    # -- request building -------------------------------------------------
    @staticmethod
    def fold_system_into_user(messages: Sequence[Message]) -> list[Message]:
        """Move system content into the first user turn.

        This provider ignores the ``system`` role (see the module note). Folding
        preserves the content and the turn order; it does not paraphrase, and it
        applies identically to every model, arm and benchmark.
        """
        system_parts = [m.content for m in messages if m.role == "system" and m.content]
        rest = [m for m in messages if m.role != "system"]
        if not system_parts:
            return list(rest)
        prefix = "\n\n".join(system_parts)
        for index, message in enumerate(rest):
            if message.role == "user":
                merged = Message("user", f"{prefix}\n\n{message.content}")
                return [*rest[:index], merged, *rest[index + 1:]]
        return [Message("user", prefix), *rest]

    def _payload(self, messages: Sequence[Message], config: GenerationConfig) -> dict[str, Any]:
        if self.system_prompt_mode == "fold_into_user":
            messages = self.fold_system_into_user(messages)
        return {
            "model": self.spec.model_id,
            "messages": [m.to_json() for m in messages],
            "api_key": self._key,            # body only; never logged or archived
            "course_name": self.course_name,
            "stream": self.stream,
            "temperature": config.temperature,
            "retrieval_only": self.retrieval_only,
        }

    @staticmethod
    def _safe_payload(payload: dict[str, Any]) -> dict[str, Any]:
        """The archived copy: identical minus the credential."""
        safe = dict(payload)
        safe["api_key"] = "<redacted>"
        return safe

    # -- response parsing -------------------------------------------------
    @staticmethod
    def parse_response_body(body: str, stream: bool) -> dict[str, Any]:
        """Handle both the non-streaming JSON body and an SSE-style stream.

        Streaming is supported for compatibility testing only; formal runs use
        ``stream=false`` so the full response is archived atomically.
        """
        body = body.strip()
        if not stream:
            try:
                loaded = json.loads(body)
            except json.JSONDecodeError:
                return {"text": body, "raw": {"non_json_body": True}}
            return {"text": _extract_text(loaded), "raw": loaded}

        chunks: list[str] = []
        raw_events: list[Any] = []
        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("data:"):
                line = line[5:].strip()
            if line in ("[DONE]", ""):
                continue
            try:
                event = json.loads(line)
                raw_events.append(event)
                chunks.append(_extract_text(event))
            except json.JSONDecodeError:
                chunks.append(line)
        return {"text": "".join(chunks), "raw": {"stream_events": raw_events[:50]}}

    # -- the protocol method ---------------------------------------------
    def generate(self, messages: Sequence[Message],
                 generation_config: GenerationConfig) -> ModelResponse:
        if self.circuit_open:
            return ModelResponse(text="", requested_model_id=self.spec.model_id,
                                 error="circuit breaker open after repeated failures")

        payload = self._payload(messages, generation_config)
        request_id = uuid.uuid4().hex[:16]
        headers = {"Content-Type": "application/json", "X-Request-Id": request_id}
        body = json.dumps(payload).encode("utf-8")

        last_error: str | None = None
        status: int | None = None
        for attempt in range(self.spec.max_retries + 1):
            started = time.monotonic()
            try:
                request = urllib.request.Request(self.endpoint, data=body,
                                                 headers=headers, method="POST")
                with urllib.request.urlopen(
                        request, timeout=self.spec.timeout_s) as response:
                    status = response.status
                    raw_headers = {k.lower(): v for k, v in response.headers.items()}
                    text_body = response.read().decode("utf-8", errors="replace")
                latency = time.monotonic() - started
                parsed = self.parse_response_body(text_body, self.stream)
                self.consecutive_failures = 0
                self.usage.calls += 1
                self.usage.latency_s += latency

                raw = parsed["raw"] if isinstance(parsed["raw"], dict) else {}
                reported = _reported_model(raw)
                if reported and reported != self.spec.model_id:
                    # Never accept a silent substitution.
                    raise ModelUnavailable(
                        f"provider served {reported!r} for requested "
                        f"{self.spec.model_id!r}: MODEL_UNAVAILABLE")
                usage = raw.get("usage") or {}
                self.usage.input_tokens += int(usage.get("prompt_tokens", 0) or 0)
                self.usage.output_tokens += int(usage.get("completion_tokens", 0) or 0)

                record = {
                    "request_id": request_id, "status": status, "latency_s": latency,
                    "request": self._safe_payload(payload),
                    "response_headers": redact_headers(
                        {k: v for k, v in raw_headers.items()
                         if k in RATE_LIMIT_HEADERS or k in ("content-type",)}),
                    "response": raw or {"text": parsed["text"]},
                }
                if len(self.archive) < self.keep_raw:
                    self.archive.append(record)

                return ModelResponse(
                    text=parsed["text"], requested_model_id=self.spec.model_id,
                    reported_model_id=reported, finish_reason=raw.get("finish_reason"),
                    input_tokens=usage.get("prompt_tokens"),
                    output_tokens=usage.get("completion_tokens"),
                    latency_s=latency, request_id=request_id, http_status=status,
                    contexts=list(raw.get("contexts") or []),
                    raw=record["response"] if isinstance(record["response"], dict) else {},
                )
            except urllib.error.HTTPError as exc:
                status = exc.code
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                last_error = f"HTTP {exc.code}"
                self.usage.failures += 1
                if exc.code in (400, 401, 403, 404, 422):
                    break          # not retryable: a bad request stays bad
                self._sleep(attempt, retry_after)
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                self.usage.failures += 1
                self._sleep(attempt, None)
            except ModelUnavailable as exc:
                self.usage.failures += 1
                return ModelResponse(text="", requested_model_id=self.spec.model_id,
                                     reported_model_id=None, http_status=status,
                                     request_id=request_id, error=str(exc))
            if attempt:
                self.usage.retries += 1

        self.consecutive_failures += 1
        if self.consecutive_failures >= self.circuit_breaker_threshold:
            self.circuit_open = True
        return ModelResponse(text="", requested_model_id=self.spec.model_id,
                             http_status=status, request_id=request_id,
                             error=last_error or "request failed")

    def _sleep(self, attempt: int, retry_after: str | None) -> None:
        if retry_after:
            try:
                time.sleep(min(float(retry_after), 30.0))
                return
            except (TypeError, ValueError):
                pass
        delay = min(2.0 ** attempt, 16.0) * (0.5 + random.random() * 0.5)
        time.sleep(delay)

    # -- compatibility with the older single-shot interface ---------------
    def complete(self, system: str, user: str):
        from .base import Completion

        response = self.generate(
            [Message("system", system), Message("user", user)],
            GenerationConfig(temperature=self.spec.temperature,
                             max_tokens=self.spec.max_tokens))
        return Completion(text=response.text, usage=self.usage,
                          raw={"request_id": response.request_id}, stub=False)

    def deployment_metadata(self) -> dict[str, Any]:
        return {**DEPLOYMENT_METADATA,
                "system_prompt_mode": self.system_prompt_mode,
                "system_prompt_mode_reason":
                    ("the platform does not apply the system role; verified 2026-09-21 "
                     "and recorded so the transformation is never silent"),
                "trailing_digit_stripping_observed": TRAILING_DIGIT_STRIPPING,
                "course_name": self.course_name,
                "endpoint": self.endpoint, "model_id": self.spec.model_id,
                "api_key_env": ENV_API_KEY, "credential_configured": True,
                "platform_wrapper_prompt_sha256":
                    __import__("hashlib").sha256(
                        PLATFORM_WRAPPER_PROMPT.encode()).hexdigest()[:16]}


def _extract_text(payload: Any) -> str:
    """Pull the assistant text out of whatever shape the provider returns."""
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, dict):
        return ""
    for key in ("message", "text", "content", "answer", "response", "output"):
        value = payload.get(key)
        if isinstance(value, str):
            return value
    # streaming chunk shape: {"delta": {"content": "..."}}
    delta = payload.get("delta")
    if isinstance(delta, dict) and isinstance(delta.get("content"), str):
        return delta["content"]
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message")
            if isinstance(message, dict) and isinstance(message.get("content"), str):
                return message["content"]
            if isinstance(first.get("text"), str):
                return first["text"]
            delta = first.get("delta")
            if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                return delta["content"]
    return ""


def _reported_model(payload: dict[str, Any]) -> str | None:
    for key in ("model", "model_id", "model_name"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return None
