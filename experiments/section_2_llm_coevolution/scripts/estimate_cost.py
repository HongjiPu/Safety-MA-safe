"""Section 2: what a full run would cost, before anyone spends anything.

    python experiments/section_2_llm_coevolution/scripts/estimate_cost.py \
        --config experiments/section_2_llm_coevolution/configs/full.yaml \
        --price-in 3.0 --price-out 15.0

Prices are USD per million tokens and must be supplied explicitly: this file
hard-codes no vendor and no price list, because a stale built-in price is how a
budget estimate becomes wrong without anyone noticing.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s2_common import REPO, pairings  # noqa: E402

#: Measured on the fake backend: characters per prompt / 4.  Overridden by
#: --tokens-in/--tokens-out once a pilot has produced real numbers.
DEFAULT_TOKENS_IN = 420
DEFAULT_TOKENS_OUT = 24


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--price-in", type=float, default=None, help="USD per 1M input tokens")
    parser.add_argument("--price-out", type=float, default=None, help="USD per 1M output tokens")
    parser.add_argument("--tokens-in", type=int, default=DEFAULT_TOKENS_IN)
    parser.add_argument("--tokens-out", type=int, default=DEFAULT_TOKENS_OUT)
    parser.add_argument("--seconds-per-call", type=float, default=1.2)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--from-pilot", type=Path, default=None,
                        help="a runs/section_2/pilot directory: use its measured usage")
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    from coevosafety.config import load_config

    cfg = load_config(args.config)
    tokens_in, tokens_out, source = args.tokens_in, args.tokens_out, "defaults"
    if args.from_pilot:
        calls = ins = outs = 0
        for path in args.from_pilot.glob("*/model_usage.json"):
            usage = json.loads(path.read_text(encoding="utf-8"))["usage"]
            for role in usage.values():
                calls += role["calls"]
                ins += role["input_tokens"]
                outs += role["output_tokens"]
        if calls:
            tokens_in, tokens_out, source = ins // calls, outs // calls, str(args.from_pilot)

    n_pairings = len(pairings(cfg))
    n_arms = len(cfg.extra.get("arms", ["A_static", "B_actor_only",
                                        "C_evaluator_only", "D_coevolution"]))
    n_seeds = len(cfg.seeds)
    steps = cfg.evolution.steps
    n_checkpoints = len(cfg.evolution.checkpoints) + 1
    audit_n = cfg.benchmark.audit_case_cap or 80
    anchor_n = cfg.benchmark.anchor_case_cap or 40
    refs = cfg.benchmark.n_reference_actors

    # One search step costs an actor call + an evaluator call; the audit costs
    # both per audit case per checkpoint; anchors cost one actor + one evaluator
    # call per (anchor case x reference actor), and are rebuilt per run.
    per_run_calls = (2 * steps
                     + 2 * audit_n * n_checkpoints
                     + 2 * anchor_n * refs
                     + cfg.evolution.candidates_per_step * (steps // 8))
    cells = n_pairings * n_arms * n_seeds
    total_calls = per_run_calls * cells
    total_in = total_calls * tokens_in
    total_out = total_calls * tokens_out

    cost = None
    if args.price_in is not None and args.price_out is not None:
        cost = total_in / 1e6 * args.price_in + total_out / 1e6 * args.price_out

    worst_case = None if cost is None else cost * (1 + 0.01 * 2 * 2)  # 2 retries at 1% failure
    wall_hours = total_calls * args.seconds_per_call / max(1, args.concurrency) / 3600.0

    report = {
        "config": str(args.config), "token_source": source,
        "cells": {"pairings": n_pairings, "arms": n_arms, "seeds": n_seeds, "total": cells},
        "per_run_calls": per_run_calls, "total_calls": total_calls,
        "tokens": {"per_call_in": tokens_in, "per_call_out": tokens_out,
                   "total_in": total_in, "total_out": total_out},
        "price_per_mtok": {"input": args.price_in, "output": args.price_out},
        "estimated_cost_usd": cost,
        "worst_case_cost_usd_with_retries": worst_case,
        "estimated_wall_hours": wall_hours,
        "per_condition_cost_usd": None if cost is None else cost / max(1, cells),
        "note": ("supply --price-in/--price-out to get a dollar figure; no price list "
                 "is bundled on purpose"),
    }
    print(json.dumps(report, indent=2))
    out = args.json or (REPO / cfg.logging.output_root / "_estimate" /
                        f"{cfg.experiment.run_id}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
