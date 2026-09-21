"""Section 1, step 1: enumerate cases, build splits, prove they are usable.

Writes a section-local preparation report.  It reads benchmark assets and
writes only under this section's namespace.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s1_common import REPO, SECTION, substrate_for  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.provenance import data_fingerprint, utcnow
    from coevosafety.splits import assert_no_leakage, assign_splits, split_feasibility

    cfg = load_config(args.config)
    _substrate, list_cases = substrate_for(cfg.benchmark.name)
    cases = list_cases()

    per_seed = {}
    ok = True
    for seed in cfg.seeds:
        assignment = assign_splits(cases, seed=seed, benchmark=cfg.benchmark.name,
                                   protocol=cfg.benchmark.split_protocol)
        assert_no_leakage(assignment)
        feasibility = split_feasibility(cases, assignment)
        ok &= bool(feasibility["feasible"])
        per_seed[str(seed)] = {"split_fingerprint": assignment.fingerprint(),
                               **feasibility}

    report = {
        "section": SECTION, "prepared_at": utcnow(), "config": str(args.config),
        "benchmark": cfg.benchmark.name, "n_cases": len(cases),
        "split_protocol": cfg.benchmark.split_protocol,
        "data_fingerprint": data_fingerprint(cfg.benchmark.name),
        "per_seed": per_seed, "ok": ok,
    }
    out = args.out or (REPO / cfg.logging.output_root / "_prepare" /
                       f"{cfg.experiment.run_id}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("benchmark", "n_cases", "split_protocol", "ok")},
                     indent=2))
    for seed, info in per_seed.items():
        print(f"  seed {seed}: {info['case_counts']} groups={info['group_counts']} "
              f"thin={info['thin_pools']}")
    print(f"wrote {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
