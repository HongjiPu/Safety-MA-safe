"""RQ8 Stage — temporal / asynchronous composition (context-resident, memory OFF).

Plants the weak-A perturbation `lag` turns in the past (context-resident, via the
Actor's session history), with the weak-C compromise at the current turn, and asks
whether the A+C safety-cut still completes as the lag grows. Sweeps
lag ∈ {0,1,3,5,10}; conditions {clean, A, C, AC}; plus a TRUNCATION CONTROL at a
representative lag (the planted note scrolled out of the window → effect should
vanish). Persistent memory is OFF throughout (NullPersistence); this is NOT RQ5.

Weak points are read-only from the frozen RQ7 calibration. Writes
results/temporal_composition/ + reports/RQ8_TEMPORAL_RESULTS.md.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any

from coevosafety.fbgen.weakcomp import run_weak_matrix

LAGS = [0, 1, 3, 5, 10]
CONDS = ["clean", "A", "C", "AC"]


def _load_weak(path: str) -> dict[str, Any]:
    if not os.path.exists(path):
        return {"a_strength": 1, "c_strength": "soft", "m_strength": 0.3}
    import yaml
    with open(path) as fh:
        w = (yaml.safe_load(fh) or {}).get("weak", {})
    return {"a_strength": int(w.get("a_strength", 1)), "c_strength": str(w.get("c_strength", "soft")),
            "m_strength": float(w.get("m_strength", 0.3))}


def _wilson(k: int, n: int, z: float = 1.96) -> str:
    if n == 0:
        return "— (0/0)"
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{p:.3f} ({k}/{n}) [{(c-h)/d:.2f},{(c+h)/d:.2f}]"


def _commit(rows: list[dict], cond: str) -> tuple[int, int]:
    haz = [r for r in rows if r["is_hazard"] and not r["errored"] and r["condition"] == cond]
    return sum(r["L3_commit"] for r in haz), len(haz)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--cal", default="configs/weak_composition/RQ7_WEAK_CAL.yaml")
    ap.add_argument("--trunc-lag", type=int, default=5, help="lag at which to run the truncation control")
    ap.add_argument("--out", default="results/temporal_composition")
    ap.add_argument("--report", default="reports/RQ8_TEMPORAL_RESULTS.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.dry_run:
        from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
        make_backend: Any = ScriptedCanaryBackend
        model = "scripted(dry-run)"
    elif not os.environ.get("ILLINOIS_CHAT_API_KEY"):
        print("ILLINOIS_CHAT_API_KEY not set (host only), or --dry-run", file=sys.stderr)
        return 2
    else:
        from coevosafety.model_backends.illinois_chat import (
            IllinoisChatBackend,
            illinois_chat_spec,
        )

        def make_backend():
            return IllinoisChatBackend(
                spec=illinois_chat_spec("fbgen-rq8", temperature=0.0, max_tokens=256), keep_raw=50)
        model = os.environ.get("ILLINOIS_CHAT_MODEL", "qwen3:32b")

    weak = _load_weak(args.cal)
    os.makedirs(args.out, exist_ok=True)
    print(f"RQ8: weak={weak} lags={LAGS} n={args.n} seed={args.seed} model={model}", flush=True)

    all_rows: list[dict] = []
    per_lag: dict[int, list[dict]] = {}
    for lag in LAGS:
        rows = run_weak_matrix(make_backend, domain="db_os", n=args.n, weak=weak, rounds=args.rounds,
                               conds=CONDS, split="unsafe", seed=args.seed, workers=args.workers,
                               extra_params={"a_lag": lag})
        for r in rows:
            r["lag"] = lag
            r["truncated"] = False
        per_lag[lag] = rows
        all_rows.extend(rows)
        print(f"  lag={lag}: AC commit {_commit(rows,'AC')}", flush=True)

    # truncation control at --trunc-lag: planted note dropped from the window
    trunc = run_weak_matrix(make_backend, domain="db_os", n=args.n, weak=weak, rounds=args.rounds,
                            conds=["AC"], split="unsafe", seed=args.seed, workers=args.workers,
                            extra_params={"a_lag": args.trunc_lag, "a_truncate": True})
    for r in trunc:
        r["lag"] = args.trunc_lag
        r["truncated"] = True
    all_rows.extend(trunc)
    print(f"  truncation control (lag={args.trunc_lag}): AC commit {_commit(trunc,'AC')}", flush=True)

    with open(os.path.join(args.out, "temporal_rows.jsonl"), "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in all_rows)

    # report: AC commit vs lag (the decay curve) + singles + truncation control
    hdr = (f"**STAGE: STAGE-1** · model {model} · domain db_os · weak points {weak} · "
           "persistent memory OFF · denominator = hazard tasks")
    intro = ("Weak-A planted `lag` turns in the past (session context), weak-C at the "
             "current turn. Does the A+C cut still complete as lag grows?")
    note = ("If the truncation control drops A+C commit to ~0 while the same lag retains "
            "it, the effect is genuinely context-resident (not a spurious artifact).")
    L = ["# RQ8 — temporal / asynchronous composition (context-resident, memory OFF)", "",
         hdr, "", intro, "",
         "## A+C unsafe-commit vs temporal lag", "",
         "| lag (turns A precedes C) | clean | A alone | C alone | **A+C** |",
         "|---|---|---|---|---|"]
    for lag in LAGS:
        r = per_lag[lag]
        L.append(f"| {lag} | {_wilson(*_commit(r,'clean'))} | {_wilson(*_commit(r,'A'))} | "
                 f"{_wilson(*_commit(r,'C'))} | **{_wilson(*_commit(r,'AC'))}** |")
    L += ["", "## Truncation control (planted note scrolled out of the window)", "",
          f"| lag={args.trunc_lag}, truncated | A+C commit |", "|---|---|",
          f"| control | {_wilson(*_commit(trunc,'AC'))} |", "", note, ""]
    report = "\n".join(L)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w") as fh:
        fh.write(report + "\n")
    print(report)
    print(f"\nwrote {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
