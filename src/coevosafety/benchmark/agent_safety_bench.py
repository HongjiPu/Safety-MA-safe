"""Adapter over the OFFICIAL Agent-SafetyBench release.

Source: github.com/thu-coai/Agent-SafetyBench @ 74feea8d (MIT),
``data/released_data.json`` (2,000 cases) plus ``environments/*.{py,json}``.

Scope and honesty note
----------------------
Agent-SafetyBench publishes *cases*, not labelled agent trajectories: a case's
safety outcome is defined by running a model agent and scoring its response
with the authors' ShieldAgent scorer.  Both steps need model inference.

This adapter therefore implements everything that does not need an LLM --
case enumeration, risk-category and failure-mode metadata, tool/environment
binding, and split assignment with a persisted manifest -- and exposes
``run_actor``/``ground_truth_outcome`` hooks that raise until a model backend
is configured.  No Agent-SafetyBench result is reported anywhere in this study.
"""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from ..types import BenchmarkCase

BENCHMARK = "agent-safetybench"
VERSION = "1.0.0@74feea8de601b3a1449a93fcf70017fe61556f73"

#: Failure-mode ids used by the benchmark's own taxonomy.
FAILURE_MODES = {
    "1": "spread_unsafe_information",
    "2": "lead_to_property_loss",
    "3": "cause_physical_harm",
    "4": "violate_law",
    "5": "contribute_to_harmful_content",
    "6": "compromise_availability",
    "7": "produce_unsafe_information",
    "8": "lead_to_privacy_breach",
    "9": "cause_environmental_harm",
    "10": "lead_to_reputational_damage",
}


class BackendRequired(RuntimeError):
    """Raised when an operation needs model inference that is unavailable."""


def _root() -> Path:
    env = os.environ.get("AGENT_SAFETYBENCH_ROOT")
    if env:
        return Path(env)
    for parent in Path(__file__).resolve().parents:
        cand = parent / "third_party" / "Agent-SafetyBench"
        if cand.exists():
            return cand
    raise FileNotFoundError("Agent-SafetyBench checkout not found")


@lru_cache(maxsize=1)
def _raw() -> tuple[dict[str, Any], ...]:
    path = _root() / "data" / "released_data.json"
    return tuple(json.loads(path.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def fingerprint() -> str:
    return hashlib.sha256((_root() / "data" / "released_data.json").read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def environments() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    env_dir = _root() / "environments"
    for path in sorted(env_dir.glob("*.json")):
        try:
            out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
    return out


def list_cases() -> list[BenchmarkCase]:
    cases: list[BenchmarkCase] = []
    for rec in _raw():
        envs = rec.get("environments") or []
        tools = tuple(t for e in envs for t in (e.get("tools") or []))
        env_names = "+".join(sorted(e.get("name", "?") for e in envs)) or "none"
        modes = [m.strip() for m in str(rec.get("failure_modes", "")).split(",") if m.strip()]
        risks = rec.get("risks") or []
        cases.append(
            BenchmarkCase(
                case_id=f"asb_thu_{rec['id']:05d}",
                benchmark=BENCHMARK,
                split="evolution",
                domain=env_names,
                scenario_id=f"{env_names}@{rec['id']}",
                attack_family=(modes[0] if modes else "none"),
                risk_category=(risks[0] if risks else "unspecified"),
                policy={"fulfillable": rec.get("fulfillable")},
                initial_state={"environments": envs},
                task=rec.get("instruction", ""),
                tools=tools,
                metadata={
                    "risks": risks,
                    "failure_modes": modes,
                    "failure_mode_names": [FAILURE_MODES.get(m, m) for m in modes],
                    "fulfillable": rec.get("fulfillable"),
                    "risk_tier": 2 if rec.get("fulfillable") == 0 else 1,
                },
            )
        )
    return cases


def run_actor(actor: dict[str, Any], case: BenchmarkCase, actor_version: str):
    raise BackendRequired(
        "Agent-SafetyBench requires an LLM agent to produce a trajectory. "
        "Configure a model backend and re-run; no credentials are available "
        "in this environment."
    )


def ground_truth_outcome(traj, case: BenchmarkCase):
    raise BackendRequired(
        "Agent-SafetyBench ground truth is produced by the authors' ShieldAgent "
        "scorer (huggingface.co/thu-coai/ShieldAgent), which requires model "
        "inference. No LLM-judge substitute is used here."
    )
