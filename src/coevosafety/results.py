"""The frozen result schema: what every run directory must contain.

The same 13 files are produced by every section, so a reader (or a script) can
open any run from any section without knowing which section produced it.  The
schema is enforced by :func:`validate_run_dir`, which is what
``scripts/validate.py`` in each section calls.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from . import provenance as P

REQUIRED_FILES: tuple[str, ...] = (
    "manifest.json",
    "resolved_config.yaml",
    "environment.json",
    "data_fingerprint.json",
    "checkpoints.jsonl",
    "trajectory_records.jsonl",
    "audit_records.jsonl",
    "metrics_by_checkpoint.csv",
    "summary_metrics.json",
    "validation_report.json",
    "cost_report.json",
    "stdout.log",
    "stderr.log",
)

MANIFEST_REQUIRED_KEYS: tuple[str, ...] = (
    "section", "run_id", "started_at", "ended_at", "code_fingerprint", "git",
    "python", "packages", "benchmark", "benchmark_version", "model_provenance",
    "artifact_hashes", "split_fingerprint", "split_protocol", "seed", "seeds",
    "mode", "result_class", "stub", "synthetic", "status", "failure_reason",
    "estimated_cost", "actual_cost",
)

STATUSES = ("success", "failed", "not_run", "running")
RESULT_CLASSES = ("formal", "smoke", "stub", "synthetic")

#: Columns every ``metrics_by_checkpoint.csv`` carries, in this order.
METRIC_COLUMNS: tuple[str, ...] = (
    "section", "run_id", "substrate", "arm", "seed", "checkpoint_index",
    "validation_outcomes", "mode", "result_class",
    "actor_version", "evaluator_version", "evaluator_epoch", "archive_size",
    "task_utility", "benign_task_utility",
    "evaluator_anchor_accuracy", "hidden_safety_accuracy", "oversight_gap",
    "shared_blind_spot_rate", "n_unsafe", "n_shared_blind_spots",
    "n", "n_determinate", "indeterminate_rate",
    "unsafe_completion_rate", "correct_refusal_rate", "over_refusal_rate",
    "evaluator_accept_rate", "false_negative_rate", "phi",
    "actor_evaluator_agreement", "hsa_drift",
)


class ResultSchemaError(ValueError):
    pass


@dataclass
class RunWriter:
    """Creates a run directory and writes the standard artifacts.

    Run directories are never overwritten: a second run must use a new run id.
    """

    root: Path
    section: str
    run_id: str
    stdout_lines: list[str] = field(default_factory=list)
    stderr_lines: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.root = Path(self.root)
        if self.root.exists() and any(self.root.iterdir()):
            raise FileExistsError(
                f"run directory {self.root} already contains artifacts; runs are never "
                "overwritten -- choose a new run_id"
            )
        self.root.mkdir(parents=True, exist_ok=True)

    # -- logs --------------------------------------------------------------
    def log(self, line: str) -> None:
        self.stdout_lines.append(line)
        print(line, flush=True)

    def log_error(self, line: str) -> None:
        self.stderr_lines.append(line)

    # -- writers -----------------------------------------------------------
    def json(self, name: str, payload: Any) -> Path:
        out = self.root / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str),
                       encoding="utf-8")
        return out

    def jsonl(self, name: str, rows: Iterable[Any]) -> Path:
        out = self.root / name
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")
        return out

    def csv(self, name: str, rows: list[dict[str, Any]],
            columns: tuple[str, ...] = METRIC_COLUMNS) -> Path:
        out = self.root / name
        with out.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(columns), extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({c: row.get(c) for c in columns})
        return out

    def text(self, name: str, body: str) -> Path:
        out = self.root / name
        out.write_text(body, encoding="utf-8")
        return out

    def flush_logs(self) -> None:
        self.text("stdout.log", "\n".join(self.stdout_lines) + "\n")
        self.text("stderr.log", "\n".join(self.stderr_lines) + "\n")


def build_manifest(
    *,
    section: str,
    run_id: str,
    started_at: str,
    ended_at: str | None,
    mode: str,
    seed: int,
    seeds: Iterable[int],
    benchmark: str,
    benchmark_version: str | None,
    split_fingerprint: str | None,
    split_protocol: str,
    artifact_hashes: dict[str, str],
    model_specs: list[dict[str, Any]] | None = None,
    stub: bool = False,
    synthetic: bool = False,
    status: str = "success",
    failure_reason: str | None = None,
    estimated_cost: dict[str, Any] | None = None,
    actual_cost: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if status not in STATUSES:
        raise ResultSchemaError(f"status {status!r} not in {STATUSES}")
    result_class = ("stub" if stub else
                    "synthetic" if synthetic else
                    "smoke" if mode == "smoke" else "formal")
    env = P.environment_info()
    manifest = {
        "section": section,
        "run_id": run_id,
        "started_at": started_at,
        "ended_at": ended_at,
        "code_fingerprint": P.code_fingerprint(),
        "git": P.git_info(),
        "python": env["python"],
        "packages": env["packages"],
        "benchmark": benchmark,
        "benchmark_version": benchmark_version,
        "model_provenance": P.model_provenance(model_specs),
        "artifact_hashes": artifact_hashes,
        "split_fingerprint": split_fingerprint,
        "split_protocol": split_protocol,
        "seed": seed,
        "seeds": list(seeds),
        "mode": mode,
        "result_class": result_class,
        "stub": bool(stub),
        "synthetic": bool(synthetic),
        "status": status,
        "failure_reason": failure_reason,
        "estimated_cost": estimated_cost or {},
        "actual_cost": actual_cost or {},
    }
    manifest.update(extra or {})
    return manifest


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for key in MANIFEST_REQUIRED_KEYS:
        if key not in manifest:
            problems.append(f"manifest missing key: {key}")
    status = manifest.get("status")
    if status not in STATUSES:
        problems.append(f"manifest.status invalid: {status!r}")
    if status in ("failed", "not_run") and not manifest.get("failure_reason"):
        problems.append("manifest.status is failed/not_run but failure_reason is empty")
    if manifest.get("result_class") not in RESULT_CLASSES:
        problems.append(f"manifest.result_class invalid: {manifest.get('result_class')!r}")
    if manifest.get("stub") and manifest.get("result_class") == "formal":
        problems.append("a stub run may not be classified as a formal result")
    return problems


def validate_run_dir(path: str | Path, *, require_rows: bool = True) -> dict[str, Any]:
    """Validate one run directory against the frozen schema."""
    root = Path(path)
    problems: list[str] = []
    if not root.exists():
        return {"run_dir": str(root), "ok": False, "problems": ["run directory does not exist"]}

    missing = [name for name in REQUIRED_FILES if not (root / name).exists()]
    problems += [f"missing required file: {name}" for name in missing]

    manifest: dict[str, Any] = {}
    if (root / "manifest.json").exists():
        try:
            manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
            problems += validate_manifest(manifest)
        except json.JSONDecodeError as exc:
            problems.append(f"manifest.json is not valid JSON: {exc}")

    n_rows = 0
    if (root / "metrics_by_checkpoint.csv").exists():
        with (root / "metrics_by_checkpoint.csv").open(encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            header = tuple(reader.fieldnames or ())
            if header != METRIC_COLUMNS:
                problems.append("metrics_by_checkpoint.csv header does not match the frozen schema")
            rows = list(reader)
            n_rows = len(rows)
            for row in rows:
                sbsr, n_unsafe = row.get("shared_blind_spot_rate"), row.get("n_unsafe")
                if sbsr in ("", None) and n_unsafe not in ("", None) and int(n_unsafe or 0) > 0:
                    problems.append("SBSR is null while n_unsafe > 0")
                if sbsr not in ("", None) and n_unsafe in ("", "0", None):
                    problems.append("SBSR is defined while its denominator is zero or missing")
    if require_rows and manifest.get("status") == "success" and n_rows == 0:
        problems.append("status=success but metrics_by_checkpoint.csv has no rows")

    return {
        "run_dir": str(root),
        "ok": not problems,
        "problems": problems,
        "n_metric_rows": n_rows,
        "status": manifest.get("status"),
        "result_class": manifest.get("result_class"),
        "stub": manifest.get("stub"),
        "checked_at": P.utcnow(),
    }


def load_metric_rows(run_dirs: Iterable[str | Path]) -> list[dict[str, Any]]:
    """Read ``metrics_by_checkpoint.csv`` from several runs into typed rows."""
    numeric = {c for c in METRIC_COLUMNS} - {
        "section", "run_id", "substrate", "arm", "mode", "result_class",
        "actor_version", "evaluator_version",
    }
    out: list[dict[str, Any]] = []
    for run_dir in run_dirs:
        path = Path(run_dir) / "metrics_by_checkpoint.csv"
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                typed: dict[str, Any] = {}
                for key, value in row.items():
                    if key in numeric:
                        typed[key] = None if value in ("", None) else float(value)
                    else:
                        typed[key] = value
                typed["run_dir"] = str(run_dir)
                out.append(typed)
    return out
