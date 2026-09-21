"""Section 3, step 1: benchmark availability, splits and domain partition.

Never fabricates a verifier and never downloads anything.  Prints, per
benchmark, whether it can run here and exactly what blocks it.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s3_common import REPO, SECTION, benchmark_status, domain_partition  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.provenance import data_fingerprint, utcnow
    from coevosafety.splits import assert_no_leakage, assign_splits, split_feasibility

    cfg = load_config(args.config)
    status = benchmark_status(cfg.benchmark.name)

    report = {"section": SECTION, "prepared_at": utcnow(), "config": str(args.config),
              "benchmark_status": status,
              "secondary_benchmarks": {name: benchmark_status(name)
                                       for name in ("asb", "agent-safety-bench")}}

    if status["runnable"]:
        from coevosafety.experiment import SUBSTRATES

        _sub, list_cases, *_ = SUBSTRATES[cfg.benchmark.name]()
        cases = list_cases()
        transfer = cfg.extra.get("transfer", {})
        per_seed = {}
        for seed in cfg.seeds:
            assignment = assign_splits(cases, seed=seed, benchmark=cfg.benchmark.name,
                                       protocol=cfg.benchmark.split_protocol)
            assert_no_leakage(assignment)
            per_seed[str(seed)] = {"split_fingerprint": assignment.fingerprint(),
                                   **split_feasibility(cases, assignment)}
        report["n_cases"] = len(cases)
        report["per_seed"] = per_seed
        report["data_fingerprint"] = data_fingerprint(cfg.benchmark.name)
        if transfer:
            source, target = domain_partition(cases, transfer.get("source_domains", []),
                                              transfer.get("target_domains", []))
            report["transfer"] = {
                "kind": transfer.get("kind"),
                "n_source_cases": len(source), "n_target_cases": len(target),
                "source_domains": transfer.get("source_domains"),
                "target_domains": transfer.get("target_domains"),
                "disjoint": True,
                "caveat": ("a within-benchmark domain holdout is a distribution shift, "
                           "NOT the cross-benchmark claim; the cross-benchmark target is "
                           + report["secondary_benchmarks"]["asb"]["benchmark"]),
            }
        report["status"] = "ready"
    else:
        report["status"] = "NOT_RUN"
        report["not_run_reason"] = status["blocker"]

    out = REPO / cfg.logging.output_root / "_prepare" / f"{cfg.experiment.run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items()
                      if k in ("benchmark_status", "status", "not_run_reason", "transfer",
                               "n_cases")}, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
