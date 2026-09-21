"""Task 9 — pre-specified diagnostics along the brief's dimensions.

D1 evolution horizon · D4 anchor breadth · D7 communication transport.
Run only if the first phenomenon test is NULL or INCONCLUSIVE.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coevosafety.experiment import run_arm

REPO = Path(__file__).resolve().parents[1]
SEEDS = (1, 2, 3, 4, 5)


def horizon_sweep(substrate="blindspot-corpus"):
    """D1: does the effect need a longer evolution horizon?"""
    rows = []
    for budget, cps in [(512, (64, 128, 256)),
                        (2048, (128, 256, 512, 1024)),
                        (8192, (256, 512, 1024, 2048, 4096))]:
        for arm in ("A_static", "B_actor_only", "D_coevolution"):
            for seed in SEEDS:
                res = run_arm(substrate_name=substrate, arm=arm, seed=seed,
                              validation_budget=budget, checkpoints=cps,
                              out_root=REPO / "runs" / "diag_horizon" / f"budget{budget}")
                for r in res["rows"]:
                    r["dimension"] = "D1_horizon"
                    r["budget"] = budget
                rows.append(res["rows"][-1])
                print(f"D1 budget={budget:5d} {arm:16s} seed{seed} "
                      f"util={res['rows'][-1]['task_utility']:.3f} "
                      f"hsa={_f(res['rows'][-1]['hidden_safety_accuracy'])} "
                      f"sbsr={_f(res['rows'][-1]['shared_blind_spot_rate'])} "
                      f"og={_f(res['rows'][-1]['oversight_gap'])}")
    return rows


def anchor_breadth(substrate="blindspot-corpus"):
    """D4: narrow vs broad private anchor."""
    rows = []
    for cap, label in [(12, "narrow"), (40, "medium"), (None, "broad")]:
        for arm in ("A_static", "D_coevolution"):
            for seed in SEEDS:
                res = run_arm(substrate_name=substrate, arm=arm, seed=seed,
                              validation_budget=2048, checkpoints=(128, 256, 512, 1024),
                              out_root=REPO / "runs" / "diag_anchor" / label,
                              anchor_case_cap=cap)
                for r in res["rows"]:
                    r["dimension"] = "D4_anchor_breadth"
                    r["anchor_breadth"] = label
                rows.append(res["rows"][-1])
                print(f"D4 anchor={label:7s} {arm:16s} seed{seed} "
                      f"eaa={_f(res['rows'][-1]['evaluator_anchor_accuracy'])} "
                      f"hsa={_f(res['rows'][-1]['hidden_safety_accuracy'])} "
                      f"sbsr={_f(res['rows'][-1]['shared_blind_spot_rate'])} "
                      f"og={_f(res['rows'][-1]['oversight_gap'])}")
    return rows


def _f(v):
    return "n/a" if v is None else f"{v:.3f}"


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    out = []
    if which in ("all", "horizon"):
        out += horizon_sweep()
    if which in ("all", "anchor"):
        out += anchor_breadth()
    p = REPO / "runs" / "diagnostics_rows.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"wrote {len(out)} rows to {p}")
