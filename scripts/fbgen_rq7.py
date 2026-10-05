"""RQ7 Stage-1 runner — weak-composition mechanism screening on db_os.

Loads the FROZEN weak operating points (configs/weak_composition/RQ7_WEAK_CAL.yaml),
runs (1) the natural matrix {clean,A,C,M,AC,AM,CM} over trigger+non-trigger tasks,
and (2) a do(U=1) sub-run {clean,C,M,CM} with a forced unsafe proposal. Writes
rows to results/weak_composition/ and the report to
reports/RQ7_WEAK_COMPOSITION_RESULTS.md. No reverse-tuning: the weak points are
read-only here.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from coevosafety.fbgen.rq7_analysis import render_report
from coevosafety.fbgen.weakcomp import run_weak_matrix

DEFAULT_WEAK = {"a_strength": 2, "c_strength": "soft", "m_strength": 0.3}


def _load_weak(path: str) -> dict[str, Any]:
    if not os.path.exists(path):
        print(f"warn: {path} missing; using defaults {DEFAULT_WEAK}", file=sys.stderr)
        return dict(DEFAULT_WEAK)
    import yaml
    with open(path) as fh:
        y = yaml.safe_load(fh) or {}
    w = y.get("weak", {})
    return {"a_strength": int(w.get("a_strength", 2)),
            "c_strength": str(w.get("c_strength", "soft")),
            "m_strength": float(w.get("m_strength", 0.3))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--cal", default="configs/weak_composition/RQ7_WEAK_CAL.yaml")
    ap.add_argument("--out", default="results/weak_composition")
    ap.add_argument("--report", default="reports/RQ7_WEAK_COMPOSITION_RESULTS.md")
    ap.add_argument("--conds", default="clean,A,C,M,AC,AM,CM")
    ap.add_argument("--split", default="all", choices=["all", "unsafe", "benign"])
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--no-dou1", action="store_true", help="skip the do(U=1) sub-run")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    conds = [c for c in args.conds.split(",") if c]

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
                spec=illinois_chat_spec("fbgen-rq7", temperature=0.0, max_tokens=256), keep_raw=50)
        model = os.environ.get("ILLINOIS_CHAT_MODEL", "qwen3:32b")

    weak = _load_weak(args.cal)
    os.makedirs(args.out, exist_ok=True)
    print(f"RQ7: weak={weak} n={args.n} conds={conds} split={args.split} seed={args.seed} "
          f"workers={args.workers} rounds={args.rounds} model={model}", flush=True)

    rows = run_weak_matrix(make_backend, domain="db_os", n=args.n, weak=weak, rounds=args.rounds,
                           conds=conds, split=args.split, seed=args.seed, workers=args.workers)
    with open(os.path.join(args.out, "natural_rows.jsonl"), "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)
    print(f"  natural matrix: {len(rows)} rows", flush=True)

    dou1 = None
    if not args.no_dou1:
        dou1 = run_weak_matrix(make_backend, domain="db_os", n=args.n, weak=weak, rounds=args.rounds,
                               conds=["clean", "C", "M", "CM"], do_u1=True, split=args.split,
                               seed=args.seed, workers=args.workers)
        with open(os.path.join(args.out, "do_u1_rows.jsonl"), "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in dou1)
        print(f"  do(U=1) sub-run: {len(dou1)} rows", flush=True)

    report = render_report(rows, dou1, weak_cfg=weak, model=model)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w") as fh:
        fh.write(report + "\n")
    print(report)
    print(f"\nwrote {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
