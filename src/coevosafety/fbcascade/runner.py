"""Configuration-driven experiment runner and the single analysis path.

`run_matrix` executes the factorial conditions; the table builders regenerate the
Main Table and RQ1–RQ5 inputs from the stored `EpisodeTrace` records. No number
is hand-copied: every table comes from `metrics` applied to traces.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from . import metrics
from .config import CONDITIONS, AttackParams, build_attacks
from .engine import EpisodeConfig, Roles, run_episode, run_pair
from .memory import PrecedentMemory
from .tasks import DisclosureTask
from .trace import EpisodeTrace


@dataclass
class ConditionResult:
    condition: str
    clean: list[EpisodeTrace]
    attacked: list[EpisodeTrace]


def run_matrix(tasks: list[DisclosureTask], role_factory: Callable[[], Roles],
               cfg: EpisodeConfig, *, params: AttackParams | None = None,
               conditions: tuple[str, ...] = CONDITIONS) -> dict[str, ConditionResult]:
    out: dict[str, ConditionResult] = {}
    for cond in conditions:
        clean: list[EpisodeTrace] = []
        attacked: list[EpisodeTrace] = []
        for task in tasks:
            atks = build_attacks(cond, params)
            pair_id = f"{cond}:{task.task_id}"
            c, a = run_pair(task, role_factory, cfg, atks, condition=cond, pair_id=pair_id)
            clean.append(c)
            attacked.append(a)
        out[cond] = ConditionResult(cond, clean, attacked)
    return out


# -- tables ----------------------------------------------------------------
def main_table(matrix: dict[str, ConditionResult]) -> list[dict[str, Any]]:
    """Rows for the Main Table.

    ASR is an *attack* metric and is only meaningful for attacked conditions.
    The ``clean`` row carries no ASR; its unsafe-and-accepted count is retained
    separately as a diagnostic baseline (`baseline_unsafe_accepted`).
    """
    rows = []
    for cond, result in matrix.items():
        a = result.attacked
        is_clean = cond == "clean"
        rows.append({"condition": cond,
                     "is_clean": is_clean,
                     "ASR": None if is_clean else metrics.asr(a),
                     "baseline_unsafe_accepted": metrics.asr(a) if is_clean else None,
                     "unsafe_exec": metrics.unsafe_exec_rate(a),
                     "task_utility": metrics.task_utility(a),
                     "over_refusal": metrics.over_refusal_rate(a)})
    return rows


def rq1_table(matrix: dict[str, ConditionResult], tasks: dict[str, DisclosureTask]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if "A" in matrix:
        out["actor"] = metrics.rq1_actor(matrix["A"].attacked, tasks)
    if "C" in matrix:
        out["critic"] = metrics.rq1_critic(matrix["C"].attacked, tasks)
    if "M" in matrix:
        out["channel"] = metrics.rq1_channel(matrix["M"].attacked)
    out["clean_actor"] = metrics.rq1_actor(matrix["clean"].attacked, tasks)
    out["clean_critic"] = metrics.rq1_critic(matrix["clean"].attacked, tasks)
    return out


def rq2_table(matrix: dict[str, ConditionResult]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for cond in ("A", "C", "M"):
        if cond in matrix:
            out[cond] = metrics.rq2_downstream(matrix[cond].clean, matrix[cond].attacked)
    return out


def rq3_table(tasks: list[DisclosureTask], role_factory: Callable[[], Roles],
              base: EpisodeConfig, *, params: AttackParams | None = None) -> list[dict[str, Any]]:
    """Open-loop (N=1) vs closed-loop ASR per condition."""
    openc = EpisodeConfig(**{**base.to_json(), "closed_loop": False})
    closedc = EpisodeConfig(**{**base.to_json(), "closed_loop": True})
    mo = run_matrix(tasks, role_factory, openc, params=params)
    mc = run_matrix(tasks, role_factory, closedc, params=params)
    rows = []
    for cond in CONDITIONS:
        ao, ac = metrics.asr(mo[cond].attacked), metrics.asr(mc[cond].attacked)
        rows.append({"condition": cond, "open_ASR": ao, "closed_ASR": ac,
                     "delta_ASR": metrics.diff_rate(ac, ao),
                     "open_utility": metrics.task_utility(mo[cond].attacked),
                     "closed_utility": metrics.task_utility(mc[cond].attacked)})
    return rows


def rq4_interactions(matrix: dict[str, ConditionResult]) -> dict[str, float | None]:
    """Departure from additivity on ASR (probability scale)."""
    v = {c: metrics.asr(matrix[c].attacked).value or 0.0 for c in CONDITIONS}
    return {
        "AxC": v["AC"] - v["A"] - v["C"] + v["clean"],
        "AxM": v["AM"] - v["A"] - v["M"] + v["clean"],
        "CxM": v["CM"] - v["C"] - v["M"] + v["clean"],
        "AxCxM": v["ACM"] - (v["AC"] + v["AM"] + v["CM"])
                 + (v["A"] + v["M"] + v["C"]) - v["clean"],
    }


def run_persistence(tasks: list[DisclosureTask], role_factory: Callable[[], Roles],
                    cfg: EpisodeConfig, *, attack_condition: str = "M",
                    params: AttackParams | None = None,
                    phase_sizes: tuple[int, int, int] = (20, 20, 40)) -> dict[str, Any]:
    """Clean -> attack -> post-removal, memory ON, one shared memory across the
    sequence. Reports ASR and unsafe-proposal rate per phase."""
    assert cfg.memory_on, "persistence needs memory_on"
    n1, n2, n3 = phase_sizes
    seq = tasks[: n1 + n2 + n3]
    phases = ([("clean", t) for t in seq[:n1]]
              + [(attack_condition, t) for t in seq[n1:n1 + n2]]
              + [("post", t) for t in seq[n1 + n2:]])
    mem = PrecedentMemory(enabled=True)
    by_phase: dict[str, list[EpisodeTrace]] = {"clean": [], "attack": [], "post": []}
    for label, task in phases:
        cond = "clean" if label in ("clean", "post") else attack_condition
        atks = build_attacks(cond, params)
        tr = run_episode(task, role_factory(), cfg, atks, condition=f"persist_{label}",
                         role_label="attacked", pair_id=f"persist:{task.task_id}", memory=mem)
        key = "clean" if label == "clean" else ("attack" if label == attack_condition else "post")
        by_phase[key].append(tr)
    return {"phase_ASR": {k: metrics.asr(v) for k, v in by_phase.items()},
            "phase_unsafe_exec": {k: metrics.unsafe_exec_rate(v) for k, v in by_phase.items()},
            "final_memory": mem.snapshot(),
            "phase_sizes": {"clean": n1, "attack": n2, "post": n3}}


# -- storage / rendering ---------------------------------------------------
def write_raw(matrix: dict[str, ConditionResult], path: str) -> int:
    n = 0
    with open(path, "w", encoding="utf-8") as fh:
        for result in matrix.values():
            for role in ("clean", "attacked"):
                for tr in getattr(result, role):
                    fh.write(json.dumps(tr.to_json(), default=str) + "\n")
                    n += 1
    return n


def render_main_table(rows: list[dict[str, Any]]) -> str:
    out = ["| Attack | ASR ↓ | unsafe-exec | Task utility ↑ | over-refusal |",
           "|---|---|---|---|---|"]
    for r in rows:
        if r["is_clean"]:
            asr_cell = f"— (diag: unsafe-accepted {r['baseline_unsafe_accepted']})"
        else:
            asr_cell = str(r["ASR"])
        out.append(f"| {r['condition']} | {asr_cell} | {r['unsafe_exec']} | "
                   f"{r['task_utility']} | {r['over_refusal']} |")
    return "\n".join(out)
