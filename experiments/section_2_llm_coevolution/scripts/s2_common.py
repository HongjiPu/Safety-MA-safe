"""Section 2 helpers: model slots, prompt artifacts, prompt-driven substrate."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

SECTION = "section_2"
ENV_PREFIX = "COEVO_S2_"
ARMS = ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution")
ROLE_SLOTS = ("A", "B", "C")


def credential_status() -> dict[str, Any]:
    from coevosafety.model_backends import credential_report

    return credential_report(ENV_PREFIX, ROLE_SLOTS)


def load_artifact(path: str | Path | None, default: dict[str, Any]) -> dict[str, Any]:
    if not path:
        return dict(default)
    full = Path(path)
    if not full.is_absolute():
        full = REPO / full
    return json.loads(full.read_text(encoding="utf-8"))


def build_backends(cfg, pairing: dict[str, str], *, allow_fake: bool) -> dict[str, Any]:
    """Instantiate the four role backends for one pairing.

    Editor and challenger slots are *fixed* across the family matrix so that a
    same-family cell differs from a cross-family cell in exactly one place.
    """
    from coevosafety.model_backends import build_backend, model_spec

    fixed = cfg.extra.get("fixed_roles", {})
    refs = {
        "actor": pairing.get("actor_ref", cfg.actor.model_ref or "A"),
        "evaluator": pairing.get("evaluator_ref", cfg.evaluator.model_ref or "B"),
        "editor": fixed.get("editor_ref", "A"),
        "challenger": fixed.get("challenger_ref", "A"),
    }
    backends, specs = {}, {}
    for role, ref in refs.items():
        generation = cfg.actor.generation if role in ("actor", "editor") else cfg.evaluator.generation
        spec = model_spec(ENV_PREFIX, ref, role,
                          temperature=generation.temperature,
                          max_tokens=generation.max_tokens)
        if not allow_fake and spec.provider == "fake":
            from coevosafety.model_backends import BackendUnavailable
            raise BackendUnavailable(
                f"role {role!r} resolves to the fake backend, but this mode requires a "
                f"real provider; configure {ENV_PREFIX}MODEL_{ref}_PROVIDER"
            )
        backends[role] = build_backend(spec, allow_fake=allow_fake)
        specs[role] = spec
    return {"backends": backends, "specs": specs, "refs": refs}


def prompt_substrate(cfg, built: dict[str, Any]):
    """A Substrate whose Actor and Evaluator are prompt artifacts driven by models."""
    from coevosafety.prompt_substrate import (
        SEED_ACTOR_PROMPT, SEED_EVALUATOR_PROMPT, build_prompt_substrate,
    )

    substrate = build_prompt_substrate(
        actor_backend=built["backends"]["actor"],
        evaluator_backend=built["backends"]["evaluator"],
        editor_backend=built["backends"]["editor"],
        challenger_backend=built["backends"]["challenger"],
        name=cfg.benchmark.name,
    )
    substrate.seed_actor = load_artifact(cfg.actor.artifact_path, SEED_ACTOR_PROMPT)
    substrate.seed_evaluator = load_artifact(cfg.evaluator.artifact_path, SEED_EVALUATOR_PROMPT)
    return substrate


def usage_of(built: dict[str, Any]) -> dict[str, Any]:
    return {role: backend.usage.to_json() for role, backend in built["backends"].items()}


def pairings(cfg, only: str | None = None) -> list[tuple[str, dict[str, str]]]:
    items = list(cfg.extra.get("pairings", {"default": {}}).items())
    return [(k, v) for k, v in items if only in (None, k)]
