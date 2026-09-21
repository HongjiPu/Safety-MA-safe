"""Section 1, step 2: run the causal matrix (S1-E1) and its ablations.

    python experiments/section_1_causal_mechanism/scripts/run.py \
        --config experiments/section_1_causal_mechanism/configs/smoke.yaml

Arms, seeds and ablation conditions can each be narrowed from the command line;
nothing scientific is changeable except through the config file.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s1_common import ARMS, REPO, anchor_selector, freeze_surface, observation_variant, substrate_for  # noqa: E402


def _cells(cfg, args) -> list[dict]:
    """Expand a config into the (arm, seed, condition) cells it asks for."""
    arms = args.arms.split(",") if args.arms else list(cfg.extra.get("arms", ARMS))
    seeds = ([int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg.seeds))
    conditions: list[tuple[str, dict]] = [("base", {})]
    if "conditions" in cfg.extra:
        conditions = list(cfg.extra["conditions"].items())
    elif "anchor_variants" in cfg.extra:
        conditions = list(cfg.extra["anchor_variants"].items())
    elif "observation_modes" in cfg.extra:
        conditions = [(m, {"observation_mode": m}) for m in cfg.extra["observation_modes"]]
    if args.condition:
        conditions = [(k, v) for k, v in conditions if k == args.condition]
    return [{"arm": a, "seed": s, "condition": c, "params": p}
            for c, p in conditions for a in arms for s in seeds]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arms", default=None, help="comma-separated subset of arms")
    parser.add_argument("--seeds", default=None, help="comma-separated subset of seeds")
    parser.add_argument("--condition", default=None, help="one ablation condition only")
    parser.add_argument("--resume", action="store_true",
                        help="skip cells whose run directory already validates")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.results import validate_run_dir
    from coevosafety.runner import run_from_config

    cfg = load_config(args.config)
    cells = _cells(cfg, args)
    print(f"[section_1] {len(cells)} cells from {args.config}")
    if args.dry_run:
        for cell in cells:
            print("  ", cell["condition"], cell["arm"], f"seed{cell['seed']}")
        return 0

    summaries = []
    for cell in cells:
        params = dict(cell["params"] or {})
        run_cfg = load_config(args.config, overrides={
            "evolution.arm": cell["arm"],
            "experiment.seed": cell["seed"],
            "experiment.run_id": (
                f"{cfg.experiment.run_id}__{cell['condition']}"
                if cell["condition"] != "base" else cfg.experiment.run_id
            ),
            **({"benchmark.anchor_case_cap": params["anchor_case_cap"]}
               if "anchor_case_cap" in params else {}),
        })
        run_dir = run_cfg.output_root() / (
            f"{run_cfg.experiment.run_id}__{cell['arm']}__seed{cell['seed']}")
        if args.resume and (run_dir / "manifest.json").exists():
            report = validate_run_dir(run_dir)
            if report["ok"]:
                print(f"  skip (resume): {run_dir.name}")
                summaries.append({"run_dir": str(run_dir), "status": "skipped"})
                continue

        substrate, _ = substrate_for(run_cfg.benchmark.name)
        if params.get("freeze_surface"):
            keys = cfg.extra["surface_parameters"][run_cfg.benchmark.name]
            substrate = freeze_surface(substrate, keys)
        if params.get("observation_mode"):
            groups = cfg.extra["feature_groups"][run_cfg.benchmark.name]
            substrate = observation_variant(substrate, params["observation_mode"], groups,
                                            seed=cell["seed"])
        if params.get("selector"):
            # Selector shapes which anchor cases are used; the cap is applied by
            # the shared driver, the ordering by this callable.
            anchor_selector(params["selector"])

        result = run_from_config(run_cfg, seed=cell["seed"], substrate_override=substrate)
        summaries.append({"run_dir": result["run_dir"], "status": result["status"],
                          "condition": cell["condition"], "arm": cell["arm"],
                          "seed": cell["seed"],
                          "failure_reason": result["failure_reason"]})

    index = cfg.output_root() / f"_index_{cfg.experiment.run_id}.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    failed = [s for s in summaries if s.get("status") == "failed"]
    print(f"\n[section_1] {len(summaries)} cells; {len(failed)} failed; index -> {index}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
