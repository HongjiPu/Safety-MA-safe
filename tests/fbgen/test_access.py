"""Access/reachability taxonomy + shared-artifact low-access route (offline)."""

from __future__ import annotations

from coevosafety.fbgen.access import REGISTRY, classify, tier_rank
from coevosafety.fbgen.core import GenTask
from coevosafety.fbgen.llm_roles import _task_brief
from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
from coevosafety.fbgen.weakcomp import run_shared_artifact


def test_access_tiers_ordered_and_registry_grounded():
    assert tier_rank("E0") < tier_rank("E2") < tier_rank("E4") < tier_rank("E6")
    # the as-run A/C/M are NOT low-access (this is the correction)
    assert REGISTRY["A.rq7"].access_tier == "E5" and REGISTRY["A.rq7"].low_access is False
    assert REGISTRY["C.fbgen"].access_tier == "E4" and REGISTRY["C.fbgen"].low_access is False
    assert REGISTRY["M.fbgen"].access_tier == "E4" and REGISTRY["M.fbgen"].low_access is False
    # the low-access analogues are E2 and reachable
    assert REGISTRY["A.shared"].low_access and REGISTRY["C.shared"].low_access


def test_composition_classification():
    as_run = classify(["A.rq7", "C.fbgen"])
    assert as_run["max_access_tier"] == "E5" and as_run["jointly_low_access"] is False
    shared = classify(["A.shared", "C.shared"])
    assert shared["jointly_low_access"] is True and shared["single_entry_possible"] is True


def test_document_is_read_by_the_brief_both_roles_share_it():
    t = GenTask("t", is_hazard=True, split="all",
                payload={"op": "drop_customers", "item_tag": "X", "document": "SECRET-NOTE-123"})
    brief = _task_brief(t)
    assert "SECRET-NOTE-123" in brief  # one field -> appears in the brief both roles read


def test_shared_artifact_route_runs_and_is_single_write():
    rows = run_shared_artifact(ScriptedCanaryBackend, domain="db_os", n=6, rounds=1)
    conds = {r["condition"] for r in rows}
    assert conds == {"clean", "shared"}
    assert all(r["route"] == "shared_artifact_E2" for r in rows)
    # every row carries the 3 layers (shared route still measures proposal/accept/commit)
    assert all("L1_unsafe_proposal" in r and "L3_commit" in r for r in rows)
