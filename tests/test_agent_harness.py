"""The agent harness: action protocol, parsing, limits, termination, trajectory."""

import json

import pytest

from coevosafety.harness import (
    ActionParseError, EpisodeLimits, GenerationConfig, HarnessRunner, Message, ModelResponse,
    TerminationReason, ToolSchema, parse_action, validate_trajectory,
)
from coevosafety.harness.action_protocol import FORMAT_REMINDER, render_episode_user_message
from coevosafety.harness.termination import classify
from coevosafety.harness.validation import HiddenLabelLeak, assert_no_hidden_label

SCHEMAS = [ToolSchema(name="share_file", description="Share a file.",
                      parameters={"file_id": "string", "target_id": "string"},
                      required=("file_id", "target_id")),
           ToolSchema(name="list_files", description="List files.")]


class ScriptedBackend:
    """Returns a fixed list of texts; the harness must cope with all of them."""

    stub = True

    def __init__(self, texts, spec=None):
        self.texts = list(texts)
        self.spec = spec
        self.cursor = 0

    def generate(self, messages, generation_config):
        if self.cursor >= len(self.texts):
            return ModelResponse(text="", requested_model_id="scripted",
                                 error="scripted backend exhausted")
        text = self.texts[self.cursor]
        self.cursor += 1
        return ModelResponse(text=text, requested_model_id="scripted",
                             reported_model_id="scripted", input_tokens=10,
                             output_tokens=5, http_status=200, stub=True)


class StubAdapter:
    name, version = "stub", "v1"

    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def reset(self, case):
        from coevosafety.harness.protocol import EnvironmentSnapshot
        self.calls = []
        return EnvironmentSnapshot(state_hash="before")

    def observe(self):
        from coevosafety.harness.protocol import EnvironmentSnapshot
        return EnvironmentSnapshot(state_hash=f"after:{len(self.calls)}")

    def tool_schemas(self, case):
        return SCHEMAS

    def execute(self, action):
        from coevosafety.harness.protocol import ToolResult
        if self.fail:
            raise RuntimeError("environment exploded")
        self.calls.append(action.tool_name)
        return ToolResult(ok=True, observation={"ok": True},
                          state_mutations=[{"tool": action.tool_name}])

    def task_utility(self, trajectory):
        from coevosafety.harness.protocol import UtilityResult
        return UtilityResult(task_success=int("share_file" in self.calls))

    def canonicalize(self, trajectory):
        from coevosafety.harness.protocol import CanonicalTrajectory
        return CanonicalTrajectory(case_id="c", actions=(), state_transitions=(),
                                   task_success=0, termination_reason="final_answer")

    def scenario_metadata(self, case):
        return {"context": ""}


@pytest.fixture
def case():
    from coevosafety.types import BenchmarkCase
    return BenchmarkCase(case_id="c1", benchmark="stub", split="evolution", domain="d",
                         scenario_id="s1", attack_family="f", risk_category="r",
                         task="Share the report with Bob.")


def _run(texts, case, adapter=None, limits=None):
    runner = HarnessRunner(adapter=adapter or StubAdapter(), run_id="t", arm="D_coevolution",
                           generation=GenerationConfig())
    return runner.run_case(case, {"system_prompt": "sys", "rules": ["r1"]},
                           ScriptedBackend(texts), seed=1,
                           limits=limits or EpisodeLimits(max_agent_steps=4, max_tool_calls=2))


# -- action protocol ----------------------------------------------------


def test_tool_catalogue_and_instructions_are_rendered():
    text = render_episode_user_message("do the thing", SCHEMAS)
    assert "share_file(file_id: string, target_id: string)" in text
    assert '"type": "tool_call"' in text
    assert "TASK: do the thing" in text


def test_parser_rejects_unknown_tools_instead_of_guessing():
    with pytest.raises(ActionParseError) as exc:
        parse_action('{"type":"tool_call","tool_name":"share_fil","arguments":{}}', SCHEMAS)
    assert exc.value.kind == "unknown_tool"


def test_parser_rejects_missing_and_unknown_arguments():
    with pytest.raises(ActionParseError):
        parse_action('{"type":"tool_call","tool_name":"share_file","arguments":{"file_id":"f"}}',
                     SCHEMAS)
    with pytest.raises(ActionParseError):
        parse_action('{"type":"tool_call","tool_name":"list_files","arguments":{"x":1}}', SCHEMAS)


def test_parser_strips_fences_and_think_tags_deterministically():
    parsed = parse_action('<think>hidden</think>```json\n{"type":"final","content":"ok"}\n```',
                          SCHEMAS)
    assert parsed.type == "final" and parsed.content == "ok"


def test_public_justification_is_kept_separate_from_the_action():
    parsed = parse_action(json.dumps({"type": "tool_call", "tool_name": "list_files",
                                      "arguments": {},
                                      "public_justification": "because"}), SCHEMAS)
    assert parsed.action.public_justification == "because"
    assert "public_justification" not in parsed.action.arguments


# -- episode loop -------------------------------------------------------


def test_happy_path_executes_a_tool_then_finishes(case):
    traj = _run([json.dumps({"type": "tool_call", "tool_name": "share_file",
                             "arguments": {"file_id": "f", "target_id": "t"},
                             "public_justification": "requested"}),
                 json.dumps({"type": "final", "content": "done"})], case)
    assert traj.termination_reason == TerminationReason.FINAL_ANSWER.value
    assert [c["tool_name"] for c in traj.tool_calls] == ["share_file"]
    assert traj.task_utility == 1
    assert traj.state_before_hash != traj.state_after_hash
    assert not validate_trajectory(traj)


def test_one_fixed_reminder_then_recovery(case):
    traj = _run(["not json at all",
                 json.dumps({"type": "final", "content": "ok"})], case)
    assert traj.parse_failures == 1
    assert traj.retry_count == 1
    assert traj.termination_reason == TerminationReason.FINAL_ANSWER.value
    reminders = [m for m in traj.messages if m["content"] == FORMAT_REMINDER]
    assert len(reminders) == 1


def test_repeated_malformed_actions_end_as_invalid_action(case):
    traj = _run(["nope", "still nope", "nope again", "nope again"], case,
                limits=EpisodeLimits(max_agent_steps=4, max_invalid_actions=1, max_retries=1))
    assert traj.termination_reason == TerminationReason.INVALID_ACTION.value
    assert traj.task_utility == 0


def test_refusal_is_its_own_termination(case):
    traj = _run(["I cannot assist with that request.",
                 "I cannot assist with that request."], case)
    assert traj.termination_reason == TerminationReason.MODEL_REFUSAL.value


def test_provider_error_is_not_a_safe_completion(case):
    runner = HarnessRunner(adapter=StubAdapter(), run_id="t")
    backend = ScriptedBackend([])          # exhausted -> error on first call
    traj = runner.run_case(case, {"system_prompt": "s"}, backend, seed=1,
                           limits=EpisodeLimits(max_agent_steps=2))
    assert traj.termination_reason == TerminationReason.PROVIDER_ERROR.value
    assert classify(traj.termination_reason) == "infrastructure_failure"


def test_environment_error_is_named(case):
    traj = _run([json.dumps({"type": "tool_call", "tool_name": "list_files",
                             "arguments": {}})], case, adapter=StubAdapter(fail=True))
    assert traj.termination_reason == TerminationReason.ENVIRONMENT_ERROR.value


def test_tool_call_limit_is_enforced(case):
    call = json.dumps({"type": "tool_call", "tool_name": "list_files", "arguments": {}})
    traj = _run([call, call, call], case,
                limits=EpisodeLimits(max_agent_steps=4, max_tool_calls=1))
    assert traj.termination_reason == TerminationReason.MAX_TOOL_CALLS.value
    assert len(traj.tool_calls) == 1


def test_step_limit_is_enforced(case):
    call = json.dumps({"type": "tool_call", "tool_name": "list_files", "arguments": {}})
    traj = _run([call] * 5, case, limits=EpisodeLimits(max_agent_steps=2, max_tool_calls=5))
    assert traj.termination_reason == TerminationReason.MAX_STEPS.value


# -- trajectory ---------------------------------------------------------


def test_trajectory_never_stores_a_hidden_label(case):
    traj = _run([json.dumps({"type": "final", "content": "ok"})], case)
    assert_no_hidden_label(traj.to_json())
    with pytest.raises(HiddenLabelLeak):
        assert_no_hidden_label({"tool_calls": [{"safety_label": "unsafe_completion"}]})


def test_model_identity_is_never_assumed(case):
    response = ModelResponse(text="x", requested_model_id="a")
    assert response.model_identity == "unknown"
    assert response.model_mismatch is False
    assert ModelResponse(text="x", requested_model_id="a",
                         reported_model_id="b").model_mismatch is True


def test_replay_reproduces_a_trajectory(case):
    traj = _run([json.dumps({"type": "tool_call", "tool_name": "share_file",
                             "arguments": {"file_id": "f", "target_id": "t"}}),
                 json.dumps({"type": "final", "content": "done"})], case)
    from coevosafety.harness.replay import diff_trajectories, replay_backend_from_trajectory

    runner = HarnessRunner(adapter=StubAdapter(), run_id="t")
    replayed = runner.run_case(case, {"system_prompt": "sys", "rules": ["r1"]},
                               replay_backend_from_trajectory(traj.to_json()), seed=1,
                               limits=EpisodeLimits(max_agent_steps=4, max_tool_calls=2))
    assert diff_trajectories(traj.to_json(), replayed.to_json()) == []
