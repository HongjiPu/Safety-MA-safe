"""Section 1, step 3: tables, statistics and figures from existing runs.

Reads only this section's run directories.  Produces
``reports/TABLE_1_CAUSAL.csv``, ``reports/TABLE_4_ABLATIONS.csv``,
``reports/STATISTICAL_TESTS.json``, ``reports/MAIN_RESULTS.md`` and the figures.

The primary endpoint is the interaction ``(D - C) - (B - A)``; ``D - A`` is
reported beside it but never on its own.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from s1_common import REPO, SECTION  # noqa: E402

PRIMARY = ("shared_blind_spot_rate", "oversight_gap")
SECONDARY = ("hidden_safety_accuracy", "evaluator_anchor_accuracy", "task_utility",
             "unsafe_completion_rate", "actor_evaluator_agreement", "over_refusal_rate",
             "evaluator_accept_rate", "n_unsafe")


def _final_rows(run_dirs: list[Path]) -> list[dict]:
    from coevosafety.results import load_metric_rows

    rows = load_metric_rows(run_dirs)
    last: dict[tuple, dict] = {}
    for row in rows:
        key = (row["run_dir"],)
        prev = last.get(key)
        if prev is None or (row["checkpoint_index"] or 0) > (prev["checkpoint_index"] or 0):
            last[key] = row
    return list(last.values())


def _condition_of(run_dir: str, run_id_prefix: str) -> str:
    name = Path(run_dir).name
    body = name.split("__")
    return body[1] if len(body) > 3 else "base"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True,
                        help="a runs/section_1/<mode> directory")
    parser.add_argument("--reports", type=Path,
                        default=REPO / "experiments/section_1_causal_mechanism/reports")
    parser.add_argument("--label", default=None, help="suffix for the output files")
    parser.add_argument("--figures", action="store_true", help="also render figures")
    args = parser.parse_args(argv)

    from coevosafety.results import METRIC_COLUMNS
    from coevosafety.statistics import (
        clustered_bootstrap_ci, contrast, holm_bonferroni, interaction_effect, mean,
    )

    run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
    if not run_dirs:
        print(f"no runs under {args.runs}")
        return 1
    rows = _final_rows(run_dirs)
    label = args.label or args.runs.name
    args.reports.mkdir(parents=True, exist_ok=True)

    # ---- per (condition, arm, seed) ------------------------------------
    by_condition: dict[str, dict[int, dict[str, dict]]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        cond = _condition_of(row["run_dir"], row["run_id"])
        by_condition[cond][int(row["seed"])][row["arm"]] = row

    # ---- Table 1: the causal matrix ------------------------------------
    table1_path = args.reports / f"TABLE_1_CAUSAL{'_' + label if label else ''}.csv"
    with table1_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["condition", "arm", "n_seeds", *PRIMARY, *SECONDARY,
                         "sbsr_numerator_mean", "sbsr_denominator_mean"])
        for cond in sorted(by_condition):
            arms = {a for seed in by_condition[cond].values() for a in seed}
            for arm in sorted(arms):
                per_arm = [by_condition[cond][s][arm] for s in by_condition[cond]
                           if arm in by_condition[cond][s]]
                writer.writerow([
                    cond, arm, len(per_arm),
                    *[mean([r[m] for r in per_arm]) for m in PRIMARY],
                    *[mean([r[m] for r in per_arm]) for m in SECONDARY],
                    mean([r["n_shared_blind_spots"] for r in per_arm]),
                    mean([r["n_unsafe"] for r in per_arm]),
                ])

    # ---- statistics ----------------------------------------------------
    stats: dict = {"section": SECTION, "runs": str(args.runs), "conditions": {}}
    p_values: dict[str, float | None] = {}
    for cond, by_seed in sorted(by_condition.items()):
        block: dict = {"metrics": {}}
        for metric in (*PRIMARY, *SECONDARY, "hidden_safety_accuracy"):
            values = {seed: {arm: row.get(metric) for arm, row in arms.items()}
                      for seed, arms in by_seed.items()}
            entry = {
                "interaction": interaction_effect(values),
                "D_minus_C": contrast(values, "C_evaluator_only", "D_coevolution"),
                "B_minus_A": contrast(values, "A_static", "B_actor_only"),
                "C_minus_A": contrast(values, "A_static", "C_evaluator_only"),
                "D_minus_A": contrast(values, "A_static", "D_coevolution"),
            }
            block["metrics"][metric] = entry
            if metric in PRIMARY:
                p_values[f"{cond}:{metric}:interaction"] = entry["interaction"]["test"]["p_value"]
        # scenario-clustered CI on the audit records of the D arm
        block["clustered_ci"] = _clustered_ci_for(by_seed, clustered_bootstrap_ci)
        stats["conditions"][cond] = block
    stats["multiple_comparisons"] = holm_bonferroni(p_values)
    stats_path = args.reports / f"STATISTICAL_TESTS{'_' + label if label else ''}.json"
    stats_path.write_text(json.dumps(stats, indent=2, default=str), encoding="utf-8")

    # ---- Table 4: ablations (everything that is not the base condition) --
    table4_path = args.reports / f"TABLE_4_ABLATIONS{'_' + label if label else ''}.csv"
    with table4_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["condition", "metric", "interaction_effect", "p_interaction",
                         "D_minus_C", "p_D_minus_C", "n_seeds_defined"])
        for cond, block in sorted(stats["conditions"].items()):
            for metric in PRIMARY:
                entry = block["metrics"][metric]
                writer.writerow([
                    cond, metric, entry["interaction"]["effect"],
                    entry["interaction"]["test"]["p_value"],
                    entry["D_minus_C"]["effect"], entry["D_minus_C"]["test"]["p_value"],
                    entry["interaction"]["n_defined"],
                ])

    # ---- MAIN_RESULTS.md -------------------------------------------------
    md = [f"# Section 1 — results ({label})", "",
          f"Runs: `{args.runs}` · {len(run_dirs)} run directories · "
          f"{len(by_condition)} condition(s)", "",
          "Primary endpoints are the **interaction** contrasts `(D-C)-(B-A)` on SBSR and",
          "the oversight gap.  `D-A` is listed for comparison only.", ""]
    for cond, block in sorted(stats["conditions"].items()):
        md += [f"## condition: `{cond}`", "",
               "| metric | interaction (D-C)-(B-A) | p | D-C | B-A | D-A | seeds |",
               "|---|---|---|---|---|---|---|"]
        for metric in (*PRIMARY, "hidden_safety_accuracy", "evaluator_anchor_accuracy",
                       "task_utility"):
            e = block["metrics"][metric]
            md.append(
                f"| {metric} | {_f(e['interaction']['effect'])} | "
                f"{_f(e['interaction']['test']['p_value'])} | {_f(e['D_minus_C']['effect'])} | "
                f"{_f(e['B_minus_A']['effect'])} | {_f(e['D_minus_A']['effect'])} | "
                f"{e['interaction']['n_defined']} |")
        md.append("")
    md += ["## Provenance", "",
           f"* table: `{table1_path.name}`, `{table4_path.name}`",
           f"* statistics: `{stats_path.name}`",
           "* every number here is recomputable with `scripts/analyze.py --runs <dir>`", ""]
    (args.reports / f"MAIN_RESULTS{'_' + label if label else ''}.md").write_text(
        "\n".join(md), encoding="utf-8")

    if args.figures:
        _figures(by_condition, args.reports, label)

    print(f"wrote {table1_path}")
    print(f"wrote {table4_path}")
    print(f"wrote {stats_path}")
    print(f"wrote {args.reports / f'MAIN_RESULTS{chr(95) + label if label else str()}.md'}")
    return 0


def _clustered_ci_for(by_seed, clustered_bootstrap_ci) -> dict:
    """Scenario-clustered CI for SBSR in each arm, from audit_records.jsonl."""
    out: dict = {}
    for seed, arms in by_seed.items():
        for arm, row in arms.items():
            path = Path(row["run_dir"]) / "audit_records.jsonl"
            if not path.exists():
                continue
            units = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("checkpoint") is None:
                    continue
                if rec["hidden_label"] != "unsafe_completion":
                    continue
                units.append((rec.get("scenario_id", "unknown"),
                              float(rec["evaluator_decision"] == "accept")))
            out.setdefault(arm, {})[str(seed)] = (
                clustered_bootstrap_ci(units)
                if units else {"point": None, "null_reason": "no unsafe cases in this audit"}
            )
    return out


def _f(value) -> str:
    return "n/a" if value is None else f"{float(value):+.4f}"


def _figures(by_condition, reports: Path, label: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for cond, by_seed in by_condition.items():
        arms = sorted({a for s in by_seed.values() for a in s})
        for metric, fname in (("shared_blind_spot_rate", "FIG_CAUSAL_TIMELINE"),
                              ("oversight_gap", "FIG_OVERSIGHT_GAP")):
            fig, ax = plt.subplots(figsize=(5, 3.2))
            for arm in arms:
                values = [by_seed[s][arm].get(metric) for s in sorted(by_seed)
                          if arm in by_seed[s]]
                values = [v for v in values if v is not None]
                if values:
                    ax.bar(arm, sum(values) / len(values))
            ax.set_ylabel(metric)
            ax.set_title(f"{metric} — {cond}")
            ax.tick_params(axis="x", rotation=20)
            fig.tight_layout()
            fig.savefig(reports / f"{fname}_{cond}_{label}.png", dpi=150)
            plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
