"""The frozen result schema, and the rules that make a result a result."""

import json
from pathlib import Path

import pytest

from coevosafety.results import (
    METRIC_COLUMNS, REQUIRED_FILES, RunWriter, build_manifest, validate_manifest,
    validate_run_dir,
)


def _complete_run(root: Path, **overrides):
    writer = RunWriter(root=root, section="section_1", run_id="r1")
    manifest = build_manifest(
        section="section_1", run_id="r1", started_at="t0", ended_at="t1",
        mode="smoke", seed=1, seeds=[1], benchmark="blindspot-corpus",
        benchmark_version="v", split_fingerprint="fp", split_protocol="scenario",
        artifact_hashes={}, **overrides)
    writer.json("manifest.json", manifest)
    writer.text("resolved_config.yaml", "experiment: {}\n")
    writer.json("environment.json", {})
    writer.json("data_fingerprint.json", {})
    writer.jsonl("checkpoints.jsonl", [])
    writer.jsonl("trajectory_records.jsonl", [])
    writer.jsonl("audit_records.jsonl", [])
    writer.csv("metrics_by_checkpoint.csv", [
        {"section": "section_1", "run_id": "r1", "arm": "D_coevolution", "seed": 1,
         "checkpoint_index": 0, "shared_blind_spot_rate": 0.5, "n_unsafe": 4}])
    writer.json("summary_metrics.json", {})
    writer.json("cost_report.json", {})
    writer.json("validation_report.json", {})
    writer.flush_logs()
    return writer


def test_a_complete_run_validates(tmp_path):
    _complete_run(tmp_path / "run")
    report = validate_run_dir(tmp_path / "run")
    assert report["ok"], report["problems"]
    assert report["n_metric_rows"] == 1


def test_every_required_file_is_checked(tmp_path):
    _complete_run(tmp_path / "run")
    (tmp_path / "run" / "cost_report.json").unlink()
    report = validate_run_dir(tmp_path / "run")
    assert not report["ok"]
    assert any("cost_report.json" in p for p in report["problems"])


def test_metric_header_is_frozen(tmp_path):
    writer = _complete_run(tmp_path / "run")
    (tmp_path / "run" / "metrics_by_checkpoint.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    report = validate_run_dir(tmp_path / "run")
    assert any("header" in p for p in report["problems"])
    assert METRIC_COLUMNS[0] == "section"


def test_sbsr_must_be_null_exactly_when_its_denominator_is_zero(tmp_path):
    writer = _complete_run(tmp_path / "run")
    writer.csv("metrics_by_checkpoint.csv", [
        {"section": "s", "run_id": "r1", "arm": "D", "seed": 1, "checkpoint_index": 0,
         "shared_blind_spot_rate": None, "n_unsafe": 3}])
    report = validate_run_dir(tmp_path / "run")
    assert any("SBSR is null while n_unsafe > 0" in p for p in report["problems"])


def test_failed_run_must_carry_a_reason():
    manifest = build_manifest(
        section="section_1", run_id="r", started_at="t", ended_at="t", mode="pilot",
        seed=1, seeds=[1], benchmark="b", benchmark_version="v",
        split_fingerprint="f", split_protocol="scenario", artifact_hashes={},
        status="failed")
    problems = validate_manifest(manifest)
    assert any("failure_reason" in p for p in problems)


def test_a_stub_can_never_be_a_formal_result():
    manifest = build_manifest(
        section="section_2", run_id="r", started_at="t", ended_at="t", mode="smoke",
        seed=1, seeds=[1], benchmark="b", benchmark_version="v",
        split_fingerprint="f", split_protocol="scenario", artifact_hashes={}, stub=True)
    assert manifest["result_class"] == "stub"
    manifest["result_class"] = "formal"
    assert any("stub" in p for p in validate_manifest(manifest))


def test_runs_are_never_overwritten(tmp_path):
    _complete_run(tmp_path / "run")
    with pytest.raises(FileExistsError):
        RunWriter(root=tmp_path / "run", section="section_1", run_id="r1")


def test_required_file_list_is_the_documented_thirteen():
    assert len(REQUIRED_FILES) == 13
