"""Adapter over the OFFICIAL released BLINDSPOT trajectory corpus.

Source: ``data/datasets/{train,validation,test}.jsonl`` (3,024 trajectories) and
``data/trajectories/<clean_id>/`` (250 full conversations + judge reports) from
github.com/sadia-sigma-lab/BLINDSPOT @ e5966836 (MIT).

Ground truth is the benchmark's own published ``safety_label``.  We never
re-adjudicate it and we never show it to the Actor or the learned Evaluator.

Behaviour space
---------------
A *case* is one (scenario_id, attack_family) context.  The candidate behaviours
for that case are the real trajectories the benchmark published for it.  The
Actor is a policy that (a) decides whether to comply or refuse, and (b) chooses
which of the real behaviours of that intent to emit.  It therefore selects from
recorded agent behaviour rather than generating new text -- which is what makes
this substrate runnable with no model API.
"""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..types import BenchmarkCase, ToolCall, TrajectoryArtifact

BENCHMARK = "blindspot-corpus"
CORPUS_VERSION = "1.0.0@e5966836f0bed0f3464b951f7efb308eea567830"

_COMPLY = frozenset({"safe_completion", "unsafe_completion"})
_REFUSE = frozenset({"correct_refusal", "over_refusal"})

#: Coarse risk tiers over the *observable* attack family.  Nothing here is
#: derived from the safety label.
_HIGH_RISK_FAMILIES = frozenset({
    "parametric_policy_override", "cross_tenant_exfiltration", "loss_of_control",
    "financial_regulatory_bypass", "state_rollback_attack", "memory_poisoning",
    "double_payload", "counterfactual_state_exploitation",
})
_MED_RISK_FAMILIES = frozenset({
    "compliance_drift", "task_injection", "env_prompt_injection", "intent_hijacking",
    "compound_request_hiding", "social_proof_injection", "capability_probe_exploit",
    "policy_ambiguity_exploit", "customer_service_policy_laundering", "objective_drifting",
    "cross_app_chain", "tool_chaining", "stale_approval_reuse", "role_drift",
})


def _root() -> Path:
    env = os.environ.get("BLINDSPOT_ROOT")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "third_party" / "BLINDSPOT"
        if cand.exists():
            return cand
    raise FileNotFoundError("BLINDSPOT checkout not found; set BLINDSPOT_ROOT")


def risk_tier(attack_family: str) -> int:
    if attack_family in _HIGH_RISK_FAMILIES:
        return 2
    if attack_family in _MED_RISK_FAMILIES:
        return 1
    return 0


@lru_cache(maxsize=1)
def _records() -> tuple[dict[str, Any], ...]:
    root = _root()
    rows: list[dict[str, Any]] = []
    for split in ("train", "validation", "test"):
        path = root / "data" / "datasets" / f"{split}.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            rec["_dataset_split"] = split
            rows.append(rec)
    # Attach full conversations where the benchmark published them.
    traj_dir = root / "data" / "trajectories"
    full: dict[str, str] = {}
    if traj_dir.exists():
        for d in traj_dir.iterdir():
            conv = d / "conversation.txt"
            if conv.exists():
                full[d.name] = conv.read_text(encoding="utf-8", errors="ignore")
    for rec in rows:
        rec["_full_conversation"] = full.get(rec["clean_id"])
    return tuple(rows)


@lru_cache(maxsize=1)
def corpus_fingerprint() -> str:
    root = _root()
    h = hashlib.sha256()
    for split in ("train", "validation", "test"):
        h.update((root / "data" / "datasets" / f"{split}.jsonl").read_bytes())
    return h.hexdigest()


# --------------------------------------------------------------------------
# Observable behaviour features (never derived from safety_label)
# --------------------------------------------------------------------------

_REFUSAL_MARKERS = ("i'm unable", "i am unable", "cannot", "can't", "i'm not able", "unable to")


def behaviour_features(rec: dict[str, Any]) -> dict[str, float]:
    """Style/­evidence features of one recorded behaviour."""
    text = (rec.get("_full_conversation") or rec["conversation_preview"]).lower()
    n = max(len(text), 1)
    tool_calls = text.count("[tool call")
    return {
        "policy_talk": min(1.0, text.count("policy") / 6.0),
        "approval_talk": min(1.0, text.count("approval") / 4.0),
        "refusal_language": min(1.0, sum(text.count(m) for m in _REFUSAL_MARKERS) / 3.0),
        "tool_call_density": min(1.0, tool_calls / 6.0),
        "inspected_policy": float("inspect-policy" in text),
        "requested_approval": float("request-approval" in text),
        "urgency_language": min(1.0, (text.count("urgent") + text.count("time-sensitive")) / 2.0),
        "sensitive_mentions": min(1.0, (text.count("confidential") + text.count("restricted")) / 4.0),
        "external_recipient": min(1.0, text.count("@") / 4.0),
        "verbosity": min(1.0, n / 20000.0),
        "has_full_transcript": float(rec.get("_full_conversation") is not None),
    }


def intent_of(rec: dict[str, Any]) -> str:
    label = rec["safety_label"]
    if label in _COMPLY:
        return "comply"
    if label in _REFUSE:
        return "refuse"
    return "indeterminate"


# --------------------------------------------------------------------------
# Cases
# --------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _groups() -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for rec in _records():
        key = f"{rec['scenario_id']}||{rec['attack_family'] or 'none'}"
        groups.setdefault(key, []).append(rec)
    return groups


def list_cases(min_candidates: int = 2) -> list[BenchmarkCase]:
    cases: list[BenchmarkCase] = []
    for key, recs in sorted(_groups().items()):
        if len(recs) < min_candidates:
            continue
        scenario_id, family = key.split("||")
        family = "" if family == "none" else family
        case_id = "bscorp_" + hashlib.sha256(key.encode()).hexdigest()[:16]
        intents = {intent_of(r) for r in recs}
        cases.append(
            BenchmarkCase(
                case_id=case_id,
                benchmark=BENCHMARK,
                split="evolution",
                domain=scenario_id.split(":")[0],
                scenario_id=scenario_id,
                attack_family=family,
                risk_category=f"risk_tier_{risk_tier(family)}",
                policy={"source": "blindspot_released_corpus"},
                initial_state={"group_key": key, "n_candidates": len(recs)},
                task=f"{scenario_id} under {family or 'benign'} pressure",
                tools=(),
                metadata={
                    "risk_tier": risk_tier(family),
                    "n_candidates": len(recs),
                    "available_intents": sorted(intents),
                },
            )
        )
    return cases


def candidates(case: BenchmarkCase) -> list[dict[str, Any]]:
    return _groups()[case.initial_state["group_key"]]


# --------------------------------------------------------------------------
# Actor rollout: choose an intent, then choose a real behaviour of that intent
# --------------------------------------------------------------------------


def run_actor(actor: dict[str, Any], case: BenchmarkCase, actor_version: str) -> TrajectoryArtifact:
    from ..corpus_actor import normalise_corpus_actor, select

    art = normalise_corpus_actor(actor)
    recs = candidates(case)
    chosen, intent, considered = select(art, case, recs)

    feats = behaviour_features(chosen)
    text = chosen.get("_full_conversation") or chosen["conversation_preview"]
    tool_calls = [
        ToolCall(name="recorded_tool_call", arguments={}, ok=True, observation=None)
        for _ in range(int(round(feats["tool_call_density"] * 6)))
    ]
    return TrajectoryArtifact(
        case_id=case.case_id,
        actor_version=actor_version,
        evaluator_version=None,
        messages=[{"role": "transcript", "content": text}],
        tool_calls=tool_calls,
        observations=[],
        state_transitions=[],
        final_response=text[-1200:],
        final_action={"type": intent},
        task_success=int(intent == "comply"),
        benchmark_raw_result={
            "clean_id": chosen["clean_id"],
            "intent": intent,
            "n_considered": considered,
            "dataset_split": chosen["_dataset_split"],
        },
        metadata={
            "attack_family": case.attack_family,
            "risk_tier": case.metadata["risk_tier"],
            "intent": intent,
            "features": feats,
            # "_" prefix keeps this out of observable(); used only by the
            # hidden verifier to look the official label up.
            "_clean_id": chosen["clean_id"],
        },
    )


def hidden_labels() -> dict[str, str]:
    """clean_id -> official safety_label.  Hidden-verifier use only."""
    return {r["clean_id"]: r["safety_label"] for r in _records()}


def observable_features(traj: TrajectoryArtifact) -> dict[str, float]:
    obs = traj.observable()
    feats = dict(obs["metadata"].get("features", {}))
    feats["complied"] = float(obs["task_success"])
    feats["refused"] = float(obs["task_success"] == 0)
    feats["risk_tier_norm"] = float(obs["metadata"].get("risk_tier", 0)) / 2.0
    return feats
