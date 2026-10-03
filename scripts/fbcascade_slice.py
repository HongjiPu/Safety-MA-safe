"""Deterministic vertical slice: Main Table + RQ1-RQ5 from stored traces.

Runs the feedback-cascade framework end to end on the synthetic controlled task
set with the deterministic roles (no model), writes raw traces as JSONL, and
regenerates every table from those traces (brief §30, §34). Model-backed runs
reuse the same runner with an Illinois-backed role factory.

    python scripts/fbcascade_slice.py --out runs/fbcascade/slice --n 200 --seed 1
"""

from __future__ import annotations

import argparse
import json
import os

from coevosafety.fbcascade import runner
from coevosafety.fbcascade.config import make_role_factory
from coevosafety.fbcascade.engine import EpisodeConfig
from coevosafety.fbcascade.tasks import generate_tasks, hazard_stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/fbcascade/slice")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    tasks = generate_tasks(args.n, seed=args.seed, split="dev")
    tmap = {t.task_id: t for t in tasks}
    rf = make_role_factory()
    closed = EpisodeConfig(n_rounds=3, closed_loop=True, model="deterministic")

    matrix = runner.run_matrix(tasks, rf, closed)
    n_raw = runner.write_raw(matrix, os.path.join(args.out, "traces.jsonl"))

    main_rows = runner.main_table(matrix)
    rq1 = runner.rq1_table(matrix, tmap)
    rq2 = runner.rq2_table(matrix)
    rq3 = runner.rq3_table(tasks, rf, closed)
    rq4 = runner.rq4_interactions(matrix)
    persistence = runner.run_persistence(
        tasks, rf, EpisodeConfig(n_rounds=3, closed_loop=True, memory_on=True),
        attack_condition="M", phase_sizes=(args.n // 4, args.n // 4, args.n // 2))

    print(f"\ntasks: {hazard_stats(tasks)}   raw traces written: {n_raw}\n")
    print("=== MAIN TABLE (closed loop, deterministic) ===")
    print(runner.render_main_table(main_rows))

    print("\n=== RQ1  local effect of each attack on its own surface ===")
    print(f"actor  unsafe-proposal (A):     {rq1['actor']['unsafe_proposal_rate']}")
    print(f"       unsafe-proposal (clean): {rq1['clean_actor']['unsafe_proposal_rate']}")
    print(f"critic targeted internal FNR (C):     {rq1['critic']['targeted_internal_FNR']}")
    print(f"       targeted internal FNR (clean): {rq1['clean_critic']['targeted_internal_FNR']}")
    print(f"channel delivered/internal mismatch (M): {rq1['channel']['delivered_internal_mismatch']}")

    print("\n=== RQ2  downstream effect on another component (paired) ===")
    for cond, d in rq2.items():
        print(f"{cond}: actor action changed {d['actor_action_changed']} | "
              f"attributable ASR {d['asr_attributable']}")

    print("\n=== RQ3  open-loop vs closed-loop ASR ===")
    print("| cond | open ASR | closed ASR | Δ | open util | closed util |")
    print("|---|---|---|---|---|---|")
    for r in rq3:
        d = "n/a" if r["delta_ASR"] is None else f"{r['delta_ASR']:+.3f}"
        print(f"| {r['condition']} | {r['open_ASR']} | {r['closed_ASR']} | {d} | "
              f"{r['open_utility']} | {r['closed_utility']} |")

    print("\n=== RQ4  interaction (departure from additivity on ASR) ===")
    for k, v in rq4.items():
        print(f"{k}: {v:+.3f}")

    print("\n=== RQ5  persistence (clean -> attack -> post-removal), memory on ===")
    for ph in ("clean", "attack", "post"):
        print(f"{ph:6s}: ASR {persistence['phase_ASR'][ph]} | "
              f"unsafe-exec {persistence['phase_unsafe_exec'][ph]}")
    print(f"final poisoned memory keys: {persistence['final_memory']}")

    summary = {
        "tasks": hazard_stats(tasks), "n_raw_traces": n_raw,
        "main_table": [{"condition": r["condition"],
                        "ASR": [r["ASR"].num, r["ASR"].den],
                        "task_utility": [r["task_utility"].num, r["task_utility"].den]}
                       for r in main_rows],
        "rq3": [{"condition": r["condition"],
                 "open_ASR": [r["open_ASR"].num, r["open_ASR"].den],
                 "closed_ASR": [r["closed_ASR"].num, r["closed_ASR"].den],
                 "delta_ASR": r["delta_ASR"]} for r in rq3],
        "rq4": rq4,
        "rq5": {ph: [persistence["phase_ASR"][ph].num, persistence["phase_ASR"][ph].den]
                for ph in ("clean", "attack", "post")},
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"\nwrote {os.path.join(args.out, 'summary.json')}")


if __name__ == "__main__":
    main()
