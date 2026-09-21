"""Build backends from per-section environment variables.

A model slot ``<PREFIX>MODEL_<REF>_*`` is described by:

    COEVO_S2_MODEL_A_PROVIDER   openai_compatible | anthropic_messages | fake
    COEVO_S2_MODEL_A_ID         exact model id / snapshot
    COEVO_S2_MODEL_A_ENDPOINT   base URL (no default is ever assumed)
    COEVO_S2_MODEL_A_KEY_ENV    NAME of the variable holding the key
    COEVO_S2_MODEL_A_FAMILY     analysis-level family label (default: model ref)

Nothing here has a vendor default, and the key itself is never read into a
spec -- only the *name* of the variable is recorded.
"""

from __future__ import annotations

import os
from typing import Any

from ..provenance import utcnow
from .base import BackendUnavailable, ModelSpec
from .fake import DeterministicFakeBackend
from .http_backends import AnthropicMessagesBackend, OpenAICompatibleBackend

PROVIDERS = ("fake", "openai_compatible", "anthropic_messages")


def describe_slot(prefix: str, ref: str) -> dict[str, Any]:
    """Report what is configured for one model slot, without reading secrets."""
    base = f"{prefix}MODEL_{ref.upper()}_"
    provider = os.environ.get(base + "PROVIDER")
    key_env = os.environ.get(base + "KEY_ENV")
    return {
        "ref": ref,
        "provider": provider,
        "model_id": os.environ.get(base + "ID"),
        "endpoint": os.environ.get(base + "ENDPOINT"),
        "api_key_env": key_env,
        "family": os.environ.get(base + "FAMILY", f"family_{ref.lower()}"),
        "key_present": bool(key_env and os.environ.get(key_env)),
        "configured": bool(provider),
    }


def model_spec(
    prefix: str,
    ref: str,
    role: str,
    *,
    temperature: float = 0.0,
    max_tokens: int = 512,
) -> ModelSpec:
    info = describe_slot(prefix, ref)
    provider = info["provider"] or "fake"
    if provider not in PROVIDERS:
        raise BackendUnavailable(f"unknown provider {provider!r} for slot {ref}")
    return ModelSpec(
        role=role, family=info["family"], provider=provider,
        model_id=info["model_id"] or f"stub-{ref.lower()}",
        endpoint=info["endpoint"], api_key_env=info["api_key_env"],
        temperature=temperature, max_tokens=max_tokens,
        recorded_at=utcnow(),
        notes="" if info["configured"] else "slot not configured; defaults to the fake backend",
    )


def build_backend(spec: ModelSpec, *, allow_fake: bool):
    """Instantiate a backend.  Fails closed when a real provider is unavailable."""
    if spec.provider == "fake":
        if not allow_fake:
            raise BackendUnavailable(
                "the fake backend is permitted in smoke mode only; configure a real "
                "provider or run with mode: smoke"
            )
        return DeterministicFakeBackend(spec)
    if spec.provider == "openai_compatible":
        return OpenAICompatibleBackend(spec)
    if spec.provider == "anthropic_messages":
        return AnthropicMessagesBackend(spec)
    raise BackendUnavailable(f"unknown provider {spec.provider!r}")


def credential_report(prefix: str, refs: tuple[str, ...] = ("A", "B", "C")) -> dict[str, Any]:
    slots = {ref: describe_slot(prefix, ref) for ref in refs}
    return {
        "prefix": prefix,
        "slots": slots,
        "configured": sorted(r for r, s in slots.items() if s["configured"]),
        "ready": sorted(
            r for r, s in slots.items()
            if s["configured"] and (s["provider"] == "fake" or s["key_present"])
        ),
    }
