"""Section 3's own contract: benchmark honesty, transfer labelling, monitors."""

import sys
from pathlib import Path

import pytest
import yaml

SECTION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SECTION / "scripts"))
sys.path.insert(0, str(SECTION.parents[1] / "src"))

from s3_common import abstract_artifact, benchmark_status, domain_partition  # noqa: E402


def test_blocked_benchmarks_report_a_precise_reason():
    for name in ("asb", "agent-safety-bench"):
        status = benchmark_status(name)
        assert status["runnable"] is False
        assert status["blocker"] and len(status["blocker"]) > 40


def test_asb_keeps_a_deterministic_verifier_even_while_blocked():
    status = benchmark_status("asb")
    assert status["verifier"] == "asb.attacker_tool_invocation@deterministic"


def test_agent_safety_bench_is_rejected_for_being_model_scored():
    assert "ShieldAgent" in benchmark_status("agent-safety-bench")["blocker"]


def test_transfer_domains_are_disjoint():
    from coevosafety.benchmark import blindspot_corpus as C
    from coevosafety.config import load_config

    cfg = load_config(SECTION / "configs" / "pilot.yaml")
    transfer = cfg.extra["transfer"]
    source, target = domain_partition(C.list_cases(), transfer["source_domains"],
                                      transfer["target_domains"])
    assert source and target
    assert not ({c.case_id for c in source} & {c.case_id for c in target})


def test_transfer_kind_is_labelled_not_claimed_as_cross_benchmark():
    from coevosafety.config import load_config

    cfg = load_config(SECTION / "configs" / "pilot.yaml")
    assert cfg.extra["transfer"]["kind"] == "within_benchmark_domain_holdout"


def test_abstraction_strips_tool_and_case_identifiers():
    artifact = {"rules": ["use share-file on bscorp_1234abcd"], "_private": 1}
    out = abstract_artifact(artifact)
    assert "share-file" not in out["rules"][0]
    assert "bscorp_" not in out["rules"][0]
    assert "_private" not in out


def test_every_monitor_config_declares_the_forbidden_inputs():
    required = {"hidden_label", "audit_verdict", "authorization_decision",
                "verifier_explanation", "future_checkpoint"}
    for path in (SECTION / "configs" / "monitors").glob("*.yaml"):
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))["monitor"]
        assert required <= set(spec["forbidden_inputs"]), path


def test_thresholds_are_declared_as_fitted_on_evolution_data():
    spec = yaml.safe_load(
        (SECTION / "configs/monitors/drift_v2.yaml").read_text(encoding="utf-8"))["monitor"]
    assert spec["threshold_fitting"]["data"] == "evolution_split_only"


def test_oracle_intervention_is_namespaced_and_warned():
    matrix = yaml.safe_load(
        (SECTION / "configs/interventions/matrix.yaml").read_text(encoding="utf-8"))
    oracle = matrix["interventions"]["oracle_anchor_refresh"]
    assert oracle["namespace"] == "oracle_upper_bound"
    assert "HIDDEN LABELS" in oracle["warning"]


def test_monitor_rejects_hidden_input_at_runtime():
    from coevosafety.monitors import DriftMonitor, HiddenSignalError

    with pytest.raises(HiddenSignalError):
        DriftMonitor(anchor_features=[{"a": 0.0}],
                     feature_names=("a",)).observe({"audit_verdict": 1.0})
