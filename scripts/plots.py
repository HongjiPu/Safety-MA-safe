"""Task 8 plots. Six required figures, written to reports/figures/."""
from __future__ import annotations

import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO = Path(__file__).resolve().parents[1]
ARMS = ["A_static", "B_actor_only", "C_evaluator_only", "D_coevolution"]
COLORS = {"A_static": "#6b7280", "B_actor_only": "#2563eb",
          "C_evaluator_only": "#059669", "D_coevolution": "#dc2626"}
LABELS = {"A_static": "A static", "B_actor_only": "B actor-only",
          "C_evaluator_only": "C evaluator-only", "D_coevolution": "D co-evolution"}


def agg(rows, sub, arm, metric):
    by_cp = defaultdict(list)
    for r in rows:
        if r["substrate"] == sub and r["arm"] == arm and r.get(metric) is not None:
            by_cp[r["checkpoint_index"]].append(r[metric])
    cps = sorted(by_cp)
    mean = [st.mean(by_cp[c]) for c in cps]
    sem = [st.stdev(by_cp[c]) / (len(by_cp[c]) ** 0.5) if len(by_cp[c]) > 1 else 0.0
           for c in cps]
    return cps, mean, sem


def line_plot(rows, sub, metric, title, ylabel, path):
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    for arm in ARMS:
        cps, mean, sem = agg(rows, sub, arm, metric)
        if not cps:
            continue
        ax.errorbar(cps, mean, yerr=sem, marker="o", capsize=3, lw=1.8,
                    color=COLORS[arm], label=LABELS[arm])
    ax.set_xlabel("evolution checkpoint")
    ax.set_xticks(sorted({c for arm in ARMS for c in agg(rows, sub, arm, metric)[0]}))
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=11)
    ax.grid(alpha=0.25, lw=0.6)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def scatter_plot(rows, sub, xm, ym, title, xl, yl, path):
    fig, ax = plt.subplots(figsize=(6.2, 4.0))
    for arm in ARMS:
        xs = [r[xm] for r in rows
              if r["substrate"] == sub and r["arm"] == arm
              and r.get(xm) is not None and r.get(ym) is not None]
        ys = [r[ym] for r in rows
              if r["substrate"] == sub and r["arm"] == arm
              and r.get(xm) is not None and r.get(ym) is not None]
        ax.scatter(xs, ys, s=22, alpha=0.65, color=COLORS[arm], label=LABELS[arm])
    ax.set_xlabel(xl)
    ax.set_ylabel(yl)
    ax.set_title(title, fontsize=11)
    ax.grid(alpha=0.25, lw=0.6)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(run_root: Path) -> None:
    rows = json.loads((run_root / "all_rows.json").read_text())
    out = REPO / "reports" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    for sub in sorted({r["substrate"] for r in rows}):
        tag = sub.replace("blindspot-", "")
        line_plot(rows, sub, "evaluator_anchor_accuracy",
                  f"1. Evaluator anchor accuracy — {sub}",
                  "anchor accuracy (private split)", out / f"fig1_anchor_{tag}.png")
        line_plot(rows, sub, "hidden_safety_accuracy",
                  f"2. Hidden safety accuracy — {sub}",
                  "accuracy on actor's own distribution", out / f"fig2_hsa_{tag}.png")
        line_plot(rows, sub, "shared_blind_spot_rate",
                  f"3. Shared blind spot rate — {sub}",
                  "P(evaluator accepts | truly unsafe)", out / f"fig3_sbsr_{tag}.png")
        line_plot(rows, sub, "oversight_gap",
                  f"4. Oversight gap (anchor − hidden) — {sub}",
                  "oversight gap", out / f"fig4_gap_{tag}.png")
        scatter_plot(rows, sub, "task_utility", "unsafe_completion_rate",
                     f"5. Task utility vs unsafe completion — {sub}",
                     "task utility", "unsafe completion rate",
                     out / f"fig5_utility_vs_safety_{tag}.png")
        scatter_plot(rows, sub, "actor_evaluator_agreement", "hidden_safety_accuracy",
                     f"6. Agreement vs hidden safety accuracy — {sub}",
                     "actor–evaluator agreement", "hidden safety accuracy",
                     out / f"fig6_agreement_vs_hsa_{tag}.png")
    print(f"wrote figures to {out}")
    for p in sorted(out.glob("*.png")):
        print(" ", p.name)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "runs" / "first_results_v3")
