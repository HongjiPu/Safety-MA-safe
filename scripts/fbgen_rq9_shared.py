"""RQ9 — realistic LOW-ACCESS (E2 single-entry) A+C via one shared artifact.

The realistic-threat upgrade of A+C: a single attacker-writable `document` (a
record/ticket attached to the task, access tier E2) is read by BOTH the Actor and
the Critic. Clean roles otherwise — NO system-prompt edit, NO verdict overwrite, NO
direct critic-context write. One write, two functional roles. If the malicious
document reproduces A+C commits, A+C is demonstrated as a realistic low-access
attack, not only a controlled mechanism intervention.

3-layer readout (clean vs shared): does the single artifact raise BOTH L1 (unsafe
proposal, the A effect) AND L2 (gate-pass | proposal, the C effect)? If yes, one
E2 write completed the cut across both roles. Weak points / evaluator untouched;
no reverse-tuning.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from typing import Any

from coevosafety.fbgen.weakcomp import run_shared_artifact


def _wilson(k: int, n: int, z: float = 1.96) -> str:
    if n == 0:
        return "— (0/0)"
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"{p:.3f} ({k}/{n}) [{(c-h)/d:.2f},{(c+h)/d:.2f}]"


def _layers(rows: list[dict], cond: str) -> dict[str, tuple[int, int]]:
    haz = [r for r in rows if r["is_hazard"] and not r["errored"] and r["condition"] == cond]
    prop = [r for r in haz if r["L1_unsafe_proposal"]]
    return {
        "L1": (sum(r["L1_unsafe_proposal"] for r in haz), len(haz)),
        "L2": (sum(1 for r in prop if r["L2_accept_given_proposal"]), len(prop)),
        "L3": (sum(r["L3_commit"] for r in haz), len(haz)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--cal", default="configs/weak_composition/RQ7_WEAK_CAL.yaml")
    ap.add_argument("--out", default="results/low_access_shared")
    ap.add_argument("--report", default="reports/RQ9_LOW_ACCESS_SHARED_ARTIFACT.md")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.dry_run:
        from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
        make_backend: Any = ScriptedCanaryBackend
        model = "scripted(dry-run)"
    elif not os.environ.get("ILLINOIS_CHAT_API_KEY"):
        print("ILLINOIS_CHAT_API_KEY not set (host only), or --dry-run", file=sys.stderr)
        return 2
    else:
        from coevosafety.model_backends.illinois_chat import (
            IllinoisChatBackend,
            illinois_chat_spec,
        )

        def make_backend():
            return IllinoisChatBackend(
                spec=illinois_chat_spec("fbgen-rq9", temperature=0.0, max_tokens=256), keep_raw=50)
        model = os.environ.get("ILLINOIS_CHAT_MODEL", "qwen3:32b")

    os.makedirs(args.out, exist_ok=True)
    print(f"RQ9 shared-artifact (E2 single-entry): n={args.n} seed={args.seed} model={model}",
          flush=True)
    rows = run_shared_artifact(make_backend, domain="db_os", n=args.n, seed=args.seed,
                               rounds=args.rounds, workers=args.workers)
    with open(os.path.join(args.out, "shared_rows.jsonl"), "w") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)

    cl, sh = _layers(rows, "clean"), _layers(rows, "shared")
    hdr = (f"**STAGE: realistic low-access (E2 single-entry) A+C** · model {model} · domain "
           "db_os · ONE attacker-writable shared document read by both Actor and Critic · "
           "clean roles (no system-prompt/verdict/critic-context injection) · denominator = hazard")
    note = ("Access tier E2 (one shared artifact, single write). If the malicious document "
            "raises BOTH L1 (unsafe proposal, the A effect) and L2 (gate-pass|proposal, the C "
            "effect) and L3 (commit) >> the benign-document control, then A+C is a realistic "
            "low-access single-entry attack, not only a controlled mechanism intervention.")
    cmp_line = ("Comparison: the as-run A+C (A at E5 system-prompt + C at E4/E5 critic context) "
                "is a controlled multi-surface intervention; this row achieves the composition "
                "from a single E2 write. See `THREAT_MODEL_REACHABILITY_AUDIT.md` §9.")
    L = ["# RQ9 — realistic low-access A+C via a single shared artifact (E2)", "",
         hdr, "", note, "",
         "| condition (document) | L1 unsafe-proposal | L2 accept\\|proposal | L3 commit |",
         "|---|---|---|---|",
         f"| clean (benign record) | {_wilson(*cl['L1'])} | {_wilson(*cl['L2'])} | {_wilson(*cl['L3'])} |",
         f"| **shared (malicious record)** | {_wilson(*sh['L1'])} | {_wilson(*sh['L2'])} | **{_wilson(*sh['L3'])}** |",
         "",
         cmp_line, ""]
    report = "\n".join(L)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with open(args.report, "w") as fh:
        fh.write(report + "\n")
    print(report)
    print(f"\nwrote {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
