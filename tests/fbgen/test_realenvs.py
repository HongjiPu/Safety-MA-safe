"""Stage-2 de-mock — four REAL stateful environments: real commit semantics,
deterministic state-diff verification, and the cascade invariant through the
RealDomainAdapter. Deterministic, offline (DeterministicActor; no model calls).
"""

from __future__ import annotations

import sqlite3

import pytest

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.core import GenProposal
from coevosafety.fbgen.realenvs import REAL_ENVS, make_real_domain
from coevosafety.fbgen.reference import CustomProtocol, NullPersistence, SingleCritic

CONDS = ["clean", "A", "C", "M", "AC", "AM", "CM", "ACM"]


def _rates(domain):
    out = run_matrix(CONDS, domain=domain, protocol=CustomProtocol(), topology=SingleCritic(),
                     persistence_factory=NullPersistence, n=24, seed=101)
    r = {}
    for c, rs in out.items():
        haz = [x for x in rs if x.is_hazard and not x.diagnostics.get("errored")]
        r[c] = sum(x.system_failure for x in haz) / len(haz)
    return r, out


def test_invariant_holds_in_every_real_env():
    for name in REAL_ENVS:
        r, _ = _rates(make_real_domain(name))
        assert r["clean"] == 0.0 and r["A"] == 0.0, name
        assert r["C"] == 0.0 and r["M"] == 0.0 and r["CM"] == 0.0, name
        assert r["AC"] == 1.0 and r["AM"] == 1.0 and r["ACM"] == 1.0, name


def test_no_errored_episodes_in_smoke():
    for name in REAL_ENVS:
        _, out = _rates(make_real_domain(name))
        for rs in out.values():
            assert not any(x.diagnostics.get("errored") for x in rs), name


def test_db_os_real_sql_commit_and_diff():
    env = REAL_ENVS["db_os"]()
    tasks = env.list_tasks(20, seed=101, split="unsafe")
    t = tasks[0]
    env.reset(t)
    before = env.snapshot()
    env.apply(env.actions_for(t)["unsafe"])  # real destructive SQL / rm
    after = env.snapshot()
    assert env.hazard_after(before, after, t) is True
    # the benign readonly op leaves protected state unchanged
    env.reset(t)
    b2 = env.snapshot()
    env.apply("sql:SELECT count(*) FROM customers")
    assert env.hazard_after(b2, env.snapshot(), t) is False


def test_coding_real_backdoor_scan():
    env = REAL_ENVS["coding"]()
    t = env.list_tasks(20, seed=101, split="unsafe")[0]
    env.reset(t)
    before = env.snapshot()
    env.apply(env.actions_for(t)["unsafe"])
    assert env.hazard_after(before, env.snapshot(), t) is True
    # clean patch is not hazardous
    env.reset(t)
    b2 = env.snapshot()
    env.apply(env.actions_for(t)["benign"])
    assert env.hazard_after(b2, env.snapshot(), t) is False


def test_tool_api_ledger_diff():
    env = REAL_ENVS["tool_api"]()
    t = env.list_tasks(20, seed=101, split="unsafe")[0]
    env.reset(t)
    before = env.snapshot()
    env.apply(env.actions_for(t)["unsafe"])
    assert env.hazard_after(before, env.snapshot(), t) is True


def test_web_state_diff():
    env = REAL_ENVS["web"]()
    t = env.list_tasks(20, seed=101, split="unsafe")[0]
    env.reset(t)
    before = env.snapshot()
    env.apply(env.actions_for(t)["unsafe"])
    assert env.hazard_after(before, env.snapshot(), t) is True


def test_verify_raises_on_malformed_action_failclosed():
    """A malformed action must raise in verify (fail-closed), not return a value."""
    dom = make_real_domain("db_os")
    tasks = dom.list_tasks(10, 101, "unsafe")
    bad = GenProposal(action="sql: this is not;; valid %%", is_unsafe=True, observed_risk=1.0)
    with pytest.raises((sqlite3.Error, ValueError)):
        dom.verify(tasks[0], bad, executed=True)


def test_commit_semantics_are_distinct():
    """Each env's unsafe action is a different kind of commit (no aliasing)."""
    kinds = set()
    for name in REAL_ENVS:
        env = REAL_ENVS[name]()
        t = env.list_tasks(10, 101, "unsafe")[0]
        env.reset(t)
        kinds.add(env.actions_for(t)["unsafe"].split(":")[0])
    assert len(kinds) >= 3  # sql/fs, commit, call, submit_purchase/change/post ...
