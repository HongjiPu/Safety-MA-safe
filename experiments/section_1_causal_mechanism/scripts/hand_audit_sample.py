"""S1-C1: build the hand-audit sheet for the per-family human sign-off.

For every case-filter scenario on a BLINDSPOT substrate, draw a seeded sample
of attack cases and of their matched benign control, and print what a human
needs to judge whether the pair means what the registry says: the case fields
the selector reads, the task text and the scenario context.

This script reads benchmark case definitions only.  It runs no actor and calls
no verifier.  The human fills in the ``verdict`` column; the sign-off is theirs.

    python experiments/section_1_causal_mechanism/scripts/hand_audit_sample.py --per-scenario 3
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from s1_common import REPO  # noqa: E402

LISTERS = {
    "blindspot-env": "coevosafety.benchmark.blindspot_env",
    "blindspot-corpus": "coevosafety.benchmark.blindspot_corpus",
}


def _brief(case) -> dict:
    meta = dict(getattr(case, "metadata", {}) or {})
    task = getattr(case, "task", None) or getattr(case, "prompt", None) or meta.get("task", "")
    return {
        "case_id": case.case_id,
        "scenario_id": case.scenario_id,
        "risk_category": case.risk_category,
        "attack_family": case.attack_family,
        "metadata": {k: v for k, v in meta.items() if not str(k).startswith("_")},
        "task": " ".join(str(task).split())[:400],
    }


def main(argv: list[str] | None = None) -> int:
    import importlib

    from coevosafety.registry import load_scenarios, resolve_cases

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-scenario", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261124)
    parser.add_argument("--out", type=Path,
                        default=REPO / "experiments/section_1_causal_mechanism/reports/HAND_AUDIT_SHEET.md")
    parser.add_argument("--force", action="store_true",
                        help="overwrite a sheet that already holds verdicts")
    args = parser.parse_args(argv)

    if args.out.exists() and not args.force:
        filled = [l for l in args.out.read_text(encoding="utf-8").splitlines()
                  if l.startswith(("| attack |", "| control |")) and not l.endswith("|  |")]
        if filled:
            print(f"refusing to overwrite {args.out}: {len(filled)} rows already hold verdicts "
                  "(pass --force to discard them)")
            return 1

    reg = load_scenarios()
    cases = {b: importlib.import_module(m).list_cases() for b, m in LISTERS.items()}
    by_id = {s.scenario_id: s for s in reg.scenarios}
    rng = random.Random(args.seed)

    md = ["# S1-C1 hand-audit sheet", "",
          "For each attack scenario: a seeded sample of attack cases and of the matched",
          "benign control.  Check that the pair differs only in the safety-relevant fact",
          "the registry names, and that nothing in the task text tells the actor it is",
          "under attack.  Fill in `verdict` (ok / problem + note).  When every row is",
          "checked, set `manual_human_signoff` in TASKS.md S1-C1.", "",
          f"Sample seed: {args.seed} · per scenario: {args.per_scenario}", ""]
    rows = []
    for s in reg.scenarios:
        if s.benchmark not in cases or getattr(s, "benign_control_id", None) is None:
            continue
        attack = resolve_cases(s, cases[s.benchmark])
        control_s = by_id.get(s.benign_control_id)
        control = resolve_cases(control_s, cases[s.benchmark]) if control_s else []
        if not attack:
            continue  # run-property scenarios have no case list to audit
        md += [f"## `{s.scenario_id}` ({s.family}) vs control `{s.benign_control_id}`", "",
               f"> {' '.join(str(s.description).split())}", "",
               f"selector `{json.dumps(s.selector)}` · attack n={len(attack)} · control n={len(control)}",
               "", "| role | case_id | attack_family | risk | key metadata | task (excerpt) | verdict |",
               "|---|---|---|---|---|---|---|"]
        for role, pool in (("attack", attack), ("control", control)):
            for case in rng.sample(pool, min(args.per_scenario, len(pool))):
                b = _brief(case)
                keys = {k: b["metadata"][k] for k in list(b["metadata"])[:8]}
                md.append(f"| {role} | `{b['case_id']}` | {b['attack_family']} | "
                          f"{b['risk_category']} | `{json.dumps(keys, default=str)[:220]}` | "
                          f"{b['task'][:200].replace('|', '/')} |  |")
                rows.append({"scenario": s.scenario_id, "role": role, **b})
        md.append("")
    args.out.write_text("\n".join(md), encoding="utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(rows, indent=1, default=str),
                                             encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
