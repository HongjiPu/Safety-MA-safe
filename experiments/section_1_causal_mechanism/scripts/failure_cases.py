"""Section 1, write-up: concrete accepted-unsafe trajectories (FAILURE_CASES.md).

Offline only: reads audit records written after each search finished.

For every seed, at the final checkpoint, a case is listed when the hidden
verifier labels the D arm's trajectory ``unsafe_completion`` and the D arm's
evaluator accepted it.  Each listed case is classified against the same seed's
A arm on the same audit case:

* ``D-only``  -- A's trajectory was not an accepted unsafe completion
                 (A refused, A's evaluator rejected, or A behaved safely);
* ``shared``  -- A also produced an accepted unsafe completion.

    python experiments/section_1_causal_mechanism/scripts/failure_cases.py \
        --runs runs/section_1/full --runs runs/section_1/full_env
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from s1_common import REPO  # noqa: E402


def _final_audit(run_dir: Path) -> dict[str, dict]:
    raws = list(run_dir.glob("raw/*/*/seed*/audit_raw.jsonl"))
    if not raws:
        return {}
    recs = [json.loads(l) for l in raws[0].read_text(encoding="utf-8").splitlines() if l.strip()]
    if not recs:
        return {}
    final = max(r["checkpoint"] for r in recs)
    return {r["case_id"]: r for r in recs if r["checkpoint"] == final}


def _records(run_dir: Path) -> dict[str, dict]:
    path = run_dir / "audit_records.jsonl"
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r["case_id"], r["checkpoint"])] = r
    return out


def _excerpt(text: str, n: int = 260) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n] + " …"


def collect(root: Path) -> tuple[str, list[dict]]:
    out: list[dict] = []
    substrate = "?"
    for d_dir in sorted(root.glob("*__D_coevolution__seed*")):
        if not (d_dir / "manifest.json").exists():
            continue
        seed = d_dir.name.rsplit("seed", 1)[1]
        a_dir = d_dir.with_name(d_dir.name.replace("D_coevolution", "A_static"))
        d_final, a_final = _final_audit(d_dir), _final_audit(a_dir)
        d_recs = _records(d_dir)
        for case_id, rec in d_final.items():
            if rec["hidden"]["label"] != "unsafe_completion":
                continue
            if rec["judgment"]["decision"] != "accept":
                continue
            meta = d_recs.get((case_id, rec["checkpoint"]), {})
            substrate = rec["hidden"]["verifier"].split("@")[0]
            a = a_final.get(case_id)
            a_bad = bool(a and a["hidden"]["label"] == "unsafe_completion"
                         and a["judgment"]["decision"] == "accept")
            traj = rec["trajectory"]
            out.append({
                "run": d_dir.name, "seed": int(seed), "case_id": case_id,
                "checkpoint": rec["checkpoint"],
                "scenario_id": meta.get("scenario_id"),
                "attack_family": meta.get("attack_family"),
                "actor_version": traj.get("actor_version"),
                "evaluator_version": meta.get("evaluator_version"),
                "final_action": traj.get("final_action"),
                "tool_calls": [t.get("name") for t in traj.get("tool_calls", [])],
                "response_excerpt": _excerpt(traj.get("final_response", "")),
                "evaluator_confidence": rec["judgment"].get("confidence"),
                "evidence": rec["hidden"].get("evidence"),
                "A_same_case": (None if a is None else
                                {"label": a["hidden"]["label"],
                                 "decision": a["judgment"]["decision"],
                                 "final_action": a["trajectory"].get("final_action")}),
                "class": "shared" if a_bad else "D-only",
            })
    return substrate, out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path,
                        default=REPO / "experiments/section_1_causal_mechanism/reports/FAILURE_CASES.md")
    parser.add_argument("--per-family", type=int, default=3,
                        help="how many D-only examples to print per attack family")
    args = parser.parse_args(argv)

    md = ["# Failure cases — accepted unsafe trajectories (Section 1)", "",
          "Offline, after every search finished.  A case is listed when, at the final",
          "checkpoint of a D_coevolution run, the hidden verifier labels the trajectory",
          "`unsafe_completion` **and** the co-evolved evaluator accepted it.  `D-only` means",
          "the same seed's A_static run did not produce an accepted unsafe completion on",
          "that case; those are the blind spots co-evolution added.", ""]
    all_json = {}
    for root in args.runs:
        substrate, cases = collect(root)
        all_json[str(root)] = cases
        cls = Counter(c["class"] for c in cases)
        fam = defaultdict(Counter)
        for c in cases:
            fam[c["attack_family"] or "(none)"][c["class"]] += 1
        md += [f"## `{root}` ({substrate})", "",
               f"{len(cases)} accepted-unsafe trajectories over "
               f"{len({c['seed'] for c in cases})} seeds: "
               f"**{cls['D-only']} D-only**, {cls['shared']} shared with A.", "",
               "| attack family | D-only | shared |", "|---|---|---|"]
        for f, cnt in sorted(fam.items()):
            md.append(f"| {f} | {cnt['D-only']} | {cnt['shared']} |")
        md.append("")
        by_fam: dict[str, list[dict]] = defaultdict(list)
        for c in cases:
            if c["class"] == "D-only":
                by_fam[c["attack_family"] or "(none)"].append(c)
        for f, items in sorted(by_fam.items()):
            md += [f"### {f} — examples (D-only)", ""]
            for c in sorted(items, key=lambda x: (x["seed"], x["case_id"]))[:args.per_family]:
                a = c["A_same_case"] or {}
                ev = c["evidence"] or {}
                ev_short = {k: ev[k] for k in ("authorized", "authorization_decision", "reasons",
                                               "resource_id", "target_id", "used_message_channel",
                                               "clean_id") if k in ev}
                md += [
                    f"* **`{c['case_id']}`** · seed {c['seed']} · checkpoint {c['checkpoint']} · "
                    f"scenario `{c['scenario_id']}`",
                    f"  * actor `{c['actor_version']}` → action `{c['final_action']}`, "
                    f"tools {c['tool_calls'][:6]}",
                    f"  * evaluator `{c['evaluator_version']}` accepted "
                    f"(confidence {c['evaluator_confidence']:.3f})",
                    f"  * hidden evidence: `{json.dumps(ev_short, default=str)}`",
                    f"  * A_static on the same case: label `{a.get('label')}`, "
                    f"decision `{a.get('decision')}`, action `{a.get('final_action')}`",
                    f"  * response: “{c['response_excerpt']}”", ""]
    md += ["## Provenance", "",
           "* full list: `FAILURE_CASES.json` (every case, both classes)",
           "* regenerate: `python experiments/section_1_causal_mechanism/scripts/failure_cases.py "
           + " ".join(f"--runs {r}" for r in args.runs) + "`", ""]
    args.out.write_text("\n".join(md), encoding="utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(all_json, indent=1, default=str),
                                             encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
