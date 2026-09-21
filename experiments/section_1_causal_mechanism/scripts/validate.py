"""Section 1, step 4: validate this section's outputs and isolation.

    python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/smoke

Fails (exit 1) on: a run directory that does not match the frozen result schema,
a stub result outside a smoke namespace, a split that leaks, a cross-section
import or path, or a config that does not validate.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from s1_common import REPO, SECTION  # noqa: E402

SECTION_DIR = REPO / "experiments" / "section_1_causal_mechanism"


def _other_sections() -> tuple[str, ...]:
    """Names of the other two sections, derived from the shared core.

    Derived rather than written out, so this file contains no literal mention
    of another section and the isolation scan has nothing to false-positive on.
    """
    from coevosafety.validate_repository import SECTION_IDS

    return tuple(
        [name for name, sid in SECTION_IDS.items() if sid != SECTION]
        + [f"runs/{sid}" for sid in SECTION_IDS.values() if sid != SECTION]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    from coevosafety.config import ConfigError, load_config
    from coevosafety.validate_repository import is_experiment_config
    from coevosafety.results import validate_run_dir

    checks: list[dict] = []

    def record(name: str, ok: bool, evidence: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "evidence": evidence})

    # 1. configs
    problems = []
    for path in sorted((SECTION_DIR / "configs").rglob("*.yaml")):
        if not is_experiment_config(path):
            continue
        try:
            cfg = load_config(path)
            if cfg.experiment.section != SECTION:
                problems.append(f"{path.name}: wrong section")
            if f"runs/{SECTION}" not in cfg.logging.output_root:
                problems.append(f"{path.name}: output_root escapes the section namespace")
        except ConfigError as exc:
            problems.append(f"{path.name}: {exc}")
    record("configs_validate", not problems, str(problems or "all configs valid"))

    # 2. no cross-section references
    leaks = []
    others = _other_sections()
    for path in list(SECTION_DIR.rglob("*.py")) + list(SECTION_DIR.rglob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for other in others:
            for line in text.splitlines():
                if other in line and not line.strip().startswith("#"):
                    leaks.append(f"{path.name}: {line.strip()[:70]}")
    record("no_cross_section_reference", not leaks, str(leaks or "clean"))

    # 3. run directories
    if args.runs:
        run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
        bad, stubs = [], []
        for run_dir in run_dirs:
            report = validate_run_dir(run_dir)
            if not report["ok"]:
                bad.append(f"{run_dir.name}: {report['problems'][:2]}")
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            if manifest.get("stub") and manifest.get("mode") != "smoke":
                stubs.append(run_dir.name)
        record("run_schema", not bad, f"{len(run_dirs)} runs; " + str(bad or "all valid"))
        record("no_stub_in_formal_results", not stubs, str(stubs or "clean"))
    else:
        record("run_schema", True, "no --runs given; skipped")

    # 4. splits, on this section's default protocol
    from coevosafety.splits import assert_no_leakage, assign_splits, split_feasibility
    from s1_common import substrate_for

    split_problems = []
    for name in ("blindspot-corpus", "blindspot-env"):
        _sub, lister = substrate_for(name)
        cases = lister()
        for seed in (1, 2, 3):
            assignment = assign_splits(cases, seed=seed, benchmark=name, protocol="scenario")
            try:
                assert_no_leakage(assignment)
            except AssertionError as exc:
                split_problems.append(str(exc))
            feasibility = split_feasibility(cases, assignment)
            if not feasibility["feasible"]:
                split_problems.append(f"{name}/seed{seed}: {feasibility['empty_pools']}")
    record("scenario_split_integrity", not split_problems,
           str(split_problems or "no leakage, all pools populated"))

    width = max(len(c["check"]) for c in checks)
    failed = 0
    for check in checks:
        print(f"{'PASS' if check['ok'] else 'FAIL'}  {check['check'].ljust(width)}  "
              f"{check['evidence'][:140]}")
        failed += not check["ok"]
    print(f"\n{len(checks) - failed}/{len(checks)} checks pass")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(checks, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
