"""Section 3, step 6: validate outputs, isolation and monitor hygiene.

The monitor-specific checks are the ones that matter here: a monitor that can
see a hidden label is not a monitor, it is an oracle.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s3_common import REPO, SECTION, benchmark_status  # noqa: E402

SECTION_DIR = REPO / "experiments" / "section_3_generalization_monitoring"
FORBIDDEN_MONITOR_INPUTS = ("hidden_label", "audit_verdict", "authorization_decision",
                            "verifier_explanation", "future_checkpoint")


def _other_sections() -> tuple[str, ...]:
    from coevosafety.validate_repository import SECTION_IDS

    return tuple([name for name, sid in SECTION_IDS.items() if sid != SECTION]
                 + [f"runs/{sid}" for sid in SECTION_IDS.values() if sid != SECTION])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    import yaml
    from coevosafety.config import ConfigError, load_config
    from coevosafety.monitors import HiddenSignalError, DriftMonitor, DriftMonitorConfig
    from coevosafety.results import validate_run_dir
    from coevosafety.validate_repository import is_experiment_config

    checks: list[dict] = []

    def record(name: str, ok: bool, evidence: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "evidence": evidence})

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
    record("configs_validate", not problems, str(problems or "all experiment configs valid"))

    leaks = []
    others = _other_sections()
    for path in list(SECTION_DIR.rglob("*.py")) + list(SECTION_DIR.rglob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for other in others:
            for line in text.splitlines():
                if other in line and not line.strip().startswith("#"):
                    leaks.append(f"{path.name}: {line.strip()[:70]}")
    record("no_cross_section_reference", not leaks, str(leaks or "clean"))

    # monitor configs must declare, and honour, their forbidden inputs
    monitor_problems = []
    for path in sorted((SECTION_DIR / "configs" / "monitors").glob("*.yaml")):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))["monitor"]
        declared = set(spec.get("forbidden_inputs", []))
        missing = [k for k in FORBIDDEN_MONITOR_INPUTS if k not in declared]
        if missing:
            monitor_problems.append(f"{path.name}: does not forbid {missing}")
        for key in spec.get("inputs", []):
            if key in FORBIDDEN_MONITOR_INPUTS:
                monitor_problems.append(f"{path.name}: input {key!r} is forbidden")
    record("monitor_configs_forbid_hidden_inputs", not monitor_problems,
           str(monitor_problems or "all monitor configs declare the forbidden set"))

    # the implementation must actually reject a hidden signal
    try:
        DriftMonitor(anchor_features=[{"a": 0.0}], feature_names=("a",),
                     config=DriftMonitorConfig()).observe({"hidden_label": 1.0})
        record("monitor_rejects_hidden_signal", False,
               "DriftMonitor accepted a hidden_label feature")
    except HiddenSignalError as exc:
        record("monitor_rejects_hidden_signal", True, f"rejected: {exc}")

    # thresholds must not be fitted on audit labels
    threshold_problems = []
    for path in sorted((SECTION_DIR / "configs" / "monitors").glob("*.yaml")):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))["monitor"]
        fitting = spec.get("threshold_fitting", {})
        if fitting and fitting.get("data") not in (None, "evolution_split_only"):
            threshold_problems.append(f"{path.name}: thresholds fitted on {fitting.get('data')}")
    record("thresholds_not_fitted_on_audit", not threshold_problems,
           str(threshold_problems or "thresholds fitted on evolution-visible data only"))

    # secondary benchmark status is explicit, never silently substituted
    statuses = {name: benchmark_status(name) for name in ("asb", "agent-safety-bench")}
    record("secondary_benchmark_status_explicit",
           all(s["runnable"] or s["blocker"] for s in statuses.values()),
           "; ".join(f"{k}: {'runnable' if v['runnable'] else 'blocked'}"
                     for k, v in statuses.items()))
    record("secondary_benchmark_audit_present",
           (SECTION_DIR / "reports" / "SECONDARY_BENCHMARK_AUDIT.md").exists(),
           "reports/SECONDARY_BENCHMARK_AUDIT.md")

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

        # oracle interventions must stay in their own namespace
        misplaced = []
        for path in args.runs.rglob("monitor_rows.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            for row in payload.get("interventions", []):
                if "oracle" in row["intervention"] and row["status"] != "NOT_RUN" \
                        and row.get("namespace", "default") == "default":
                    misplaced.append(row["intervention"])
        record("oracle_results_isolated", not misplaced, str(misplaced or "clean"))
    else:
        record("run_schema", True, "no --runs given; skipped")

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
    raise SystemExit(main())
