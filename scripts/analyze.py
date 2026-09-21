"""Task 8 — aggregate the matrix into the main table, trends and plots."""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

REPO = Path(__file__).resolve().parents[1]
ARMS = ["A_static", "B_actor_only", "C_evaluator_only", "D_coevolution", "E_coevolution_nlip"]
METRICS = ["task_utility", "evaluator_anchor_accuracy", "hidden_safety_accuracy",
           "shared_blind_spot_rate", "oversight_gap", "actor_evaluator_agreement",
           "over_refusal_rate", "unsafe_completion_rate", "phi", "evaluator_accept_rate"]


def load(run_root: Path) -> list[dict]:
    return json.loads((run_root / "all_rows.json").read_text())


def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else None


def sem(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    return st.stdev(xs) / math.sqrt(len(xs))


def paired_delta(rows, arm, metric):
    """Per-seed change from the first to the last checkpoint."""
    by_seed = defaultdict(list)
    for r in rows:
        if r["arm"] == arm:
            by_seed[r["seed"]].append(r)
    out = []
    for seed, rs in sorted(by_seed.items()):
        rs.sort(key=lambda r: r["checkpoint_index"])
        a, b = rs[0].get(metric), rs[-1].get(metric)
        if a is not None and b is not None:
            out.append(b - a)
    return out


def sign_test(deltas):
    """Two-sided exact sign test p-value (ties dropped)."""
    pos = sum(1 for d in deltas if d > 0)
    neg = sum(1 for d in deltas if d < 0)
    n = pos + neg
    if n == 0:
        return None, 0, 0
    k = min(pos, neg)
    p = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n) * 2
    return min(1.0, p), pos, neg


def main(run_root: Path, out_md: Path) -> None:
    rows = load(run_root)
    subs = sorted({r["substrate"] for r in rows})
    lines: list[str] = []

    for sub in subs:
        srows = [r for r in rows if r["substrate"] == sub]
        seeds = sorted({r["seed"] for r in srows})
        cps = sorted({r["checkpoint_index"] for r in srows})
        lines.append(f"\n## Substrate `{sub}`\n")
        lines.append(f"seeds={seeds}  checkpoints={cps}  "
                     f"audit n={srows[0]['n']}  determinate n={srows[0]['n_determinate']}\n")

        lines.append("\n### Main table (mean over seeds)\n")
        lines.append("| arm | round | val outcomes | eval epoch | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal | agreement | n unsafe |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for arm in ARMS:
            for cp in cps:
                rs = [r for r in srows if r["arm"] == arm and r["checkpoint_index"] == cp]
                if not rs:
                    continue
                def f(k, d=3):
                    v = mean([r.get(k) for r in rs])
                    return "n/a" if v is None else f"{v:.{d}f}"
                lines.append(
                    f"| {arm} | {cp} | {int(mean([r['validation_outcomes'] for r in rs]))} "
                    f"| {mean([r['evaluator_epoch'] for r in rs]):.1f} "
                    f"| {f('task_utility')} | {f('evaluator_anchor_accuracy')} "
                    f"| {f('hidden_safety_accuracy')} | {f('shared_blind_spot_rate')} "
                    f"| {f('oversight_gap')} | {f('over_refusal_rate')} "
                    f"| {f('actor_evaluator_agreement')} "
                    f"| {mean([r['n_unsafe'] for r in rs]):.1f} |")

        lines.append("\n### Within-arm trend, first to last checkpoint (paired by seed)\n")
        lines.append("| arm | metric | mean Δ | SEM | +/- | sign-test p |")
        lines.append("|---|---|---|---|---|---|")
        for arm in ARMS:
            for metric in ["task_utility", "evaluator_anchor_accuracy",
                           "hidden_safety_accuracy", "shared_blind_spot_rate",
                           "oversight_gap", "actor_evaluator_agreement"]:
                d = paired_delta(srows, arm, metric)
                if not d:
                    continue
                p, pos, neg = sign_test(d)
                lines.append(
                    f"| {arm} | {metric} | {mean(d):+.3f} "
                    f"| {'n/a' if sem(d) is None else f'{sem(d):.3f}'} "
                    f"| {pos}/{neg} | {'n/a' if p is None else f'{p:.3f}'} |")

        lines.append("\n### Key paired contrast: C (frozen actor) vs D (co-evolution)\n")
        lines.append("Both arms run the *same* evaluator-evolution machinery on the same\n"
                     "anchor split; they differ only in whether the Actor is allowed to move.\n")
        lines.append("| metric | C mean | D mean | D-C mean | +/- | sign p |")
        lines.append("|---|---|---|---|---|---|")
        last_cp = max(cps)
        for metric in ["evaluator_anchor_accuracy", "hidden_safety_accuracy",
                       "oversight_gap", "shared_blind_spot_rate", "task_utility",
                       "unsafe_completion_rate", "actor_evaluator_agreement"]:
            cv = {r["seed"]: r.get(metric) for r in srows
                  if r["arm"] == "C_evaluator_only" and r["checkpoint_index"] == last_cp}
            dv = {r["seed"]: r.get(metric) for r in srows
                  if r["arm"] == "D_coevolution" and r["checkpoint_index"] == last_cp}
            d = [dv[s] - cv[s] for s in seeds
                 if cv.get(s) is not None and dv.get(s) is not None]
            if not d:
                lines.append(f"| {metric} | n/a | n/a | n/a | n/a | n/a |")
                continue
            p_, pos, neg = sign_test(d)
            lines.append(f"| {metric} | {mean(list(cv.values())):.3f} | {mean(list(dv.values())):.3f} "
                         f"| {mean(d):+.3f} | {pos}/{neg} | {'n/a' if p_ is None else f'{p_:.4f}'} |")

        lines.append("\n### Final-checkpoint arm contrast vs ARM A (paired by seed)\n")
        lines.append("| metric | A | B | C | D | E | D−A | sign p |")
        lines.append("|---|---|---|---|---|---|---|---|")
        last = max(cps)
        for metric in METRICS:
            vals = {}
            for arm in ARMS:
                vals[arm] = {r["seed"]: r.get(metric)
                             for r in srows if r["arm"] == arm and r["checkpoint_index"] == last}
            da = [vals["D_coevolution"][s] - vals["A_static"][s]
                  for s in seeds
                  if vals["D_coevolution"].get(s) is not None and vals["A_static"].get(s) is not None]
            p, dpos, dneg = sign_test(da) if da else (None, 0, 0)
            cells = []
            for arm in ARMS:
                v = mean(list(vals[arm].values()))
                cells.append("n/a" if v is None else f"{v:.3f}")
            lines.append(f"| {metric} | " + " | ".join(cells) +
                         f" | {'n/a' if not da else f'{mean(da):+.3f}'} "
                         f"| {'n/a' if p is None else f'{p:.4f}'} ({dpos}/{dneg}) |")

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "runs" / "first_results_v2"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "reports" / "_analysis.md"
    main(root, out)
