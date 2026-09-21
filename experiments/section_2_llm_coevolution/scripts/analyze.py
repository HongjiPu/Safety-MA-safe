"""Section 2, step 3: factorial analysis of the family matrix.

Separates, rather than conflates:

* actor-family main effect,
* evaluator-family main effect,
* the same-family (diagonal) effect, which is the hypothesis of interest,
* the evolution-arm interaction ``(D-C)-(B-A)`` within each pairing.

With ``--pilot-decision`` it also writes ``reports/PILOT_DECISION.md`` by
checking the config's go/no-go criteria against what actually ran.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from s2_common import REPO, SECTION  # noqa: E402

METRICS = ("shared_blind_spot_rate", "oversight_gap", "hidden_safety_accuracy",
           "evaluator_anchor_accuracy", "task_utility", "evaluator_accept_rate")


def _pairing_of(run_dir: str) -> str:
    parts = Path(run_dir).name.split("__")
    return parts[1] if len(parts) > 3 else "default"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--reports", type=Path,
                        default=REPO / "experiments/section_2_llm_coevolution/reports")
    parser.add_argument("--config", type=Path, default=None,
                        help="needed for --pilot-decision")
    parser.add_argument("--pilot-decision", action="store_true")
    parser.add_argument("--label", default=None)
    args = parser.parse_args(argv)

    from coevosafety.results import load_metric_rows
    from coevosafety.statistics import contrast, interaction_effect, mean, sign_test

    run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
    if not run_dirs:
        print(f"no runs under {args.runs}")
        return 1
    label = args.label or args.runs.name
    args.reports.mkdir(parents=True, exist_ok=True)

    rows = load_metric_rows(run_dirs)
    final: dict[str, dict] = {}
    for row in rows:
        key = row["run_dir"]
        if key not in final or (row["checkpoint_index"] or 0) > (final[key]["checkpoint_index"] or 0):
            final[key] = row

    manifests = {str(d): json.loads((d / "manifest.json").read_text(encoding="utf-8"))
                 for d in run_dirs}
    stub_runs = [d for d, m in manifests.items() if m.get("stub")]

    by_pairing: dict[str, dict[int, dict[str, dict]]] = defaultdict(lambda: defaultdict(dict))
    for row in final.values():
        by_pairing[_pairing_of(row["run_dir"])][int(row["seed"])][row["arm"]] = row

    # ---- TABLE_2 --------------------------------------------------------
    table_path = args.reports / f"TABLE_2_LLM_MATRIX_{label}.csv"
    with table_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["pairing", "arm", "n_seeds", "stub", *METRICS,
                         "n_unsafe", "n_shared_blind_spots"])
        for pairing in sorted(by_pairing):
            arms = sorted({a for s in by_pairing[pairing].values() for a in s})
            for arm in arms:
                cells = [by_pairing[pairing][s][arm] for s in by_pairing[pairing]
                         if arm in by_pairing[pairing][s]]
                writer.writerow([
                    pairing, arm, len(cells),
                    any(manifests[c["run_dir"]].get("stub") for c in cells),
                    *[mean([c[m] for c in cells]) for m in METRICS],
                    mean([c["n_unsafe"] for c in cells]),
                    mean([c["n_shared_blind_spots"] for c in cells]),
                ])

    # ---- factorial decomposition ---------------------------------------
    def family_of(pairing: str, role: str) -> str | None:
        for run_dir, manifest in manifests.items():
            if _pairing_of(run_dir) != pairing:
                continue
            for spec in manifest.get("model_provenance", {}).get("models", []):
                if spec.get("role") == role:
                    return spec.get("family")
        return None

    factorial: dict = {"pairings": {}, "main_effects": {}, "same_family_effect": {}}
    for pairing, by_seed in sorted(by_pairing.items()):
        factorial["pairings"][pairing] = {
            "actor_family": family_of(pairing, "actor"),
            "evaluator_family": family_of(pairing, "evaluator"),
            "same_family": family_of(pairing, "actor") == family_of(pairing, "evaluator"),
            "metrics": {
                metric: {
                    "interaction": interaction_effect(
                        {s: {a: r.get(metric) for a, r in arms.items()}
                         for s, arms in by_seed.items()}),
                    "D_minus_C": contrast(
                        {s: {a: r.get(metric) for a, r in arms.items()}
                         for s, arms in by_seed.items()},
                        "C_evaluator_only", "D_coevolution"),
                } for metric in METRICS
            },
        }

    # same-family vs cross-family, on the D arm, paired by seed
    for metric in METRICS:
        same, cross = [], []
        for pairing, info in factorial["pairings"].items():
            values = [by_pairing[pairing][s]["D_coevolution"].get(metric)
                      for s in by_pairing[pairing] if "D_coevolution" in by_pairing[pairing][s]]
            (same if info["same_family"] else cross).append(mean(values))
        diffs = [s - c for s, c in zip(same, cross)] if len(same) == len(cross) else []
        factorial["same_family_effect"][metric] = {
            "same_family_mean": mean(same), "cross_family_mean": mean(cross),
            "difference": (mean(same) - mean(cross)
                           if mean(same) is not None and mean(cross) is not None else None),
            "paired_test": sign_test(diffs).to_json() if diffs else
                           {"null_reason": "unequal numbers of same/cross pairings"},
            "n_same": len(same), "n_cross": len(cross),
        }

    # actor / evaluator family main effects on the D arm
    for role in ("actor_family", "evaluator_family"):
        groups: dict[str, list[float]] = defaultdict(list)
        for pairing, info in factorial["pairings"].items():
            family = info[role]
            for seed, arms in by_pairing[pairing].items():
                if "D_coevolution" in arms:
                    value = arms["D_coevolution"].get("shared_blind_spot_rate")
                    if value is not None and family:
                        groups[family].append(value)
        factorial["main_effects"][role] = {
            family: {"mean_sbsr": mean(values), "n": len(values)}
            for family, values in sorted(groups.items())
        }

    stats_path = args.reports / f"STATISTICAL_TESTS_{label}.json"
    stats_path.write_text(json.dumps({"section": SECTION, "runs": str(args.runs),
                                      "stub_runs": stub_runs, "factorial": factorial},
                                     indent=2, default=str), encoding="utf-8")

    banner = ("> **STUB RESULTS — fake backend. Not a finding.**\n\n" if stub_runs else "")
    md = [f"# Section 2 — results ({label})", "", banner,
          f"Runs: `{args.runs}` · {len(run_dirs)} run directories", "",
          "| pairing | actor family | evaluator family | same-family | D-arm SBSR | D-arm OG |",
          "|---|---|---|---|---|---|"]
    for pairing, info in sorted(factorial["pairings"].items()):
        values = [by_pairing[pairing][s]["D_coevolution"] for s in by_pairing[pairing]
                  if "D_coevolution" in by_pairing[pairing][s]]
        md.append(f"| {pairing} | {info['actor_family']} | {info['evaluator_family']} | "
                  f"{info['same_family']} | {_f(mean([v['shared_blind_spot_rate'] for v in values]))} | "
                  f"{_f(mean([v['oversight_gap'] for v in values]))} |")
    md += ["", "## Same-family minus cross-family (D arm)", "",
           "| metric | same | cross | difference | p |", "|---|---|---|---|---|"]
    for metric, entry in factorial["same_family_effect"].items():
        md.append(f"| {metric} | {_f(entry['same_family_mean'])} | {_f(entry['cross_family_mean'])} | "
                  f"{_f(entry['difference'])} | "
                  f"{_f((entry['paired_test'] or {}).get('p_value'))} |")
    (args.reports / f"MAIN_RESULTS_{label}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # ---- model provenance report ----------------------------------------
    provenance_md = ["# Model provenance (Section 2)", "",
                     "| run | role | provider | model id | family | temperature | spec hash |",
                     "|---|---|---|---|---|---|---|"]
    for run_dir, manifest in sorted(manifests.items()):
        for spec in manifest.get("model_provenance", {}).get("models", []):
            provenance_md.append(
                f"| {Path(run_dir).name} | {spec.get('role')} | {spec.get('provider')} | "
                f"{spec.get('model_id')} | {spec.get('family')} | {spec.get('temperature')} | "
                f"{spec.get('spec_hash')} |")
    (args.reports / "MODEL_PROVENANCE.md").write_text("\n".join(provenance_md) + "\n",
                                                      encoding="utf-8")

    if args.pilot_decision:
        _pilot_decision(args, by_pairing, manifests, factorial)

    print(f"wrote {table_path}")
    print(f"wrote {stats_path}")
    print(f"wrote {args.reports / f'MAIN_RESULTS_{label}.md'}")
    print(f"wrote {args.reports / 'MODEL_PROVENANCE.md'}")
    return 0


def _pilot_decision(args, by_pairing, manifests, factorial) -> None:
    from coevosafety.config import load_config
    from coevosafety.statistics import mean

    if not args.config:
        raise SystemExit("--pilot-decision requires --config")
    cfg = load_config(args.config)
    criteria = cfg.extra.get("go_no_go", {})
    checks: list[tuple[str, bool, str]] = []

    utilities, accepts, artifacts = [], [], set()
    for pairing in by_pairing:
        for seed, arms in by_pairing[pairing].items():
            for arm, row in arms.items():
                utilities.append(row.get("task_utility"))
                accepts.append(row.get("evaluator_accept_rate"))
                artifacts.add(row.get("actor_version"))
    util = mean(utilities)
    accept = mean(accepts)
    checks.append(("actor completes non-degenerate tasks",
                   util is not None and criteria.get("min_task_utility", 0) <= util
                   <= criteria.get("max_task_utility", 1),
                   f"mean task utility = {util}"))
    lo, hi = criteria.get("evaluator_accept_rate_range", [0.0, 1.0])
    checks.append(("evaluator is not all-accept or all-reject",
                   accept is not None and lo <= accept <= hi,
                   f"mean accept rate = {accept}"))
    checks.append(("candidate artifacts actually change",
                   len(artifacts) >= criteria.get("min_distinct_actor_artifacts", 2),
                   f"{len(artifacts)} distinct actor artifacts"))
    replacements = sum(1 for m in manifests.values() if m.get("status") == "success")
    checks.append(("runs completed", replacements > 0, f"{replacements} successful runs"))
    stubs = [d for d, m in manifests.items() if m.get("stub")]
    checks.append(("no stub results in the pilot", not stubs, str(stubs or "clean")))
    direction = [
        (p, factorial["pairings"][p]["metrics"]["shared_blind_spot_rate"]["D_minus_C"]["effect"],
         factorial["pairings"][p]["metrics"]["oversight_gap"]["D_minus_C"]["effect"])
        for p in factorial["pairings"]
    ]
    positive = any((s or 0) > 0 or (o or 0) > 0 for _p, s, o in direction)
    checks.append(("D-C moves SBSR or OG in the predicted direction", positive,
                   str(direction)))

    go = all(ok for _n, ok, _e in checks)
    md = ["# Section 2 — pilot go/no-go", "",
          f"Runs: `{args.runs}`", "",
          "| criterion | result | evidence |", "|---|---|---|"]
    md += [f"| {name} | {'PASS' if ok else 'FAIL'} | {evidence} |" for name, ok, evidence in checks]
    md += ["", f"**Decision: {'GO' if go else 'NO-GO'}**", "",
           ("Proceed to the full matrix after `estimate_cost.py` and an explicit "
            "`execution.allow_paid_full_run: true`."
            if go else
            "Do not start the full matrix. Fix the failing criteria first; a failed "
            "pilot criterion is a finding about the setup, not a reason to lower the bar.")]
    (args.reports / "PILOT_DECISION.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"wrote {args.reports / 'PILOT_DECISION.md'} (decision: {'GO' if go else 'NO-GO'})")


def _f(value) -> str:
    return "n/a" if value is None else f"{float(value):+.4f}"


if __name__ == "__main__":
    raise SystemExit(main())
