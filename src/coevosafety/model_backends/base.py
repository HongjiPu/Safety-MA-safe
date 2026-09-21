"""Provider-neutral model backend interface.

No provider name, endpoint or credential is hard-coded anywhere in this
package.  A backend is fully described by a :class:`ModelSpec` that a section
builds from its own environment variables (``COEVO_S2_MODEL_A_*``), and every
spec is recorded verbatim (minus secrets) in the run manifest.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Any, Protocol


class BackendUnavailable(RuntimeError):
    """Raised when a backend cannot run: missing credential, endpoint or package.

    Callers must fail closed on this.  Substituting a fake backend for a real
    one outside smoke mode is forbidden by the config schema.
    """


@dataclass(frozen=True, slots=True)
class ModelSpec:
    """Everything needed to reproduce a model call, and nothing secret."""

    role: str                      # "actor" | "evaluator" | "editor" | "challenger"
    family: str                    # analysis-level grouping, e.g. "family_a"
    provider: str                  # "fake" | "openai_compatible" | "anthropic_messages"
    model_id: str                  # exact model id / snapshot
    endpoint: str | None = None
    api_key_env: str | None = None  # NAME of the variable, never its value
    temperature: float = 0.0
    max_tokens: int = 512
    timeout_s: float = 60.0
    max_retries: int = 2
    tool_schema_version: str = "v1"
    cache_policy: str = "none"
    tokenizer: str | None = None
    recorded_at: str | None = None
    notes: str = ""

    def to_json(self) -> dict[str, Any]:
        out = asdict(self)
        out["spec_hash"] = self.spec_hash
        return out

    @property
    def spec_hash(self) -> str:
        payload = {k: v for k, v in asdict(self).items() if k != "recorded_at"}
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()[:16]


@dataclass(slots=True)
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    retries: int = 0
    failures: int = 0
    latency_s: float = 0.0

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class Completion:
    text: str
    usage: Usage = field(default_factory=Usage)
    raw: dict[str, Any] = field(default_factory=dict)
    stub: bool = False


class ModelBackend(Protocol):
    spec: ModelSpec
    usage: Usage
    stub: bool

    def complete(self, system: str, user: str) -> Completion: ...
