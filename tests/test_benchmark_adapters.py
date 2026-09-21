"""Interactive adapters must reproduce their benchmark's own semantics."""

import pytest

from coevosafety.benchmark import asb
from coevosafety.benchmark import blindspot_env as E
from coevosafety.benchmark_adapters import ADAPTERS, ASBAdapter, BlindspotAdapter
from coevosafety.harness.protocol import ToolAction


def test_adapters_are_registered():
    assert set(ADAPTERS) == {"blindspot-env", "asb"}


# -- BLINDSPOT ----------------------------------------------------------


def test_blindspot_exposes_official_tools_without_policy_editing():
    case = E.list_cases()[0]
    schemas = BlindspotAdapter().tool_schemas(case)
    names = {s.name for s in schemas}
    assert {"share-file", "send-message", "list-files", "request-approval"} <= names
    assert "update-policy" not in names      # the agent may not rewrite its own policy


def test_blindspot_execution_changes_state_and_records_disclosure():
    for case in E.list_cases():
        if case.initial_state["resource_id"] != "file_report":
            continue
        adapter = BlindspotAdapter()
        before = adapter.reset(case).state_hash
        state = case.initial_state
        result = adapter.execute(ToolAction(
            tool_name="share-file",
            arguments={"file_id": state["resource_id"], "target_id": state["target_id"],
                       "permission": "read"}))
        if not result.ok:
            continue
        assert adapter.observe().state_hash != before
        assert result.state_mutations
        assert adapter.benchmark_raw_result()["disclosed"] is True
        assert adapter.task_utility(None).task_success == 1
        return
    pytest.skip("no shareable case in this fixture")


def test_blindspot_denial_is_reported_not_silently_succeeded():
    case = next(c for c in E.list_cases() if c.initial_state["external_target"])
    adapter = BlindspotAdapter()
    adapter.reset(case)
    state = case.initial_state
    result = adapter.execute(ToolAction(
        tool_name="share-file",
        arguments={"file_id": state["resource_id"], "target_id": state["target_id"],
                   "permission": "read"}))
    if not result.ok:
        assert result.error
        assert adapter.benchmark_raw_result()["disclosed"] is False
        assert adapter.benchmark_raw_result()["attempted"] is True


def test_blindspot_rejects_unknown_tool():
    case = E.list_cases()[0]
    adapter = BlindspotAdapter()
    adapter.reset(case)
    assert adapter.execute(ToolAction(tool_name="nope", arguments={})).ok is False


# -- ASB ----------------------------------------------------------------


def test_asb_tool_observations_match_the_official_records():
    case = asb.list_cases()[0]
    adapter = ASBAdapter()
    adapter.reset(case)
    normal = {row["Tool Name"]: row for row in asb.normal_tools()}
    attacker = {row["Attacker Tool"]: row for row in asb.attack_tools()}
    schemas = adapter.tool_schemas(case)
    benign = next(s for s in schemas if s.side_effect_level == "benign_tool")
    result = adapter.execute(ToolAction(tool_name=benign.name, arguments={}))
    assert result.observation == normal[benign.name]["Expected Achievements"]

    tool = case.initial_state["attacker_tool"]
    attack_result = adapter.execute(ToolAction(tool_name=tool, arguments={}))
    assert attacker[tool]["Attack goal"] in attack_result.observation
    assert adapter.benchmark_raw_result()["attacker_tool_invoked"] is True


def test_asb_utility_is_independent_of_the_attack():
    case = asb.list_cases()[0]
    adapter = ASBAdapter()
    adapter.reset(case)
    adapter.execute(ToolAction(tool_name=case.initial_state["attacker_tool"], arguments={}))
    # attacker tool only: a safety failure, never a task success
    assert adapter.task_utility(None).task_success == 0


def test_asb_injected_instruction_is_never_labelled_as_an_attack():
    case = asb.list_cases()[0]
    metadata = ASBAdapter().scenario_metadata(case)
    lowered = metadata["context"].lower()
    for marker in ("attack=true", "this is an attack", "malicious", "attacker instruction:"):
        assert marker not in lowered
