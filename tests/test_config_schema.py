"""The config schema is strict on purpose: a silently ignored key is a silent
change to the experiment."""

import pytest
import yaml

from coevosafety.config import ConfigError, load_config, parse_config

BASE = {
    "experiment": {"section": "section_1", "name": "t", "mode": "smoke", "seed": 1,
                   "run_id": "t"},
    "benchmark": {"name": "blindspot-corpus", "split_protocol": "scenario"},
    "evolution": {"arm": "D_coevolution", "steps": 32},
    "actor": {"backend": "programmatic"},
    "evaluator": {"backend": "programmatic"},
    "audit": {"enabled": True, "run_after_evolution_only": True},
    "logging": {"output_root": "runs/section_1/smoke"},
}


def _cfg(**patch):
    raw = {k: dict(v) for k, v in BASE.items()}
    for dotted, value in patch.items():
        block, key = dotted.split(".")
        raw[block][key] = value
    return raw


def test_a_minimal_config_parses():
    cfg = parse_config(_cfg())
    assert cfg.experiment.section == "section_1"
    assert cfg.benchmark.split_protocol == "scenario"
    assert cfg.seeds == (1,)


def test_unknown_keys_are_rejected():
    raw = _cfg()
    raw["evolution"]["mystery_knob"] = 3
    with pytest.raises(ConfigError, match="unknown keys"):
        parse_config(raw)


def test_audit_cannot_be_moved_before_the_search():
    with pytest.raises(ConfigError, match="run_after_evolution_only"):
        parse_config(_cfg(**{"audit.run_after_evolution_only": False}))


def test_output_root_must_stay_in_the_section_namespace():
    with pytest.raises(ConfigError, match="output_root"):
        parse_config(_cfg(**{"logging.output_root": "runs/section_2/smoke"}))


def test_smoke_runs_must_live_under_a_smoke_path():
    with pytest.raises(ConfigError, match="smoke"):
        parse_config(_cfg(**{"logging.output_root": "runs/section_1/full"}))


def test_fake_backends_are_smoke_only():
    raw = _cfg(**{"logging.output_root": "runs/section_1/pilot"})
    raw["experiment"]["mode"] = "pilot"
    raw["actor"]["backend"] = "fake"
    with pytest.raises(ConfigError, match="smoke mode only"):
        parse_config(raw)


def test_case_level_full_runs_must_be_named_as_appendix():
    raw = _cfg(**{"logging.output_root": "runs/section_1/full"})
    raw["experiment"]["mode"] = "full"
    raw["benchmark"]["split_protocol"] = "case"
    with pytest.raises(ConfigError, match="appendix-only"):
        parse_config(raw)
    raw["experiment"]["name"] = "s1_full_case_level_appendix"
    assert parse_config(raw).benchmark.split_protocol == "case"


def test_redaction_cannot_be_disabled():
    with pytest.raises(ConfigError, match="redact_secrets"):
        parse_config(_cfg(**{"logging.redact_secrets": False}))


def test_every_shipped_config_loads(tmp_path):
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "experiments"
    checked = 0
    for path in root.rglob("configs/**/*.yaml"):
        if path.name.endswith(".example.yaml"):
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if "experiment" not in raw:
            continue
        load_config(path)
        checked += 1
    assert checked >= 10
