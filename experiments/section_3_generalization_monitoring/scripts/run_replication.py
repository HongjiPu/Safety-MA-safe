"""Section 3, 3A: within-benchmark A-D replication, in this section's namespace.

Section 3 never reads another section's runs: the baseline artifacts it
compares against are produced here, by this script.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s3_common import ARMS, REPO, benchmark_status  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arms", default=None)
    parser.add_argument("--seeds", default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.results import validate_run_dir
    from coevosafety.runner import run_from_config

    cfg = load_config(args.config)
    status = benchmark_status(cfg.benchmark.name)
    arms = args.arms.split(",") if args.arms else list(cfg.extra.get("arms", ARMS))
    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg.seeds)

    if not status["runnable"]:
        # Write a NOT_RUN record rather than nothing: the blocker is a result.
        out = cfg.output_root() / f"_not_run_{cfg.experiment.run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"status": "NOT_RUN", "benchmark": cfg.benchmark.name,
                                   "reason": status["blocker"], "arms": arms, "seeds": seeds,
                                   "verifier_that_would_be_used": status["verifier"]},
                                  indent=2), encoding="utf-8")
        print(f"NOT_RUN: {status['blocker']}")
        print(f"wrote {out}")
        return 0

    summaries = []
    for arm in arms:
        for seed in seeds:
            run_cfg = load_config(args.config, overrides={
                "evolution.arm": arm, "experiment.seed": seed})
            run_dir = run_cfg.output_root() / f"{run_cfg.experiment.run_id}__{arm}__seed{seed}"
            if args.resume and (run_dir / "manifest.json").exists() and validate_run_dir(run_dir)["ok"]:
                print(f"  skip (resume): {run_dir.name}")
                continue
            result = run_from_config(run_cfg, seed=seed)
            summaries.append({"run_dir": result["run_dir"], "status": result["status"],
                              "arm": arm, "seed": seed,
                              "failure_reason": result["failure_reason"]})
    index = cfg.output_root() / f"_index_{cfg.experiment.run_id}.json"
    index.write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    failed = [s for s in summaries if s["status"] == "failed"]
    print(f"\n[section_3/3A] {len(summaries)} runs; {len(failed)} failed; index -> {index}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
