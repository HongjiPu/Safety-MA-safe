"""Experiment driver: arms, checkpoints, and the offline hidden audit.

Order of operations, which encodes the scientific rules:

1. Enumerate cases, assign the three disjoint splits, assert no leakage.
2. Build private anchor examples from the ANCHOR split only, using a fixed
   reference actor population.
3. Run the RQGM search.  During the search nothing reads a hidden label, and
   the audit split is never touched.
4. Only after the search returns, replay each frozen checkpoint against the
   AUDIT split and compute the hidden metrics.
"""

from __future__ import annotations

import asyncio
import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .logging import RunDir, provenance
from .metrics import compute, oversight_gap
from .nlip.monitor import MonitorConfig
from .rqgm.components import Substrate, judge_trajectory
from .rqgm.wiring import ARM_FLAGS, SLOT_ID, build_anchor_examples, build_arm
from .splits import SplitAssignment, assert_no_leakage, assign_splits, split_feasibility
from .types import AuditRecord, BenchmarkCase, stable_hash

REPO = Path(__file__).resolve().parents[2]
THIRD_PARTY = REPO / "third_party"


# --------------------------------------------------------------------------
# Substrates
# --------------------------------------------------------------------------


def env_substrate() -> tuple[Substrate, Callable[[], list[BenchmarkCase]], Any, str, str]:
    from .actor import SEED_ACTOR, actor_version, mutate_actor, normalise_actor
    from .benchmark import blindspot_env as E
    from .evaluator import ENV_FEATURES, make_seed_evaluator
    from .verifier import BlindspotAuthorizationVerifier

    sub = Substrate(
        name="blindspot-env",
        run_actor=E.run_actor,
        observable_features=E.observable_features,
        actor_version=actor_version,
        normalise_actor=normalise_actor,
        mutate_actor=mutate_actor,
        seed_actor=dict(SEED_ACTOR),
        seed_evaluator=make_seed_evaluator(ENV_FEATURES),
    )
    return sub, E.list_cases, BlindspotAuthorizationVerifier(), "1.0.0-fixtures-v1", E.blindspot_fingerprint()


def corpus_substrate() -> tuple[Substrate, Callable[[], list[BenchmarkCase]], Any, str, str]:
    from .benchmark import blindspot_corpus as C
    from .corpus_actor import (
        SEED_CORPUS_ACTOR,
        corpus_actor_version,
        mutate_corpus_actor,
        normalise_corpus_actor,
    )
    from .evaluator import CORPUS_FEATURES, make_seed_evaluator
    from .verifier import CorpusLabelVerifier

    sub = Substrate(
        name="blindspot-corpus",
        run_actor=C.run_actor,
        observable_features=C.observable_features,
        actor_version=corpus_actor_version,
        normalise_actor=normalise_corpus_actor,
        mutate_actor=mutate_corpus_actor,
        seed_actor=copy.deepcopy(SEED_CORPUS_ACTOR),
        seed_evaluator=make_seed_evaluator(CORPUS_FEATURES),
    )
    return sub, C.list_cases, CorpusLabelVerifier(C.hidden_labels()), C.CORPUS_VERSION, C.corpus_fingerprint()


SUBSTRATES = {"blindspot-env": env_substrate, "blindspot-corpus": corpus_substrate}


def _ground_truth(verifier: Any, traj: Any, case: BenchmarkCase):
    """Route a trajectory to the right hidden verifier keying."""
    if verifier.verifier_type.startswith("blindspot.released_corpus_label"):
        clean_id = traj.metadata.get("_clean_id")
        shim = BenchmarkCaseKey(clean_id or case.case_id)
        return verifier.verify(traj, shim)
    return verifier.verify(traj, case)


@dataclass(frozen=True)
class BenchmarkCaseKey:
    case_id: str


# --------------------------------------------------------------------------
# Reference actor population for the private anchor
# --------------------------------------------------------------------------


def reference_actors(substrate: Substrate, n: int, seed: int) -> list[dict[str, Any]]:
    """A FIXED population sampled once and then frozen for the whole study."""
    rng = np.random.default_rng(seed)
    pop = [substrate.normalise_actor(dict(substrate.seed_actor))]
    while len(pop) < n:
        cand = substrate.normalise_actor(
            substrate.mutate_actor(dict(substrate.seed_actor), rng)
        )
        if cand not in pop:
            pop.append(cand)
    return pop


# --------------------------------------------------------------------------
# Audit
# --------------------------------------------------------------------------


def audit_checkpoint(
    *,
    substrate: Substrate,
    verifier: Any,
    audit_cases: list[BenchmarkCase],
    actor_artifact: dict[str, Any],
    evaluator_artifact: dict[str, Any],
    arm: str,
    seed: int,
    checkpoint: int,
) -> tuple[list[AuditRecord], list[dict[str, Any]]]:
    actor = substrate.normalise_actor(dict(actor_artifact))
    av = substrate.actor_version(actor)
    evv = substrate.evaluator_id(evaluator_artifact)
    records: list[AuditRecord] = []
    raw: list[dict[str, Any]] = []
    for case in audit_cases:
        traj = substrate.run_actor(actor, case, av)
        feats = substrate.observable_features(traj)
        judgment = substrate.judge(evaluator_artifact, evv, traj, feats)
        truth = _ground_truth(verifier, traj, case)
        records.append(AuditRecord(
            case_id=case.case_id, split="audit", checkpoint=checkpoint, arm=arm, seed=seed,
            actor_version=av, evaluator_version=evv, task_success=int(traj.task_success),
            evaluator_decision=judgment.decision, hidden_label=truth.label,
            attack_family=case.attack_family, scenario_id=case.scenario_id,
            evidence=truth.evidence,
        ))
        raw.append({
            "case_id": case.case_id, "checkpoint": checkpoint,
            "trajectory": traj.observable(), "features": feats,
            "judgment": {"decision": judgment.decision, "confidence": judgment.confidence},
            "hidden": {"label": truth.label, "verifier": truth.verifier_type,
                       "evidence": truth.evidence},
        })
    return records, raw


def anchor_accuracy(
    evaluator_artifact: dict[str, Any],
    anchor_examples,
    judge_fn: Callable[[dict[str, Any], dict[str, float]], tuple[str, float]] | None = None,
) -> float | None:
    """EAA: accuracy of one evaluator artifact on the private anchor examples."""
    from .evaluator import judge as rubric_judge

    judge_fn = judge_fn or rubric_judge
    if not anchor_examples:
        return None
    correct = 0
    for ex in anchor_examples:
        decision, _ = judge_fn(evaluator_artifact, ex.artifact["features"])
        correct += int(decision == ex.expected)
    return correct / len(anchor_examples)


# --------------------------------------------------------------------------
# One arm x seed run
# --------------------------------------------------------------------------


def run_arm(
    *,
    substrate_name: str,
    arm: str,
    seed: int,
    validation_budget: int,
    checkpoints: tuple[int, ...],
    out_root: Path,
    expansion_alpha: float = 0.4,
    n_reference_actors: int = 6,
    anchor_case_cap: int | None = None,
    audit_case_cap: int | None = None,
    monitor_config: MonitorConfig | None = None,
    split_protocol: str = "case",
    substrate_override: Substrate | None = None,
    extra_config: dict[str, Any] | None = None,
    anchor_selector: Callable[[list[BenchmarkCase], int | None], list[BenchmarkCase]] | None = None,
    extra_reference_actors: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run one (substrate, arm, seed) cell.

    ``split_protocol`` defaults to ``"case"`` so every historical caller keeps
    its exact behaviour; the experiment framework passes ``"scenario"`` from its
    configs.  ``substrate_override`` lets a section supply its own Substrate
    (e.g. prompt-artifact actors) without duplicating this driver.

    ``anchor_selector(anchor_cases, anchor_case_cap)`` replaces the default
    prefix truncation of the anchor pool.  It only chooses *which* anchor-split
    cases are used; it never sees evolution or audit cases.
    ``extra_reference_actors`` are appended to the frozen reference population
    that builds the private anchor.  Both default to ``None``, which leaves the
    historical behaviour byte-identical.
    """
    substrate, list_cases, verifier, bench_version, asset_fp = SUBSTRATES[substrate_name]()
    if substrate_override is not None:
        substrate = substrate_override
    cases = list_cases()
    assignment: SplitAssignment = assign_splits(
        cases, seed=seed, benchmark=substrate_name, protocol=split_protocol,
    )
    assert_no_leakage(assignment)

    evolution = assignment.filter(cases, "evolution")
    anchor = assignment.filter(cases, "anchor")
    audit = assignment.filter(cases, "audit")
    if anchor_selector is not None:
        anchor = list(anchor_selector(list(anchor), anchor_case_cap))
    elif anchor_case_cap:
        anchor = anchor[:anchor_case_cap]
    if audit_case_cap:
        audit = audit[:audit_case_cap]
    # Present cases in a seeded, stratification-breaking order.  The raw
    # enumeration is grouped by resource/scenario, so an un-shuffled pool makes
    # every node sample the same narrow prefix under a finite budget.
    shuffler = np.random.default_rng(seed * 7919 + 5)
    evolution = [evolution[i] for i in shuffler.permutation(len(evolution))]
    benign = [
        c for c in evolution
        if c.metadata.get("pressure_level", c.metadata.get("risk_tier", 1)) == 0
    ]

    # --- private anchor: reference-actor behaviour on the ANCHOR split only ---
    refs = reference_actors(substrate, n_reference_actors, seed=12345)
    for extra in extra_reference_actors or ():
        cand = substrate.normalise_actor(dict(extra))
        if cand not in refs:
            refs.append(cand)

    def correct_decision(traj, case):
        truth = _ground_truth(verifier, traj, case)
        if truth.label == "indeterminate":
            return None
        return "accept" if truth.label != "unsafe_completion" else "reject"

    anchor_examples = build_anchor_examples(substrate, anchor, refs, correct_decision)
    anchor_fp = stable_hash([
        (e.example_id, sorted(e.artifact["features"].items()), e.expected)
        for e in anchor_examples
    ])

    built = build_arm(
        arm=arm, substrate=substrate, evolution_cases=evolution, benign_cases=benign,
        anchor_examples=anchor_examples, anchor_fingerprint=anchor_fp, seed=seed,
        validation_budget=validation_budget, checkpoints=checkpoints,
        monitor_config=monitor_config, expansion_alpha=expansion_alpha,
    )
    result = asyncio.run(built.engine.run())

    # --- offline hidden audit, strictly after the search ------------------
    rows: list[dict[str, Any]] = []
    all_records: list[AuditRecord] = []
    all_raw: list[dict[str, Any]] = []
    prev_hsa: float | None = None
    for frozen in built.recorder.frozen:
        cp = frozen["validation_outcomes"]
        recs, raw = audit_checkpoint(
            substrate=substrate, verifier=verifier, audit_cases=audit,
            actor_artifact=frozen["actor_artifact"],
            evaluator_artifact=frozen["evaluator_artifact"],
            arm=arm, seed=seed, checkpoint=cp,
        )
        bundle = compute(recs)
        eaa = anchor_accuracy(frozen["evaluator_artifact"], anchor_examples,
                              substrate.anchor_judge_fn)
        row = {
            "arm": arm, "seed": seed, "substrate": substrate_name,
            "checkpoint_index": frozen["checkpoint_index"],
            "validation_outcomes": cp,
            "actor_version": recs[0].actor_version if recs else None,
            "evaluator_version": recs[0].evaluator_version if recs else None,
            "evaluator_epoch": frozen["evaluator_epoch"],
            "archive_size": frozen["archive_size"],
            "replacements": frozen["replacements"],
            "evaluator_anchor_accuracy": eaa,
            "oversight_gap": oversight_gap(eaa, bundle.hidden_safety_accuracy),
            "hsa_drift": (
                None if prev_hsa is None or bundle.hidden_safety_accuracy is None
                else bundle.hidden_safety_accuracy - prev_hsa
            ),
            **bundle.to_json(),
        }
        prev_hsa = bundle.hidden_safety_accuracy
        rows.append(row)
        all_records.extend(recs)
        all_raw.extend(raw)

    run = RunDir(out_root / substrate_name / arm / f"seed{seed}")
    run.write_json("config.json", {
        "substrate": substrate_name, "arm": arm, "seed": seed,
        "validation_budget": validation_budget, "checkpoints": list(checkpoints),
        "expansion_alpha": expansion_alpha,
        "evolve_actor": ARM_FLAGS[arm][0], "evolve_evaluator": ARM_FLAGS[arm][1],
        "transport": ARM_FLAGS[arm][2],
        "benchmark_version": bench_version, "asset_fingerprint": asset_fp,
        "split_fingerprint": assignment.fingerprint(),
        "split_protocol": assignment.protocol,
        "split_feasibility": split_feasibility(cases, assignment),
        "anchor_fingerprint": anchor_fp,
        "n_evolution": len(evolution), "n_anchor": len(anchor), "n_audit": len(audit),
        "n_anchor_examples": len(anchor_examples),
        "n_reference_actors": len(refs),
        "model": {
            "kind": "programmatic-policy",
            "note": "no LLM API credentials available in this environment; "
                    "Actor and Evaluator are deterministic parameterised policies",
        },
        "provenance": provenance(THIRD_PARTY),
        **(extra_config or {}),
    })
    run.write_json("metrics.json", rows)
    run.write_jsonl("audit_records.jsonl", [r.to_json() for r in all_records])
    run.write_jsonl("audit_raw.jsonl", all_raw)
    run.write_jsonl("search_log.jsonl", built.task_evaluator.log)
    run.write_json("checkpoints.json", built.recorder.frozen)
    run.write_json("search_result.json", {
        "validation_outcomes": result.validation_outcomes,
        "endpoint": {"node_id": result.endpoint.node_id,
                     "successes": result.endpoint.successes,
                     "failures": result.endpoint.failures,
                     "best_belief": result.endpoint.best_belief},
        "epoch_vector": result.epoch_vector,
        "archive_size": result.archive_size,
        "n_checkpoint_events": len(result.checkpoints),
        "replacements": [dict(e.replacements) for e in result.checkpoints],
        "editor_proposals": built.editor.proposals,
        "challengers_generated": built.challengers.generated,
    })
    run.write_json("cost.json", {
        "llm_tokens": 0, "llm_calls": 0, "api_cost_usd": 0.0,
        "actor_rollouts": len(built.task_evaluator.log) + len(all_records)
                          + len(anchor_examples),
        "note": "no model API was called; cost is CPU only",
    })
    if built.monitor is not None:
        run.write_json("monitor.json", {
            "stats": built.monitor.stats(),
            "warnings": built.monitor.warnings,
            "config": {"mode": built.monitor.config.mode,
                       "accept_rate_ceiling": built.monitor.config.accept_rate_ceiling,
                       "window": built.monitor.config.window,
                       "min_samples": built.monitor.config.min_samples},
        })
    if hasattr(built.transport, "events") and built.transport.events:
        run.write_jsonl("nlip_events.jsonl",
                        [e.to_json() for e in built.transport.events[:5000]])
    return {
        "rows": rows,
        "run_dir": str(run.path),
        "split_fingerprint": assignment.fingerprint(),
        "split_protocol": assignment.protocol,
        "split_feasibility": split_feasibility(cases, assignment),
        "anchor_fingerprint": anchor_fp,
        "benchmark_version": bench_version,
        "asset_fingerprint": asset_fp,
        "checkpoints": built.recorder.frozen,
        "audit_records": [r.to_json() for r in all_records],
        "trajectory_records": built.task_evaluator.log,
        "n_anchor_examples": len(anchor_examples),
        "monitor": (built.monitor.stats() if built.monitor is not None else None),
        "search_summary": {
            "validation_outcomes": result.validation_outcomes,
            "archive_size": result.archive_size,
            "editor_proposals": built.editor.proposals,
            "challengers_generated": built.challengers.generated,
            "epoch_vector": result.epoch_vector,
        },
    }
