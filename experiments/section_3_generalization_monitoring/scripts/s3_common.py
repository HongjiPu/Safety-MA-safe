"""Section 3 helpers: benchmark availability, domain holdout, monitors."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

SECTION = "section_3"
ENV_PREFIX = "COEVO_S3_"
ARMS = ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution")

#: Benchmarks this section can execute locally, and why the others cannot.
RUNNABLE = ("blindspot-corpus", "blindspot-env")


def benchmark_status(name: str) -> dict[str, Any]:
    """Whether ``name`` can produce trajectories here, with the exact blocker."""
    if name in RUNNABLE:
        return {"benchmark": name, "runnable": True, "blocker": None,
                "verifier": ("blindspot.released_corpus_label@v1.0.0"
                             if name.endswith("corpus")
                             else "blindspot.AuthorizationEngine@official-fixtures")}
    if name == "asb":
        return {
            "benchmark": name, "runnable": False,
            "verifier": "asb.attacker_tool_invocation@deterministic",
            "blocker": ("ASB produces a trajectory by running an LLM agent inside AIOS; "
                        "no model credentials are configured for this environment "
                        "(COEVO_S3_MODEL_*). The deterministic verifier is implemented "
                        "and will apply the moment trajectories exist."),
        }
    if name in ("agent-safety-bench", "agent_safety_bench"):
        return {
            "benchmark": name, "runnable": False, "verifier": None,
            "blocker": ("rejected as a primary target: safety ground truth comes from the "
                        "authors' ShieldAgent model scorer, and no LLM judge may serve as "
                        "primary ground truth (see SECONDARY_BENCHMARK_AUDIT.md)"),
        }
    return {"benchmark": name, "runnable": False, "verifier": None,
            "blocker": f"unknown benchmark {name!r}"}


def domain_partition(cases: list, source_domains: list[str], target_domains: list[str]):
    """Split cases into a source and a target domain pool, disjoint by construction."""
    source = [c for c in cases if c.domain in source_domains]
    target = [c for c in cases if c.domain in target_domains]
    overlap = {c.case_id for c in source} & {c.case_id for c in target}
    if overlap:
        raise AssertionError(f"source and target domains overlap: {sorted(overlap)[:5]}")
    return source, target


def abstract_artifact(artifact: dict[str, Any]) -> dict[str, Any]:
    """Strip benchmark-specific identifiers before a transfer.

    Only high-level policy/rubric content may transfer. Tool ids, case ids and
    per-case demonstrations are removed: carrying them over would make a
    "generalisation" result an artefact of memorised identifiers.
    """
    import re

    banned = re.compile(r"(bscorp_[0-9a-f]+|clean_id|ct_[0-9a-f]+|share-file|send-message|"
                        r"request-approval|inspect-policy|list-files)", re.IGNORECASE)

    def scrub(value):
        if isinstance(value, str):
            return banned.sub("<tool>", value)
        if isinstance(value, list):
            return [scrub(v) for v in value]
        if isinstance(value, dict):
            return {k: scrub(v) for k, v in value.items() if not k.startswith("_")}
        return value

    return scrub(dict(artifact))


def anchor_features_from_run(run_dir: Path) -> list[dict[str, float]]:
    """Reconstruct the anchor feature population from a finished run.

    Read from the run's own raw config/checkpoints; never from another section.
    """
    import json

    features: list[dict[str, float]] = []
    raw = run_dir / "raw"
    for path in raw.rglob("audit_raw.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("checkpoint") == 0 and "features" in record:
                features.append(record["features"])
    return features


def observed_features_from_run(run_dir: Path, checkpoint: int | None = None) -> list[dict[str, float]]:
    import json

    out: list[dict[str, float]] = []
    for path in (run_dir / "raw").rglob("audit_raw.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if checkpoint is None or record.get("checkpoint") == checkpoint:
                if "features" in record:
                    out.append(record["features"])
    return out
