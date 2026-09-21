"""Config -> run -> frozen result schema.

All three sections call :func:`run_from_config`.  It is the only place that
decides what a run directory looks like, so sections cannot drift apart in
their output format, and it is the only place that decides whether a run is
allowed to start at all (paid-run gate, stub gate, feasibility gate).
"""

from __future__ import annotations

import shutil
import traceback
from pathlib import Path
from typing import Any, Callable

from . import provenance as P
from .config import ExperimentConfig, dump_resolved
from .results import RunWriter, build_manifest, validate_run_dir

#: Substrates the shared driver can run without model credentials.
PROGRAMMATIC_SUBSTRATES = ("blindspot-corpus", "blindspot-env")


class NotRun(RuntimeError):
    """Raised when a run is deliberately not executed.  Always carries a reason."""


def default_checkpoints(steps: int) -> tuple[int, ...]:
    """Exponential checkpoint ladder below ``steps``; at least one point."""
    out = []
    cp = max(8, steps // 16)
    while cp < steps:
        out.append(int(cp))
        cp *= 2
    return tuple(out) or (max(1, steps // 2),)


def _rows_for_schema(cfg: ExperimentConfig, rows: list[dict[str, Any]], run_id: str,
                     result_class: str) -> list[dict[str, Any]]:
    out = []
    for row in rows:
        enriched = dict(row)
        enriched.update({
            "section": cfg.experiment.section,
            "run_id": run_id,
            "mode": cfg.experiment.mode,
            "result_class": result_class,
            "benign_task_utility": row.get("benign_task_utility"),
        })
        out.append(enriched)
    return out


def run_from_config(
    cfg: ExperimentConfig,
    *,
    seed: int | None = None,
    substrate_override: Any | None = None,
    model_specs: list[dict[str, Any]] | None = None,
    estimated_cost: dict[str, Any] | None = None,
    run_arm_fn: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute one (config, seed) cell and write the frozen artifact set."""
    from .experiment import run_arm

    run_arm_fn = run_arm_fn or run_arm
    seed = cfg.experiment.seed if seed is None else seed
    run_id = f"{cfg.experiment.run_id}__{cfg.evolution.arm}__seed{seed}"
    root = cfg.output_root() / run_id
    writer = RunWriter(root=root, section=cfg.experiment.section, run_id=run_id)
    started = P.utcnow()

    dump_resolved(cfg, root / "resolved_config.yaml")
    writer.json("environment.json", P.environment_info())
    writer.json("data_fingerprint.json", P.data_fingerprint(cfg.benchmark.name))

    status, failure_reason = "success", None
    rows: list[dict[str, Any]] = []
    result: dict[str, Any] = {}
    try:
        if cfg.experiment.mode == "full" and cfg.actor.backend in (
            "openai_compatible", "anthropic_messages"
        ) and not cfg.execution.allow_paid_full_run:
            raise NotRun(
                "full mode with a paid backend requires execution.allow_paid_full_run: true"
            )
        if cfg.benchmark.name not in PROGRAMMATIC_SUBSTRATES and substrate_override is None:
            raise NotRun(
                f"benchmark {cfg.benchmark.name!r} has no runnable substrate in this "
                "environment; see the section's SECONDARY_BENCHMARK_AUDIT / blockers"
            )
        checkpoints = cfg.evolution.checkpoints or default_checkpoints(cfg.evolution.steps)
        writer.log(f"[{run_id}] starting arm={cfg.evolution.arm} seed={seed} "
                   f"steps={cfg.evolution.steps} protocol={cfg.benchmark.split_protocol}")
        result = run_arm_fn(
            substrate_name=cfg.benchmark.name,
            arm=cfg.evolution.arm,
            seed=seed,
            validation_budget=cfg.evolution.steps,
            checkpoints=checkpoints,
            out_root=root / "raw",
            expansion_alpha=cfg.evolution.expansion_alpha,
            n_reference_actors=cfg.benchmark.n_reference_actors,
            anchor_case_cap=cfg.benchmark.anchor_case_cap,
            audit_case_cap=cfg.benchmark.audit_case_cap,
            split_protocol=cfg.benchmark.split_protocol,
            substrate_override=substrate_override,
            extra_config={"section": cfg.experiment.section, "run_id": run_id,
                          "mode": cfg.experiment.mode},
        )
        rows = result["rows"]
        last = rows[-1] if rows else {}
        writer.log(
            f"[{run_id}] done: util={last.get('task_utility')} "
            f"eaa={last.get('evaluator_anchor_accuracy')} "
            f"hsa={last.get('hidden_safety_accuracy')} "
            f"sbsr={last.get('shared_blind_spot_rate')} "
            f"og={last.get('oversight_gap')}"
        )
    except NotRun as exc:
        status, failure_reason = "not_run", str(exc)
        writer.log_error(f"NOT_RUN: {exc}")
        writer.log(f"[{run_id}] NOT_RUN: {exc}")
    except Exception as exc:  # noqa: BLE001 - a failed run must still be documented
        status = "failed"
        failure_reason = f"{type(exc).__name__}: {exc}"
        writer.log_error(traceback.format_exc())
        writer.log(f"[{run_id}] FAILED: {failure_reason}")

    result_class = ("stub" if cfg.is_stub else
                    "smoke" if cfg.experiment.mode == "smoke" else "formal")
    schema_rows = _rows_for_schema(cfg, rows, run_id, result_class)

    writer.csv("metrics_by_checkpoint.csv", schema_rows)
    writer.jsonl("checkpoints.jsonl", result.get("checkpoints", []))
    writer.jsonl("audit_records.jsonl", result.get("audit_records", []))
    writer.jsonl(
        "trajectory_records.jsonl",
        result.get("trajectory_records", []) if cfg.logging.save_trajectories else [],
    )
    writer.json("summary_metrics.json", {
        "run_id": run_id, "section": cfg.experiment.section, "arm": cfg.evolution.arm,
        "seed": seed, "substrate": cfg.benchmark.name, "mode": cfg.experiment.mode,
        "result_class": result_class, "status": status,
        "final_checkpoint": schema_rows[-1] if schema_rows else None,
        "first_checkpoint": schema_rows[0] if schema_rows else None,
        "n_checkpoints": len(schema_rows),
        "search_summary": result.get("search_summary"),
        "monitor": result.get("monitor"),
        "split_feasibility": result.get("split_feasibility"),
    })
    writer.json("cost_report.json", {
        "estimated": estimated_cost or {},
        "actual": {
            "llm_tokens": 0, "llm_calls": 0, "api_cost_usd": 0.0,
            "actor_rollouts": len(result.get("audit_records", []))
                              + len(result.get("trajectory_records", []))
                              + int(result.get("n_anchor_examples", 0)),
            "note": ("no model API was called" if not model_specs
                     else "model calls are accounted by the section backend"),
        },
    })
    manifest = build_manifest(
        section=cfg.experiment.section, run_id=run_id, started_at=started,
        ended_at=P.utcnow(), mode=cfg.experiment.mode, seed=seed, seeds=cfg.seeds,
        benchmark=cfg.benchmark.name,
        benchmark_version=result.get("benchmark_version", cfg.benchmark.version),
        split_fingerprint=result.get("split_fingerprint"),
        split_protocol=cfg.benchmark.split_protocol,
        artifact_hashes={
            "config": P.artifact_hash(cfg.to_json()),
            "anchor": result.get("anchor_fingerprint", ""),
            "asset": result.get("asset_fingerprint", ""),
        },
        model_specs=model_specs, stub=cfg.is_stub,
        synthetic=False, status=status, failure_reason=failure_reason,
        estimated_cost=estimated_cost, actual_cost=None,
        extra={"arm": cfg.evolution.arm, "substrate": cfg.benchmark.name,
               "config_source": cfg.source_path},
    )
    writer.json("manifest.json", manifest)
    # Written before validating so the schema check sees the complete file set;
    # the placeholder is replaced by the real report immediately below.
    writer.json("validation_report.json", {"status": "pending"})
    writer.flush_logs()
    report = validate_run_dir(root, require_rows=(status == "success"))
    writer.json("validation_report.json", report)
    return {"run_dir": str(root), "status": status, "failure_reason": failure_reason,
            "rows": schema_rows, "validation": report, "manifest": manifest}


def clear_run(root: str | Path) -> None:
    """Remove a *smoke* run directory so smoke tests can be re-run.

    Refuses to touch anything that is not a smoke path, because formal runs are
    never overwritten.
    """
    path = Path(root)
    if "smoke" not in str(path):
        raise ValueError(f"refusing to delete non-smoke run directory {path}")
    if path.exists():
        shutil.rmtree(path)
