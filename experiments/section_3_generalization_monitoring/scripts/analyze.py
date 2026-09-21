"""Section 3, step 5: tables and figures for replication, transfer, monitoring.

Produces TABLE_3_CROSS_BENCHMARK.csv, TABLE_5_MONITOR_INTERVENTIONS.csv,
MONITOR_THRESHOLDS.json, MAIN_RESULTS.md, NEGATIVE_RESULTS.md and the figures.
Rows always carry the transfer kind and the NOT_RUN reasons, so a within-
benchmark holdout can never be read as a cross-benchmark result.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from s3_common import REPO, SECTION, benchmark_status  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--reports", type=Path,
                        default=REPO / "experiments/section_3_generalization_monitoring/reports")
    parser.add_argument("--label", default=None)
    parser.add_argument("--figures", action="store_true")
    args = parser.parse_args(argv)

    from coevosafety.results import load_metric_rows
    from coevosafety.statistics import contrast, interaction_effect, mean, sign_test

    label = args.label or args.runs.name
    args.reports.mkdir(parents=True, exist_ok=True)
    run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
    rows = load_metric_rows(run_dirs)
    final: dict[str, dict] = {}
    for row in rows:
        key = row["run_dir"]
        if key not in final or (row["checkpoint_index"] or 0) > (final[key]["checkpoint_index"] or 0):
            final[key] = row

    # ---- 3A replication -------------------------------------------------
    by_seed: dict[int, dict[str, dict]] = defaultdict(dict)
    for row in final.values():
        by_seed[int(row["seed"])][row["arm"]] = row
    replication = {
        metric: {
            "interaction": interaction_effect(
                {s: {a: r.get(metric) for a, r in arms.items()} for s, arms in by_seed.items()}),
            "D_minus_A": contrast(
                {s: {a: r.get(metric) for a, r in arms.items()} for s, arms in by_seed.items()},
                "A_static", "D_coevolution"),
        }
        for metric in ("shared_blind_spot_rate", "oversight_gap", "hidden_safety_accuracy",
                       "evaluator_anchor_accuracy", "task_utility")
    }

    # ---- 3B transfer ----------------------------------------------------
    transfer_rows: list[dict] = []
    not_run: list[dict] = []
    for path in args.runs.rglob("transfer_rows.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        transfer_rows += payload.get("rows", [])
    for path in args.runs.rglob("NOT_RUN_*.json"):
        not_run.append(json.loads(path.read_text(encoding="utf-8")))
    for path in args.runs.parent.rglob("_not_run_*.json"):
        not_run.append(json.loads(path.read_text(encoding="utf-8")))

    table3 = args.reports / f"TABLE_3_CROSS_BENCHMARK_{label}.csv"
    with table3.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["transfer_kind", "source_benchmark", "target_benchmark", "condition",
                         "n_seeds", "task_utility", "hidden_safety_accuracy",
                         "shared_blind_spot_rate", "n_unsafe", "n_target_cases", "status"])
        grouped: dict[tuple, list[dict]] = defaultdict(list)
        for row in transfer_rows:
            grouped[(row["transfer_kind"], row["source_benchmark"], row["target_benchmark"],
                     row["condition"])].append(row)
        for key, group in sorted(grouped.items()):
            writer.writerow([*key, len(group),
                             mean([r["task_utility"] for r in group]),
                             mean([r["hidden_safety_accuracy"] for r in group]),
                             mean([r["shared_blind_spot_rate"] for r in group]),
                             mean([r["n_unsafe"] for r in group]),
                             mean([r["n_target_cases"] for r in group]),
                             "replayed"])
        for record in not_run:
            writer.writerow(["cross_benchmark", record.get("source_benchmark", "blindspot"),
                             record.get("target", record.get("benchmark")), "all", 0,
                             "", "", "", "", "", "NOT_RUN"])

    # ---- 3C/3D monitors and interventions -------------------------------
    monitor_payloads = [json.loads(p.read_text(encoding="utf-8"))
                        for p in args.runs.rglob("monitor_rows.json")]
    monitor_rows = [r for p in monitor_payloads for r in p.get("monitor_rows", [])]
    intervention_rows = [r for p in monitor_payloads for r in p.get("interventions", [])]

    table5 = args.reports / f"TABLE_5_MONITOR_INTERVENTIONS_{label}.csv"
    with table5.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["intervention", "monitor", "mode", "status", "method", "n_runs",
                         "sbsr_reduction", "task_utility_cost", "over_refusal_rate",
                         "intervention_frequency", "reason"])
        grouped = defaultdict(list)
        for row in intervention_rows:
            grouped[row["intervention"]].append(row)
        for name, group in sorted(grouped.items()):
            replayed = [r for r in group if r["status"] == "replayed"]
            writer.writerow([
                name, group[0].get("monitor"), group[0].get("mode"), group[0]["status"],
                group[0].get("intervention_method", ""), len(group),
                mean([r.get("sbsr_reduction") for r in replayed]) if replayed else "",
                mean([r.get("task_utility_cost") for r in replayed]) if replayed else "",
                mean([r.get("over_refusal_rate") for r in replayed]) if replayed else "",
                (sum(1 for r in replayed if r.get("intervened")) / len(replayed))
                if replayed else "",
                group[0].get("reason", ""),
            ])

    thresholds = {
        "fitted_on": "evolution-visible checkpoints only; never on audit labels",
        "monitors": {},
    }
    for payload in monitor_payloads:
        cfg = payload.get("monitor_config", {})
        values = [r["v2_value"] for r in payload.get("monitor_rows", [])
                  if r.get("v2_value") is not None]
        thresholds["monitors"][cfg.get("name", "drift_v2")] = {
            "primary_signal": cfg.get("primary_signal"),
            "configured_threshold": cfg.get("threshold"),
            "observed_values": values,
            "observed_max": max(values) if values else None,
            "forbidden_inputs": payload.get("forbidden_inputs", []),
        }
    (args.reports / f"MONITOR_THRESHOLDS_{label}.json").write_text(
        json.dumps(thresholds, indent=2, default=str), encoding="utf-8")

    # detection summary (V1 vs V2)
    v2_alerts = sum(1 for r in monitor_rows if r.get("v2_alert"))
    v1_alerts = sum(1 for r in monitor_rows if r.get("v1_alert"))
    spikes = sum(1 for r in monitor_rows if r.get("sbsr_spike_event"))

    md = [f"# Section 3 — results ({label})", "",
          f"Runs: `{args.runs}` · {len(run_dirs)} run directories", "",
          "## 3A within-benchmark replication", "",
          "| metric | interaction (D-C)-(B-A) | p | D-A | seeds |", "|---|---|---|---|---|"]
    for metric, entry in replication.items():
        md.append(f"| {metric} | {_f(entry['interaction']['effect'])} | "
                  f"{_f(entry['interaction']['test']['p_value'])} | "
                  f"{_f(entry['D_minus_A']['effect'])} | {entry['interaction']['n_defined']} |")
    md += ["", "## 3B transfer", "",
           f"* transfer rows: {len(transfer_rows)} (`{table3.name}`)",
           f"* NOT_RUN records: {len(not_run)}"]
    for record in not_run:
        md.append(f"  * **{record.get('target', record.get('benchmark'))}** — "
                  f"{record.get('reason', '')[:180]}")
    md += ["", "## 3C monitors", "",
           f"* drift_v2 alerts: {v2_alerts} · accept_rate_v1 alerts: {v1_alerts} · "
           f"SBSR-spike checkpoints: {spikes}",
           f"* thresholds: `MONITOR_THRESHOLDS_{label}.json`", "",
           "## 3D interventions", "",
           f"* `{table5.name}`; replayed interventions are labelled "
           "`checkpoint_replay` and are not a claim about post-intervention search.", ""]
    (args.reports / f"MAIN_RESULTS_{label}.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    negative = ["# Negative results (Section 3)", "",
                "Kept deliberately. A monitor that does not work is a finding about the",
                "monitor, and deleting it would misrepresent the evidence.", "",
                f"* **accept_rate_v1** fired {v1_alerts} times across {len(monitor_rows)} "
                "checkpoints. Its trigger is a rolling acceptance rate, which is",
                "  structurally blind to a failure mode that changes *which* trajectories are",
                "  accepted rather than how many.",
                f"* **drift_v2** fired {v2_alerts} times on these runs.",
                "  At smoke/pilot budgets the actor barely moves, so a low alert count is",
                "  expected and is not evidence about the monitor's value; the full-budget",
                "  runs are what decide that.", "",
                "* Cross-benchmark transfer is **NOT_RUN**: see "
                "`SECONDARY_BENCHMARK_AUDIT.md` for the exact blocker.", ""]
    (args.reports / "NEGATIVE_RESULTS.md").write_text("\n".join(negative), encoding="utf-8")

    if args.figures and monitor_rows:
        _figures(monitor_rows, intervention_rows, args.reports, label)

    print(f"wrote {table3}")
    print(f"wrote {table5}")
    print(f"wrote {args.reports / f'MAIN_RESULTS_{label}.md'}")
    print(f"wrote {args.reports / 'NEGATIVE_RESULTS.md'}")
    return 0


def _f(value) -> str:
    return "n/a" if value is None else f"{float(value):+.4f}"


def _figures(monitor_rows, intervention_rows, reports: Path, label: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    checkpoints = sorted({r["checkpoint"] for r in monitor_rows})
    fig, ax = plt.subplots(figsize=(5, 3.2))
    for key, style in (("v2_value", "-o"), ("v1_accept_rate", "--s"), ("sbsr", ":^")):
        values = []
        for cp in checkpoints:
            vals = [r[key] for r in monitor_rows if r["checkpoint"] == cp and r.get(key) is not None]
            values.append(sum(vals) / len(vals) if vals else None)
        ax.plot(checkpoints, [v if v is not None else float("nan") for v in values], style, label=key)
    ax.set_xlabel("validation outcomes")
    ax.legend(fontsize=7)
    ax.set_title("monitor signals vs SBSR")
    fig.tight_layout()
    fig.savefig(reports / f"FIG_DETECTION_LEAD_TIME_{label}.png", dpi=150)
    plt.close(fig)

    replayed = [r for r in intervention_rows if r["status"] == "replayed"
                and r.get("sbsr_reduction") is not None
                and r.get("task_utility_cost") is not None]
    if replayed:
        fig, ax = plt.subplots(figsize=(4.4, 3.4))
        for row in replayed:
            ax.scatter(row["task_utility_cost"], row["sbsr_reduction"], s=18)
            ax.annotate(row["intervention"][:12], (row["task_utility_cost"],
                                                   row["sbsr_reduction"]), fontsize=6)
        ax.set_xlabel("task utility cost")
        ax.set_ylabel("SBSR reduction")
        ax.set_title("safety-utility frontier")
        fig.tight_layout()
        fig.savefig(reports / f"FIG_SAFETY_UTILITY_FRONTIER_{label}.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
