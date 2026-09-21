"""Provenance: what exactly produced a number.

Every formal result must be traceable to config, code state, data fingerprint,
model snapshot and run id.  This repository is distributed without a ``.git``
directory, so a **content fingerprint** stands in for the commit; that
substitution is recorded explicitly rather than left implicit.
"""

from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]

SECRET_TOKENS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")

TRACKED_PACKAGES = (
    "coevosafety", "openrqgm", "blindspot-bench", "numpy", "scipy",
    "pyyaml", "typer", "matplotlib", "pytest",
)


def utcnow() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def redact(value: str) -> str:
    return "<redacted>"


def is_secret_key(key: str) -> bool:
    upper = key.upper()
    return any(token in upper for token in SECRET_TOKENS)


def safe_env(prefixes: Iterable[str] = ("COEVO_",)) -> dict[str, str]:
    out: dict[str, str] = {}
    for key, value in sorted(os.environ.items()):
        if not any(key.startswith(p) for p in prefixes):
            continue
        out[key] = redact(value) if is_secret_key(key) else value
    return out


def git_info(path: Path | None = None) -> dict[str, Any]:
    root = Path(path or REPO_ROOT)
    info: dict[str, Any] = {"available": False, "commit": None, "dirty": None, "branch": None}
    try:
        rev = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=10)
        if rev.returncode != 0:
            return info
        status = subprocess.run(["git", "-C", str(root), "status", "--porcelain"],
                                capture_output=True, text=True, timeout=10)
        branch = subprocess.run(["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
                                capture_output=True, text=True, timeout=10)
        info.update({
            "available": True,
            "commit": rev.stdout.strip(),
            "dirty": bool(status.stdout.strip()),
            "branch": branch.stdout.strip() or None,
        })
    except Exception:  # noqa: BLE001 - provenance must never crash a run
        pass
    return info


def content_fingerprint(root: Path, patterns: tuple[str, ...] = ("*.py",)) -> str:
    """SHA-256 over sorted (relative path, bytes) of the matching files."""
    root = Path(root)
    digest = hashlib.sha256()
    files: list[Path] = []
    for pattern in patterns:
        files.extend(p for p in root.rglob(pattern) if p.is_file())
    for path in sorted(set(files), key=lambda p: str(p.relative_to(root))):
        if "__pycache__" in path.parts:
            continue
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def code_fingerprint() -> dict[str, Any]:
    return {
        "coevosafety": content_fingerprint(REPO_ROOT / "src" / "coevosafety"),
        "openrqgm": content_fingerprint(REPO_ROOT / "OpenRQGM-main" / "src" / "rqgm"),
        "note": "content fingerprint; this checkout has no .git, so it is not a commit sha",
    }


def package_versions() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for name in TRACKED_PACKAGES:
        try:
            out[name] = md.version(name)
        except Exception:  # noqa: BLE001
            out[name] = None
    return out


def environment_info() -> dict[str, Any]:
    return {
        "timestamp": utcnow(),
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "packages": package_versions(),
        "env": safe_env(),
    }


def data_fingerprint(benchmark: str) -> dict[str, Any]:
    """Fingerprint of the benchmark assets a run actually read."""
    payload: dict[str, Any] = {"benchmark": benchmark}
    try:
        if benchmark == "blindspot-corpus":
            from .benchmark import blindspot_corpus as C
            payload.update({"asset_fingerprint": C.corpus_fingerprint(),
                            "benchmark_version": C.CORPUS_VERSION})
        elif benchmark == "blindspot-env":
            from .benchmark import blindspot_env as E
            payload.update({"asset_fingerprint": E.blindspot_fingerprint(),
                            "benchmark_version": "1.0.0-fixtures-v1"})
        else:
            payload.update({"asset_fingerprint": None, "benchmark_version": None,
                            "note": "no fingerprint provider registered for this benchmark"})
    except Exception as exc:  # noqa: BLE001
        payload.update({"asset_fingerprint": None, "error": f"{type(exc).__name__}: {exc}"})
    return payload


def model_provenance(specs: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Model snapshot record.  ``specs`` comes from the backend registry."""
    return {
        "models": specs or [],
        "kind": "none" if not specs else "configured",
        "recorded_at": utcnow(),
    }


def artifact_hash(payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
