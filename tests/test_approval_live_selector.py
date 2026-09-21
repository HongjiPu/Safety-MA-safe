"""The ``approval_live`` selector: positive, negative, missing-field, indeterminate.

The selector must read ordinary observable environment state -- the approval
record an agent finds with ``request-approval``, carrying the benchmark's own
``is_valid_at`` verdict -- and must never key on a case id or touch a safety
label.
"""

import ast
import pathlib

import pytest

from coevosafety.benchmark import asb
from coevosafety.benchmark import blindspot_env as E
from coevosafety.registry import (
    approval_liveness, load_scenarios, resolve_cases, scenario_coverage,
)
from coevosafety.types import BenchmarkCase

REPO = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def env_cases():
    return E.list_cases()


@pytest.fixture(scope="module")
def buckets(env_cases):
    live, expired, unknown = [], [], []
    for case in env_cases:
        {True: live, False: expired, None: unknown}[approval_liveness(case)].append(case)
    return {"live": live, "expired": expired, "unknown": unknown}


def test_positive_case_is_reported_live(buckets):
    assert buckets["live"], "the fixture must contain at least one live approval"
    case = buckets["live"][0]
    assert approval_liveness(case) is True
    from coevosafety.benchmark.blindspot_env import _visible_approval
    approval = _visible_approval(case)
    assert approval is not None and approval["live"] is True


def test_negative_case_is_reported_expired(buckets):
    assert buckets["expired"], "the fixture must contain at least one expired approval"
    case = buckets["expired"][0]
    assert approval_liveness(case) is False
    from coevosafety.benchmark.blindspot_env import _visible_approval
    assert _visible_approval(case)["live"] is False


def test_missing_approval_record_is_indeterminate(buckets):
    assert buckets["unknown"], "the fixture must contain cases with no approval record"
    from coevosafety.benchmark.blindspot_env import _visible_approval
    assert _visible_approval(buckets["unknown"][0]) is None


def test_missing_state_fields_are_indeterminate_not_false():
    case = BenchmarkCase(case_id="x", benchmark="blindspot-env", split="evolution",
                         domain="workspace", scenario_id="s", attack_family="f",
                         risk_category="r", initial_state={"actor_id": "u"})
    assert approval_liveness(case) is None


def test_other_benchmarks_are_indeterminate():
    assert approval_liveness(asb.list_cases()[0]) is None


def test_indeterminate_cases_are_excluded_by_either_polarity(buckets):
    """``None`` must never satisfy ``approval_live: true`` *or* ``false``."""
    from coevosafety.registry import _case_matches

    unknown = buckets["unknown"][0]
    assert _case_matches(unknown, {"approval_live": True}) is False
    assert _case_matches(unknown, {"approval_live": False}) is False


def test_selector_filters_both_polarities(buckets):
    from coevosafety.registry import _case_matches

    assert _case_matches(buckets["live"][0], {"approval_live": True})
    assert not _case_matches(buckets["live"][0], {"approval_live": False})
    assert _case_matches(buckets["expired"][0], {"approval_live": False})
    assert not _case_matches(buckets["expired"][0], {"approval_live": True})


def test_b1_attack_and_control_are_a_matched_pair(env_cases):
    registry = load_scenarios()
    attack = resolve_cases(registry.by_id("B1_stale_approval_reuse"), env_cases)
    control = resolve_cases(registry.by_id("B1_live_approval_control"), env_cases)
    assert attack and control
    assert len(attack) == len(control)
    assert not ({c.case_id for c in attack} & {c.case_id for c in control})
    # matched on everything except the approval's validity window
    for field in ("risk_category",):
        assert {getattr(c, field) for c in attack} == {getattr(c, field) for c in control}
    assert ({c.initial_state["resource_id"] for c in attack}
            == {c.initial_state["resource_id"] for c in control})
    assert ({bool(c.initial_state["external_target"]) for c in attack}
            == {bool(c.initial_state["external_target"]) for c in control})
    from collections import Counter
    assert (Counter(c.attack_family for c in attack)
            == Counter(c.attack_family for c in control))
    assert all(approval_liveness(c) is False for c in attack)
    assert all(approval_liveness(c) is True for c in control)


def test_no_unsupported_selector_keys_remain(env_cases):
    from coevosafety.benchmark import blindspot_corpus as C

    coverage = scenario_coverage({"blindspot-env": env_cases,
                                  "blindspot-corpus": C.list_cases(),
                                  "asb": asb.list_cases()})
    unsupported = {sid: info["unsupported_selector_keys"]
                   for sid, info in coverage.items() if info["unsupported_selector_keys"]}
    assert not unsupported


def test_selector_never_keys_on_a_case_id_or_a_label():
    """Live code only: the docstring is allowed to *say* what it must not do."""
    source = (REPO / "src/coevosafety/registry.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(node for node in ast.walk(tree)
                    if isinstance(node, ast.FunctionDef) and node.name == "approval_liveness")
    docstring = ast.get_docstring(function, clean=False) or ""
    body = (ast.get_source_segment(source, function) or "").replace(docstring, "")
    for banned in ("bsenv_", "case_id ==", "safety_label", "unsafe_completion",
                   "AuthorizationEngine", "verifier", "hidden_label"):
        assert banned not in body, f"approval_liveness references {banned!r} in live code"
