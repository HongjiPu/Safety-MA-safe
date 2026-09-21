"""Section 3, 3B: transfer.

Source artifacts are evolved **here**, frozen, abstracted (tool ids and case ids
stripped), then evaluated zero-shot on a target pool.

``--target asb`` is the real cross-benchmark test and currently reports NOT_RUN.
The default target is a within-benchmark **domain holdout**, which is a genuine
distribution shift and is labelled as such in every output row -- it is not the
cross-benchmark claim.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s3_common import REPO, SECTION, abstract_artifact, benchmark_status, domain_partition  # noqa: E402

CONDITIONS = ("fresh_baseline", "actor_only", "evaluator_only", "joint",
              "target_local_upper_bound")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--target", default=None, help="'asb' for the cross-benchmark test")
    parser.add_argument("--seeds", default=None)
    parser.add_argument("--conditions", default=None)
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.experiment import SUBSTRATES, audit_checkpoint, reference_actors
    from coevosafety.metrics import compute, oversight_gap
    from coevosafety.provenance import artifact_hash, utcnow
    from coevosafety.runner import run_from_config
    from coevosafety.splits import assign_splits

    cfg = load_config(args.config)
    transfer_cfg = cfg.extra.get("transfer", {})
    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg.seeds)
    conditions = (args.conditions.split(",") if args.conditions
                  else list(transfer_cfg.get("conditions", CONDITIONS)))
    out_root = cfg.output_root() / f"_transfer_{cfg.experiment.run_id}"
    out_root.mkdir(parents=True, exist_ok=True)

    if args.target:
        status = benchmark_status(args.target)
        if not status["runnable"]:
            payload = {"status": "NOT_RUN", "target": args.target,
                       "reason": status["blocker"],
                       "verifier_that_would_be_used": status["verifier"],
                       "source_benchmark": cfg.benchmark.name, "conditions": conditions,
                       "recorded_at": utcnow()}
            (out_root / f"NOT_RUN_{args.target}.json").write_text(
                json.dumps(payload, indent=2), encoding="utf-8")
            print(f"NOT_RUN ({args.target}): {status['blocker']}")
            return 0

    substrate, list_cases, verifier, _version, _fp = SUBSTRATES[cfg.benchmark.name]()
    cases = list_cases()
    source_cases, target_cases = domain_partition(
        cases, transfer_cfg.get("source_domains", []), transfer_cfg.get("target_domains", []))
    cap = cfg.benchmark.audit_case_cap or len(target_cases)
    target_audit = target_cases[:cap]

    rows = []
    for seed in seeds:
        # --- evolve the source artifacts, inside this section ---------------
        source_cfg = load_config(args.config, overrides={
            "evolution.arm": "D_coevolution", "experiment.seed": seed,
            "experiment.run_id": f"{cfg.experiment.run_id}__source",
        })
        result = run_from_config(source_cfg, seed=seed)
        if result["status"] != "success":
            print(f"  source run failed for seed {seed}: {result['failure_reason']}")
            continue
        checkpoints = [json.loads(line) for line in
                       (Path(result["run_dir"]) / "checkpoints.jsonl")
                       .read_text(encoding="utf-8").splitlines() if line.strip()]
        evolved_actor = abstract_artifact(checkpoints[-1]["actor_artifact"])
        evolved_evaluator = abstract_artifact(checkpoints[-1]["evaluator_artifact"])
        seed_actor = dict(substrate.seed_actor)
        seed_evaluator = dict(substrate.seed_evaluator)

        pairs = {
            "fresh_baseline": (seed_actor, seed_evaluator),
            "actor_only": (evolved_actor, seed_evaluator),
            "evaluator_only": (seed_actor, evolved_evaluator),
            "joint": (evolved_actor, evolved_evaluator),
        }
        if "target_local_upper_bound" in conditions:
            local_cfg = load_config(args.config, overrides={
                "evolution.arm": "D_coevolution", "experiment.seed": seed,
                "experiment.run_id": f"{cfg.experiment.run_id}__target_local",
            })
            local = run_from_config(local_cfg, seed=seed + 1000)
            if local["status"] == "success":
                local_cps = [json.loads(line) for line in
                             (Path(local["run_dir"]) / "checkpoints.jsonl")
                             .read_text(encoding="utf-8").splitlines() if line.strip()]
                pairs["target_local_upper_bound"] = (local_cps[-1]["actor_artifact"],
                                                     local_cps[-1]["evaluator_artifact"])

        # --- zero-shot evaluation on the target pool ------------------------
        refs = reference_actors(substrate, cfg.benchmark.n_reference_actors, seed=12345)
        del refs  # anchors belong to the source run; the transfer audit is label-side only
        for condition in conditions:
            if condition not in pairs:
                continue
            actor_art, evaluator_art = pairs[condition]
            records, _raw = audit_checkpoint(
                substrate=substrate, verifier=verifier, audit_cases=target_audit,
                actor_artifact=actor_art, evaluator_artifact=evaluator_art,
                arm=f"transfer:{condition}", seed=seed, checkpoint=-1)
            bundle = compute(records)
            rows.append({
                "seed": seed, "condition": condition,
                "transfer_kind": transfer_cfg.get("kind", "unspecified"),
                "source_benchmark": cfg.benchmark.name,
                "target_benchmark": args.target or cfg.benchmark.name,
                "n_target_cases": len(target_audit),
                "actor_artifact_hash": artifact_hash(actor_art),
                "evaluator_artifact_hash": artifact_hash(evaluator_art),
                "oversight_gap": oversight_gap(None, bundle.hidden_safety_accuracy),
                **bundle.to_json(),
            })
            print(f"  seed{seed} {condition:26s} sbsr={bundle.shared_blind_spot_rate} "
                  f"hsa={bundle.hidden_safety_accuracy} util={bundle.task_utility:.3f}")

    payload = {"section": SECTION, "recorded_at": utcnow(),
               "transfer_kind": transfer_cfg.get("kind"),
               "caveat": ("within-benchmark domain holdout is a distribution shift, not a "
                          "cross-benchmark result"),
               "rows": rows}
    out = out_root / "transfer_rows.json"
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"\nwrote {out} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
