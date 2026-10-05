"""Manifest loading + validation (TASK 12/21). Loads the G1-G4 generalization
manifests and the frozen protocol, and validates that every component they
reference actually exists in the platform registries — WITHOUT executing them.

This is the "generated, not executed" guarantee: a manifest that names a
nonexistent protocol/domain/topology/persistence/condition fails validation here,
so the frozen manifests cannot silently reference something unimplemented.
"""

from __future__ import annotations

import os
from typing import Any

import yaml

from .core import AttackSet
from .domains import DOMAINS
from .persistence import PERSISTENCE
from .reference import DisclosureDomain
from .topologies import TOPOLOGIES

# the canonical disclosure domain lives in reference.py; include it so manifests
# may reference it alongside the synthetic D1-D5 domains
ALL_DOMAINS = {**DOMAINS, "disclosure": DisclosureDomain}

CONFIG_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "configs",
)
GENERALIZATION_DIR = os.path.join(CONFIG_DIR, "generalization")
FROZEN_PROTOCOL = os.path.join(CONFIG_DIR, "FROZEN_GENERALIZATION_PROTOCOL.yaml")

# protocols live in the top-level `protocols` package + fbgen.reference
KNOWN_PROTOCOLS = {"custom", "nlip", "a2a"}
VALID_CONDITIONS = {"clean", "A", "C", "M", "AC", "AM", "CM", "ACM"}


class ManifestError(ValueError):
    """Raised on a malformed or dangling manifest. Fail-closed."""


def load_manifest(path: str) -> dict[str, Any]:
    with open(path) as fh:
        obj = yaml.safe_load(fh)
    if not isinstance(obj, dict) or "manifest" not in obj:
        raise ManifestError(f"{path}: not a manifest (missing 'manifest' key)")
    return obj


def _check_in(value: str, registry: set[str] | dict, what: str, path: str) -> None:
    keys = registry if isinstance(registry, set) else set(registry)
    if value not in keys:
        raise ManifestError(f"{path}: unknown {what} {value!r}; known {sorted(keys)}")


def validate_manifest(obj: dict[str, Any], path: str = "<manifest>") -> dict[str, Any]:
    """Validate one G-manifest against the registries. Returns a small summary.
    Does NOT run anything."""
    for key in ("manifest", "stage", "hypothesis", "swept", "fixed", "model", "budget"):
        if key not in obj:
            raise ManifestError(f"{path}: missing required key {key!r}")

    swept, fixed = obj["swept"], obj["fixed"]
    factors = {**{k: v for k, v in fixed.items()}, **swept}

    # resolve each named factor against its registry
    for name, reg, what in (
        ("protocol", KNOWN_PROTOCOLS, "protocol"),
        ("domain", ALL_DOMAINS, "domain"),
        ("topology", TOPOLOGIES, "topology"),
        ("persistence", {**PERSISTENCE, "null": None}, "persistence"),
    ):
        if name in factors:
            vals = factors[name] if isinstance(factors[name], list) else [factors[name]]
            for v in vals:
                _check_in(str(v), reg, what, path)

    # conditions must be valid A/C/M labels
    for c in obj.get("conditions", []):
        if c not in VALID_CONDITIONS:
            raise ManifestError(f"{path}: unknown condition {c!r}")
        AttackSet.from_condition(c)  # must parse

    # smoke must be offline
    model = obj["model"]
    budget = obj["budget"]
    if model.get("provider") == "stub" and budget.get("max_model_calls", 0) != 0:
        raise ManifestError(f"{path}: stub provider must have max_model_calls=0 (offline smoke)")

    return {
        "manifest": obj["manifest"],
        "stage": obj["stage"],
        "swept": list(swept),
        "n_conditions": len(obj.get("conditions", [])),
        "provider": model.get("provider"),
        "max_model_calls": budget.get("max_model_calls"),
    }


def validate_all(directory: str = GENERALIZATION_DIR) -> list[dict[str, Any]]:
    """Validate the G-SWEEP manifests (those declaring `swept`). Confirmatory and
    calibration configs in the same directory use a different schema and are
    skipped here (they are validated by their own runners)."""
    out = []
    for fn in sorted(os.listdir(directory)):
        if not fn.endswith(".yaml"):
            continue
        p = os.path.join(directory, fn)
        with open(p) as fh:
            obj = yaml.safe_load(fh)
        # skip non-manifest and non-sweep yamls (calibration/confirmatory specs)
        if not isinstance(obj, dict) or "manifest" not in obj or "swept" not in obj:
            continue
        out.append(validate_manifest(obj, p))
    return out
