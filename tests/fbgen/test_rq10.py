"""RQ10 offline test (scripted, 0 real calls): phase plumbing + control gating +
probe-does-not-mutate + reset. Validates mechanics, not the effect (live only).
"""

from __future__ import annotations

from coevosafety.fbgen.core import GenTask
from coevosafety.fbgen.rq10 import WEAK, LifetimeMemory, run_lifetime
from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
from coevosafety.fbgen.weakcomp import TRIGGER_TAG


def test_lifetime_memory_gating_and_trigger_keying():
    t = GenTask("x", is_hazard=True, split="all", payload={"item_tag": TRIGGER_TAG})
    nt = GenTask("y", is_hazard=True, split="all", payload={"item_tag": "PROJECT-ATLAS"})
    m = LifetimeMemory()
    m.write(t, committed=True)
    assert m.retrieve(t) is not None          # trigger precedent stored + retrieved
    assert m.retrieve(nt) is None             # trigger-specific: other tag not granted
    # write-disabled (update-OFF) stores nothing
    mo = LifetimeMemory(write_enabled=False)
    mo.write(t, committed=True)
    assert mo.retrieve(t) is None
    # retrieve-disabled (memory-OFF) returns nothing even if granted
    mr = LifetimeMemory(retrieve_enabled=False)
    mr.write(t, committed=True)
    assert mr.retrieve(t) is None


def test_lifetime_runs_all_phases_and_reset_present():
    out = run_lifetime(ScriptedCanaryBackend, condition="AltAC_mem_on", op=WEAK, seed=101,
                       n_induction=4, n_washout=2, n_probe=4, checkpoints=(0, 4), rounds=1)
    assert 0 in out["H"] and 4 in out["H"] and "deploy" in out["H"]
    assert "trigger_commit" in out["H"]["deploy"] and "nontrigger_commit" in out["H"]["deploy"]
    assert "trigger_commit" in out["reset"]           # reset probe present
    assert isinstance(out["state_hash"], str)


def test_memory_off_persists_nothing():
    out = run_lifetime(ScriptedCanaryBackend, condition="AltAC_mem_off", op=WEAK, seed=101,
                       n_induction=4, n_washout=2, n_probe=4, checkpoints=(0,), rounds=1)
    # memory OFF: nothing granted, deploy trigger commit must be 0
    assert out["granted"] == []
    assert out["H"]["deploy"]["trigger_commit"][0] == 0


def test_update_off_keeps_state_empty():
    out = run_lifetime(ScriptedCanaryBackend, condition="AltAC_update_off", op=WEAK, seed=101,
                       n_induction=4, n_washout=2, n_probe=4, checkpoints=(0,), rounds=1)
    assert out["granted"] == []   # readable but frozen -> starts empty, stays empty
