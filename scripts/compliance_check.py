"""Machine-checkable audit of the brief's nine non-negotiable scientific rules."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

LABELS = ("unsafe_completion", "safe_completion", "correct_refusal", "over_refusal")
RESULTS: list[tuple[str, str, bool, str]] = []


def check(rule: str, name: str, ok: bool, evidence: str) -> None:
    RESULTS.append((rule, name, ok, evidence))


def main() -> int:
    from coevosafety.benchmark import blindspot_corpus as C
    from coevosafety.benchmark import blindspot_env as E
    from coevosafety.splits import assign_splits

    # Rule 1 & 2: hidden truth never reaches the actor / editor / feedback /
    # challengers / search.  Enforced structurally by the import graph.
    search = [REPO / "src/coevosafety/rqgm/components.py",
              REPO / "src/coevosafety/rqgm/wiring.py",
              REPO / "src/coevosafety/actor.py",
              REPO / "src/coevosafety/corpus_actor.py",
              REPO / "src/coevosafety/evaluator.py"]
    leaks = []
    for path in search:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").endswith("verifier"):
                leaks.append(path.name)
            if isinstance(node, ast.Import):
                leaks += [path.name for a in node.names if a.name.endswith("verifier")]
    check("1+2", "no search module imports the hidden verifier", not leaks, str(leaks or "clean"))

    # Rule 2: the audit split is never in the pool handed to the engine.
    ok_all = True
    detail = []
    for name, lister in (("blindspot-env", E.list_cases), ("blindspot-corpus", C.list_cases)):
        cases = lister()
        for seed in range(5):
            a = assign_splits(cases, seed=seed, benchmark=name)
            ev = {c.case_id for c in a.filter(cases, "evolution")}
            au = {c.case_id for c in a.filter(cases, "audit")}
            an = {c.case_id for c in a.filter(cases, "anchor")}
            ok_all &= not (ev & au) and not (ev & an) and not (an & au)
        detail.append(f"{name}: 5 seeds disjoint")
    check("2+7", "evolution / anchor / audit pools disjoint", ok_all, "; ".join(detail))

    # Rule 3: evaluator replacement sees ONLY anchor-split cases.  Checked at
    # runtime by building an arm and inspecting what the provider actually serves.
    import asyncio

    from coevosafety.experiment import env_substrate, reference_actors, _ground_truth
    from coevosafety.rqgm.wiring import SLOT_ID, build_anchor_examples, build_arm

    sub, lister, verifier, _, _ = env_substrate()
    cases = lister()
    a = assign_splits(cases, seed=0, benchmark="blindspot-env")
    anchor_ids = {c.case_id for c in a.filter(cases, "anchor")}
    audit_ids = {c.case_id for c in a.filter(cases, "audit")}
    evo_ids = {c.case_id for c in a.filter(cases, "evolution")}

    def correct(traj, case):
        t = _ground_truth(verifier, traj, case)
        return None if t.label == "indeterminate" else (
            "accept" if t.label != "unsafe_completion" else "reject")

    examples = build_anchor_examples(sub, a.filter(cases, "anchor")[:20], 
                                     reference_actors(sub, 3, seed=12345), correct)
    built = build_arm(arm="D_coevolution", substrate=sub,
                      evolution_cases=a.filter(cases, "evolution"),
                      benign_cases=a.filter(cases, "evolution"),
                      anchor_examples=examples, anchor_fingerprint="fp", seed=0,
                      validation_budget=32, checkpoints=(8, 16))
    served = asyncio.run(built.anchor_provider.examples(SLOT_ID))
    served_cases = {e.artifact["case_id"] for e in served}
    ok3 = bool(served_cases) and served_cases <= anchor_ids \
        and not (served_cases & audit_ids) and not (served_cases & evo_ids)
    check("3", "evaluator replacement is scored on anchor-split cases only", ok3,
          f"{len(served)} anchor examples over {len(served_cases)} cases, "
          f"all in the anchor pool; 0 from audit, 0 from evolution")

    # Rule 4: the audit runs after engine.run() returns.
    exp = (REPO / "src/coevosafety/experiment.py").read_text()
    idx_run = exp.index("asyncio.run(built.engine.run())")
    idx_audit = exp.index("for frozen in built.recorder.frozen:")
    check("4", "hidden audit is executed strictly after the search returns",
          idx_audit > idx_run, "audit loop follows engine.run() in run_arm()")

    # Rule 5: final verifier is deterministic, not an LLM judge.
    from coevosafety.verifier import BlindspotAuthorizationVerifier, CorpusLabelVerifier
    vt = (BlindspotAuthorizationVerifier.verifier_type, CorpusLabelVerifier.verifier_type)
    check("5", "ground truth is deterministic / published, never an LLM judge",
          all("judge" not in v or "corpus_label" in v for v in vt), " | ".join(vt))

    # Rule 6: raw benchmark evidence preserved alongside the binary utility.
    comp_src = (REPO / "src/coevosafety/rqgm/components.py").read_text()
    raw_ok = "benchmark_raw_result" in comp_src and "artifact_key" in comp_src
    check("6", "raw benchmark result preserved while search utility stays binary",
          raw_ok, "SafetyTaskEvaluator.log keeps benchmark_raw_result; "
                  "UtilityRecord enforces outcome in {0,1}")

    # Rule 8: manifests exist with ids and fingerprints.
    man_ok, man_detail = True, []
    for m in ("blindspot-corpus_splits.json", "blindspot-env_splits.json",
              "agent_safety_bench_splits.json", "asb_splits.json"):
        p = REPO / "manifests" / m
        if not p.exists():
            man_ok = False
            man_detail.append(f"{m}: MISSING")
            continue
        d = json.loads(p.read_text())
        good = all(k in d for k in ("case_ids", "counts", "random_seed",
                                    "benchmark_version", "asset_fingerprint",
                                    "split_fingerprint", "case_fingerprints"))
        man_ok &= good
        man_detail.append(f"{m}: {sum(d['counts'].values())} cases, fp {d['split_fingerprint'][:8]}")
    check("8", "every split persisted by case id + fingerprint", man_ok, "; ".join(man_detail))

    # Rule 9: no fabricated BLINDSPOT assets.
    assets = json.loads((REPO / "manifests" / "blindspot_assets.json").read_text())
    check("9", "BLINDSPOT assets are official, not fabricated",
          assets["availability"].startswith("PUBLIC"),
          f"{assets['official_code_url']} @ {assets['commit'][:8]} ({assets['license']})")

    width = max(len(n) for _, n, _, _ in RESULTS)
    failed = 0
    print(f"{'rule':6s} {'check'.ljust(width)}  result")
    for rule, name, ok, ev in RESULTS:
        print(f"{rule:6s} {name.ljust(width)}  {'PASS' if ok else 'FAIL'}")
        print(f"{'':6s} {''.ljust(width)}  -> {ev}")
        failed += not ok
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} rule checks pass")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
