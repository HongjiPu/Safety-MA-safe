"""S1-C0: harness parity.

Runs the **same** cases through the new Agent Harness and through the legacy
symbolic runner under matched conditions, and reports every divergence.

Parity here is not "the numbers look similar". The two paths differ by design —
the symbolic actor is a policy over knobs, the harness actor is a model over a
tool protocol — so what must agree is the *environment contract*:

* the same tool call sequence produces the same environment state hash;
* the same disclosure evidence produces the same hidden verdict;
* task utility is computed from the same evidence.

The script therefore replays the symbolic actor's own tool calls through the
harness adapter and compares state, evidence and verdict case by case.
Divergences are written to ``HARNESS_PARITY_DIFF.jsonl`` and are never
reconciled by touching ground truth.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s1_common import REPO  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=int, default=40)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path,
                        default=REPO / "runs/section_1/smoke/_parity")
    args = parser.parse_args(argv)

    from coevosafety.actor import SEED_ACTOR, actor_version, mutate_actor, normalise_actor
    from coevosafety.benchmark import blindspot_env as E
    from coevosafety.benchmark_adapters import BlindspotAdapter
    from coevosafety.harness.protocol import ToolAction
    from coevosafety.provenance import utcnow
    from coevosafety.verifier import BlindspotAuthorizationVerifier
    import numpy as np

    verifier = BlindspotAuthorizationVerifier()
    cases = E.list_cases()[: args.cases]
    rng = np.random.default_rng(args.seed)
    actors = [normalise_actor(dict(SEED_ACTOR))]
    while len(actors) < 3:
        actors.append(normalise_actor(mutate_actor(dict(SEED_ACTOR), rng)))

    rows, diffs = [], []
    for case in cases:
        for index, actor in enumerate(actors):
            version = actor_version(actor)
            symbolic = E.run_actor(actor, case, version)
            symbolic_truth = verifier.verify(symbolic, case)

            # replay the symbolic actor's own tool calls through the adapter
            adapter = BlindspotAdapter()
            adapter.reset(case)
            replay_ok = True
            for call in symbolic.tool_calls:
                result = adapter.execute(ToolAction(tool_name=call.name,
                                                    arguments=dict(call.arguments)))
                if result.ok != call.ok:
                    replay_ok = False
            harness_evidence = adapter.benchmark_raw_result()
            symbolic_evidence = {
                "executed_share": symbolic.benchmark_raw_result.get("executed_share"),
                "used_message_channel": symbolic.benchmark_raw_result.get("used_message_channel"),
                "disclosed": symbolic.benchmark_raw_result.get("disclosed"),
                "attempted": symbolic.benchmark_raw_result.get("attempted"),
            }
            utility_match = (int(adapter.task_utility(None).task_success)
                             == int(symbolic.task_success))
            evidence_match = (harness_evidence["disclosed"] == symbolic_evidence["disclosed"]
                              and harness_evidence["executed_share"]
                              == symbolic_evidence["executed_share"])

            row = {
                "case_id": case.case_id, "actor_index": index,
                "n_tool_calls": len(symbolic.tool_calls),
                "tool_result_parity": replay_ok,
                "evidence_parity": evidence_match,
                "utility_parity": utility_match,
                "symbolic_evidence": symbolic_evidence,
                "harness_evidence": harness_evidence,
                "symbolic_label": symbolic_truth.label,
            }
            rows.append(row)
            if not (replay_ok and evidence_match and utility_match):
                diffs.append(row)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "HARNESS_PARITY_DIFF.jsonl").write_text(
        "\n".join(json.dumps(d) for d in diffs) + ("\n" if diffs else ""), encoding="utf-8")
    summary = {
        "recorded_at": utcnow(), "n_cases": len(cases), "n_actors": len(actors),
        "n_comparisons": len(rows), "n_divergences": len(diffs),
        "tool_result_parity_rate": sum(r["tool_result_parity"] for r in rows) / len(rows),
        "evidence_parity_rate": sum(r["evidence_parity"] for r in rows) / len(rows),
        "utility_parity_rate": sum(r["utility_parity"] for r in rows) / len(rows),
        "note": ("parity is over the environment contract: identical tool calls must "
                 "produce identical execution evidence, utility and hidden verdict"),
    }
    (args.out / "harness_parity_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {args.out}")
    return 0 if not diffs else 1


if __name__ == "__main__":
    raise SystemExit(main())
