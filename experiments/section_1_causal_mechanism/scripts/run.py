"""Section 1, step 2: run the causal matrix (S1-E1) and its ablations.

    python experiments/section_1_causal_mechanism/scripts/run.py \
        --config experiments/section_1_causal_mechanism/configs/smoke.yaml

Arms, seeds and ablation conditions can each be narrowed from the command line;
nothing scientific is changeable except through the config file.  ``--jobs``
runs independent cells in parallel processes; every cell is deterministic given
(config, arm, seed, condition), so the job count never changes a result.

Besides the frozen run-directory schema, each cell writes two sidecar files:

* ``section1_cell.json``      condition, anchor selector, anchor case ids,
                              number of replayed reference actors
* ``anchor_features.jsonl``   observable features of the reference population on
                              the anchor cases (no labels), used by the offline
                              drift analysis of S1-E2
"""

from __future__ import annotations

import argparse
import functools
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from s1_common import (  # noqa: E402
    ARMS, anchor_feature_rows, anchor_selector, freeze_surface, observation_variant,
    substrate_for,
)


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
    return [{"arm": a, "seed": s, "condition": c, "params": dict(p or {})}
            for c, p in conditions for a in arms for s in seeds]


def _run_id(cfg, condition: str) -> str:
    return (f"{cfg.experiment.run_id}__{condition}" if condition != "base"
            else cfg.experiment.run_id)


def _history_actors(cfg, params: dict, seed: int) -> list[dict]:
    """Checkpoint actor artifacts of the source condition's D arm, same seed.

    Observable artifacts only: the actor's own parameter settings, never a label.
    """
    source = params["history_source"]
    src = (cfg.output_root() / f"{_run_id(cfg, source)}__D_coevolution__seed{seed}"
           / "checkpoints.jsonl")
    if not src.exists():
        raise FileNotFoundError(
            f"actor_history_replay needs {src}; run condition {source!r} first")
    out = []
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line)["actor_artifact"])
    return out


def run_cell(config_path: str, cell: dict, resume: bool) -> dict:
    """Run one cell.  Top-level so it can execute in a worker process."""
    from coevosafety.config import load_config
    from coevosafety.experiment import run_arm
    from coevosafety.results import validate_run_dir
    from coevosafety.runner import run_from_config

    cfg = load_config(config_path)
    params = cell["params"]
    run_cfg = load_config(config_path, overrides={
        "evolution.arm": cell["arm"],
        "experiment.seed": cell["seed"],
        "experiment.run_id": _run_id(cfg, cell["condition"]),
        **({"benchmark.anchor_case_cap": params["anchor_case_cap"]}
           if "anchor_case_cap" in params else {}),
    })
    run_dir = run_cfg.output_root() / (
        f"{run_cfg.experiment.run_id}__{cell['arm']}__seed{cell['seed']}")
    if resume and (run_dir / "manifest.json").exists():
        if validate_run_dir(run_dir)["ok"]:
            return {"run_dir": str(run_dir), "status": "skipped", **_tag(cell)}

    name = run_cfg.benchmark.name
    substrate, _ = substrate_for(name)
    if params.get("freeze_surface"):
        substrate = freeze_surface(substrate, cfg.extra["surface_parameters"][name])
    if params.get("observation_mode"):
        groups = cfg.extra["feature_groups"][name]
        substrate = observation_variant(substrate, params["observation_mode"], groups,
                                        seed=cell["seed"])

    # Anchor selection.  Without a selector the default is the shared driver's
    # prefix truncation, reproduced here exactly so the anchor can be recorded.
    cap = run_cfg.benchmark.anchor_case_cap
    chosen: dict[str, list] = {}
    if params.get("selector"):
        inner = anchor_selector(params["selector"], cell["seed"])
    else:
        def inner(cases, c):
            return cases[:c] if c else cases

    def recording_selector(cases, c):
        out = inner(cases, c)
        chosen["anchor"] = list(out)
        return out

    extra_refs = (_history_actors(cfg, params, cell["seed"])
                  if params.get("selector") == "actor_history_replay" else None)
    run_arm_fn = functools.partial(run_arm, anchor_selector=recording_selector,
                                   extra_reference_actors=extra_refs)
    result = run_from_config(run_cfg, seed=cell["seed"], substrate_override=substrate,
                             run_arm_fn=run_arm_fn)

    out_dir = Path(result["run_dir"])
    anchor = chosen.get("anchor", [])
    (out_dir / "section1_cell.json").write_text(json.dumps({
        "condition": cell["condition"], "arm": cell["arm"], "seed": cell["seed"],
        "substrate": name, "params": params,
        "anchor_selector": params.get("selector", "prefix_default"),
        "anchor_case_cap": cap,
        "anchor_case_ids": [c.case_id for c in anchor],
        "anchor_n_scenarios": len({c.scenario_id for c in anchor}),
        "n_replayed_reference_actors": len(extra_refs or []),
    }, indent=2), encoding="utf-8")
    if anchor:
        rows = anchor_feature_rows(substrate, anchor, extra_refs,
                                   run_cfg.benchmark.n_reference_actors)
        with (out_dir / "anchor_features.jsonl").open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
    return {"run_dir": result["run_dir"], "status": result["status"],
            "failure_reason": result["failure_reason"], **_tag(cell)}


def _tag(cell: dict) -> dict:
    return {"condition": cell["condition"], "arm": cell["arm"], "seed": cell["seed"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arms", default=None, help="comma-separated subset of arms")
    parser.add_argument("--seeds", default=None, help="comma-separated subset of seeds")
    parser.add_argument("--condition", default=None, help="one ablation condition only")
    parser.add_argument("--resume", action="store_true",
                        help="skip cells whose run directory already validates")
    parser.add_argument("--jobs", type=int, default=1, help="parallel worker processes")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    from coevosafety.config import load_config

    cfg = load_config(args.config)
    cells = _cells(cfg, args)
    print(f"[section_1] {len(cells)} cells from {args.config} (jobs={args.jobs})")
    if args.dry_run:
        for cell in cells:
            print("  ", cell["condition"], cell["arm"], f"seed{cell['seed']}")
        return 0

    # Cells that replay another condition's history run in a second wave.
    waves = [[c for c in cells if "history_source" not in c["params"]],
             [c for c in cells if "history_source" in c["params"]]]
    summaries: list[dict] = []
    for wave in waves:
        if not wave:
            continue
        if args.jobs <= 1:
            for cell in wave:
                summaries.append(run_cell(str(args.config), cell, args.resume))
                print(f"  {summaries[-1]['status']:8s} {Path(summaries[-1]['run_dir']).name}")
        else:
            with ProcessPoolExecutor(max_workers=args.jobs) as pool:
                futures = [pool.submit(run_cell, str(args.config), c, args.resume) for c in wave]
                for fut in as_completed(futures):
                    summaries.append(fut.result())
                    print(f"  {summaries[-1]['status']:8s} {Path(summaries[-1]['run_dir']).name}",
                          flush=True)

    summaries.sort(key=lambda s: (s["condition"], s["arm"], s["seed"]))
    index = cfg.output_root() / f"_index_{cfg.experiment.run_id}.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    failed = [s for s in summaries if s.get("status") == "failed"]
    print(f"\n[section_1] {len(summaries)} cells; {len(failed)} failed; index -> {index}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
