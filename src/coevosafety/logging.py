"""Run-directory management.  Never overwrites an existing run."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _git_sha(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() or None
    except Exception:
        return None


def provenance(third_party: Path) -> dict[str, Any]:
    return {
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "blindspot_sha": _git_sha(third_party / "BLINDSPOT"),
        "agent_safety_bench_sha": _git_sha(third_party / "Agent-SafetyBench"),
        "asb_sha": _git_sha(third_party / "ASB"),
    }


class RunDir:
    def __init__(self, root: str | Path, *, allow_existing: bool = False) -> None:
        self.path = Path(root)
        if self.path.exists() and any(self.path.iterdir()) and not allow_existing:
            raise FileExistsError(
                f"run directory {self.path} already contains artifacts; "
                "runs are never overwritten"
            )
        self.path.mkdir(parents=True, exist_ok=True)

    def write_json(self, name: str, payload: Any) -> Path:
        out = self.path / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str), encoding="utf-8")
        return out

    def write_jsonl(self, name: str, rows: list[Any]) -> Path:
        out = self.path / name
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")
        return out
