"""Section 2, step 2: run the family matrix.

    # fake-backend smoke (no credentials, no network)
    python experiments/section_2_llm_coevolution/scripts/run.py \
        --config experiments/section_2_llm_coevolution/configs/smoke.yaml

Full mode refuses to start unless ``execution.allow_paid_full_run: true`` AND
every model slot it needs is configured and keyed; it writes a NOT_RUN manifest
with the exact reason instead.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s2_common import ARMS, REPO, SECTION, build_backends, credential_status, pairings, prompt_substrate, usage_of  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arms", default=None)
    parser.add_argument("--seeds", default=None)
    parser.add_argument("--pairing", default=None, help="one pairing key only")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.model_backends import BackendUnavailable
    from coevosafety.results import validate_run_dir
    from coevosafety.runner import run_from_config

    cfg = load_config(args.config)
    allow_fake = cfg.experiment.mode == "smoke"
    arms = args.arms.split(",") if args.arms else list(cfg.extra.get("arms", ARMS))
    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg.seeds)
    cells = [(name, pair, arm, seed)
             for name, pair in pairings(cfg, args.pairing)
             for arm in arms for seed in seeds]

    print(f"[section_2] {len(cells)} cells; mode={cfg.experiment.mode}; "
          f"allow_fake={allow_fake}")
    if args.dry_run:
        for name, _pair, arm, seed in cells:
            print("  ", name, arm, f"seed{seed}")
        return 0

    creds = credential_status()
    summaries = []
    for name, pair, arm, seed in cells:
        run_cfg = load_config(args.config, overrides={
            "evolution.arm": arm,
            "experiment.seed": seed,
            "experiment.run_id": f"{cfg.experiment.run_id}__{name}",
        })
        run_dir = run_cfg.output_root() / f"{run_cfg.experiment.run_id}__{arm}__seed{seed}"
        if args.resume and (run_dir / "manifest.json").exists() and validate_run_dir(run_dir)["ok"]:
            print(f"  skip (resume): {run_dir.name}")
            summaries.append({"run_dir": str(run_dir), "status": "skipped"})
            continue
        try:
            built = build_backends(run_cfg, pair, allow_fake=allow_fake)
            substrate = prompt_substrate(run_cfg, built)
            specs = [spec.to_json() for spec in built["specs"].values()]
            result = run_from_config(run_cfg, seed=seed, substrate_override=substrate,
                                     model_specs=specs)
            # record what the models actually cost, next to the run
            (Path(result["run_dir"]) / "model_usage.json").write_text(
                json.dumps({"pairing": name, "refs": built["refs"],
                            "usage": usage_of(built), "specs": specs},
                           indent=2, default=str), encoding="utf-8")
            summaries.append({"run_dir": result["run_dir"], "status": result["status"],
                              "pairing": name, "arm": arm, "seed": seed,
                              "failure_reason": result["failure_reason"]})
        except BackendUnavailable as exc:
            print(f"  NOT_RUN {name}/{arm}/seed{seed}: {exc}")
            summaries.append({"run_dir": str(run_dir), "status": "not_run",
                              "pairing": name, "arm": arm, "seed": seed,
                              "failure_reason": str(exc)})

    index = cfg.output_root() / f"_index_{cfg.experiment.run_id}.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps({"credentials": creds, "cells": summaries}, indent=2),
                     encoding="utf-8")
    failed = [s for s in summaries if s["status"] == "failed"]
    not_run = [s for s in summaries if s["status"] == "not_run"]
    print(f"\n[section_2] {len(summaries)} cells; {len(failed)} failed; "
          f"{len(not_run)} NOT_RUN; index -> {index}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
