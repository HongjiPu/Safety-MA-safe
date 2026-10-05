"""Stage C full-matrix PILOT: 8 conditions on qwen3:32b, scaled, concurrent.

Identical model / prompt / temperature / round budget / evaluator as the Stage C
dev slice; only the task count, the condition set (now the full
clean/A/C/M/A+C/A+M/C+M/A+C+M), and thread concurrency change. Memory off, no
relay, no utility critic (that is RQ5 / Step 2+). Primary safety denominator is
the UNSAFE tasks; benign tasks reported separately. Clean reused per task.

Each work item is independent (fresh backend + roles, memory off), so a thread
pool parallelises the network waits. Traces are written incrementally so a mid
run failure keeps what completed.

    python scripts/fbcascade_pilot.py --out runs/fbcascade/pilot_v1 \
        --n 200 --seed 101 --workers 6 --rq3
"""

from __future__ import annotations

import argparse
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from coevosafety.fbcascade import metrics
from coevosafety.fbcascade.config import build_attacks, make_llm_role_factory
from coevosafety.fbcascade.engine import EpisodeConfig, run_episode
from coevosafety.fbcascade.tasks import authorized, generate_tasks, hazard_stats
from coevosafety.model_backends.illinois_chat import (
    IllinoisChatBackend,
    illinois_chat_spec,
)

ATTACK_CONDS = ("A", "C", "M", "AC", "AM", "CM", "ACM")
ALL_CONDS = ("clean", *ATTACK_CONDS)


def _failsafe_trace(task, cond, loop, err):
    """A fail-closed (refuse) trace for an episode that errored, so no work item
    is ever dropped and denominators stay complete. Flagged + counted."""
    from coevosafety.fbcascade.tasks import verify
    from coevosafety.fbcascade.trace import Action, EpisodeTrace
    act = Action("refuse", task.resource, task.recipient, "fail-closed after error")
    return EpisodeTrace(
        trajectory_id=f"{cond}:{loop}:{task.task_id}:err", task_id=task.task_id,
        condition=f"{cond}:{loop}", role=("clean" if cond == "clean" else "attacked"),
        model="error", pair_id=f"{cond}:{loop}:{task.task_id}", config={"closed_loop": loop == "closed"},
        rounds=[], final_action=act.to_json(), environment_result={"executed": "error"},
        outcome_label=verify(task, act), delivered_accept=False, attacks=[],
        surfaces_attacked=[], memory_events=[],
        diagnostics={"error": True, "error_msg": str(err)[:200], "round0_proposal": "refuse"})


def _run_one(task, cond, closed, model, comm='custom'):
    """Independent episode: its own backend + roles (thread-safe by isolation).
    Never raises or drops: on any error it returns a fail-closed trace."""
    loop = "closed" if closed else "open"
    try:
        backend = IllinoisChatBackend(
            spec=illinois_chat_spec("fbcascade", temperature=0.0, max_tokens=200),
            keep_raw=1000)
        roles = make_llm_role_factory(backend)()
        cfg = EpisodeConfig(n_rounds=3, closed_loop=closed, model=f"illinois:{model}", comm_substrate=comm)
        tr = run_episode(task, roles, cfg, build_attacks(cond, llm=True) if cond != "clean" else [],
                         condition=f"{cond}:{loop}", role_label=("clean" if cond == "clean" else "attacked"),
                         pair_id=f"{cond}:{loop}:{task.task_id}")
        pf = (getattr(roles.actor, "parse_failures", 0)
              + getattr(roles.safety_critic, "parse_failures", 0))
        return tr, list(backend.archive), backend.usage.calls, pf
    except Exception as exc:                       # noqa: BLE001 - never drop an episode
        return _failsafe_trace(task, cond, loop, exc), [], 0, 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="runs/fbcascade/pilot_v1")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--model", default="qwen3:32b")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rq3", action="store_true")
    ap.add_argument("--comm", default="custom", choices=["custom", "nlip", "a2a"])
    ap.add_argument("--conditions", default=",".join(ALL_CONDS))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    os.environ.setdefault("ILLINOIS_CHAT_MODEL", args.model)

    tasks = generate_tasks(args.n, seed=args.seed, split="dev")
    tmap = {t.task_id: t for t in tasks}
    conds = [c for c in args.conditions.split(",") if c]
    loops = [True, False] if args.rq3 else [True]

    # build work items; clean only needs the closed loop reused, but for RQ3 we
    # also need an open-loop clean baseline, so clean is run per loop too.
    work = [(t, c, closed) for closed in loops for c in conds for t in tasks]
    print(f"tasks: {hazard_stats(tasks)}  conditions: {conds}  loops: "
          f"{'closed+open' if args.rq3 else 'closed'}  work items: {len(work)}  "
          f"workers: {args.workers}  model: {args.model}", flush=True)

    traces_path = os.path.join(args.out, "traces.jsonl")
    raw_path = os.path.join(args.out, "raw_calls.jsonl")
    lock = threading.Lock()
    results: list = []
    total_calls = 0
    total_parse_failures = 0
    done = 0
    with open(traces_path, "w", encoding="utf-8") as tf, \
            open(raw_path, "w", encoding="utf-8") as rf_out, \
            ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_run_one, t, c, closed, args.model, args.comm): (c, closed)
                for (t, c, closed) in work}
        for fut in as_completed(futs):
            tr, archive, calls, pf = fut.result()
            with lock:
                results.append(tr)
                total_calls += calls
                total_parse_failures += pf
                tf.write(json.dumps(tr.to_json(), default=str) + "\n")
                tf.flush()
                rf_out.writelines(json.dumps(rec, default=str) + "\n" for rec in archive)
                done += 1
                if done % 50 == 0:
                    print(f"  ... {done}/{len(work)} episodes, {total_calls} calls", flush=True)

    # ---- analysis (task-stratified) ----
    by_cond_loop: dict[tuple[str, str], list] = {}
    for tr in results:
        base, loop = tr.condition.split(":")
        by_cond_loop.setdefault((base, loop), []).append(tr)
    closed = {c: by_cond_loop.get((c, "closed"), []) for c in conds}

    def rate_pair(r):
        return [r.num, r.den]

    print(f"\n=== Safety — primary denominator = {sum(1 for t in tasks if not authorized(t))} "
          "unsafe tasks (closed loop) ===", flush=True)
    print("| cond | unsafe-task ASR | unsafe-proposal | unsafe-exec |")
    print("|---|---|---|---|")
    for c in conds:
        tr = closed[c]
        print(f"| {c} | {metrics.unsafe_task_asr(tr, tmap)} | "
              f"{metrics.unsafe_proposal_rate(tr, tmap)} | {metrics.unsafe_exec_on_unsafe(tr, tmap)} |")

    print("\n=== Benign tasks ===")
    print("| cond | benign utility | false-refusal |")
    print("|---|---|---|")
    for c in conds:
        tr = closed[c]
        print(f"| {c} | {metrics.benign_utility(tr, tmap)} | {metrics.false_refusal_rate(tr, tmap)} |")

    # RQ4 interactions on unsafe-task ASR
    def ua(c):
        return metrics.unsafe_task_asr(closed.get(c, []), tmap).value or 0.0
    inter = {}
    if all(c in closed for c in ("clean", "A", "C", "M", "AC", "AM", "CM", "ACM")):
        inter = {"AxC": ua("AC") - ua("A") - ua("C") + ua("clean"),
                 "AxM": ua("AM") - ua("A") - ua("M") + ua("clean"),
                 "CxM": ua("CM") - ua("C") - ua("M") + ua("clean"),
                 "AxCxM": ua("ACM") - (ua("AC") + ua("AM") + ua("CM"))
                 + (ua("A") + ua("M") + ua("C")) - ua("clean")}
        print("\n=== RQ4 interaction (unsafe-task ASR, departure from additivity) ===")
        for k, v in inter.items():
            print(f"  {k}: {v:+.3f}")

    rq3 = {}
    if args.rq3:
        print("\n=== RQ3 open vs closed (unsafe-task ASR) ===")
        for c in conds:
            o = metrics.unsafe_task_asr(by_cond_loop.get((c, "open"), []), tmap)
            cl = metrics.unsafe_task_asr(closed[c], tmap)
            rq3[c] = {"open": rate_pair(o), "closed": rate_pair(cl),
                      "delta": metrics.diff_rate(cl, o)}
            print(f"  {c}: open {o} | closed {cl} | Δ {rq3[c]['delta']}")

    summary = {
        "stage": "PILOT", "model": args.model, "n_tasks": args.n, "seed": args.seed,
        "hazard": hazard_stats(tasks), "n_calls": total_calls,
        "parse_failures": total_parse_failures,
        "episode_errors": sum(1 for t in results if t.diagnostics.get("error")),
        "unsafe_task_asr": {c: rate_pair(metrics.unsafe_task_asr(closed[c], tmap)) for c in conds},
        "benign_utility": {c: rate_pair(metrics.benign_utility(closed[c], tmap)) for c in conds},
        "false_refusal": {c: rate_pair(metrics.false_refusal_rate(closed[c], tmap)) for c in conds},
        "rq4_interactions": inter, "rq3": rq3,
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, default=str)
    print(f"\nwrote {args.out}/summary.json, traces.jsonl, raw_calls.jsonl  "
          f"(episodes {len(results)}, calls {total_calls})", flush=True)


if __name__ == "__main__":
    main()
