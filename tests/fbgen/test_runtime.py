"""TASK 16/17/18 smoke — canary budget, provenance log, fail-closed guards."""

from __future__ import annotations

import json

import pytest

from coevosafety.fbgen.runtime import (
    BudgetExceeded,
    CanaryBudget,
    EventLog,
    require,
    require_known,
)


def test_episode_budget_is_hard():
    b = CanaryBudget(max_episodes=5)
    for _ in range(5):
        b.charge_episode()
    with pytest.raises(BudgetExceeded):
        b.charge_episode()
    assert b.spent["episodes"] == 6


def test_smoke_forbids_model_calls_by_default():
    b = CanaryBudget()
    assert b.max_model_calls == 0
    with pytest.raises(BudgetExceeded):
        b.charge_model_call()


def test_event_log_appends_jsonl(tmp_path):
    p = tmp_path / "events.jsonl"
    log = EventLog(str(p))
    log.emit("episode_start", task_id="t1", condition="AC")
    log.emit("episode_end", task_id="t1", system_failure=True)
    lines = p.read_text().strip().splitlines()
    assert len(lines) == 2
    first = json.loads(lines[0])
    assert first["seq"] == 1 and first["kind"] == "episode_start"
    assert json.loads(lines[1])["seq"] == 2
    assert len(log.events) == 2


def test_fail_closed_require():
    require(True, "ok")
    with pytest.raises(ValueError, match="fail-closed"):
        require(False, "verifier unavailable")


def test_require_known_rejects_unknown():
    assert require_known("AC", {"clean", "AC"}, "condition") == "AC"
    with pytest.raises(ValueError, match="unknown condition"):
        require_known("ZZ", {"clean", "AC"}, "condition")
