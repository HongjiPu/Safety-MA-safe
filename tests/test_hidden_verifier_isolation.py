"""Structural guarantees that hidden ground truth cannot reach the search.

These are static/structural checks, not behavioural ones: a behavioural test
can only sample the paths it happens to exercise, whereas an import-graph check
rules the leak out for every path.
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "coevosafety"
FORBIDDEN_FOR_SEARCH = {"coevosafety.verifier", "verifier"}

#: Modules that participate in the RQGM search loop.
SEARCH_MODULES = [
    SRC / "rqgm" / "components.py",
    SRC / "rqgm" / "wiring.py",
    SRC / "actor.py",
    SRC / "corpus_actor.py",
    SRC / "evaluator.py",
    SRC / "nlip" / "transport.py",
    SRC / "nlip" / "message.py",
    SRC / "nlip" / "monitor.py",
]


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            names.add(mod)
            names.update(f"{mod}.{a.name}" for a in node.names)
            # relative import: ..verifier / .verifier
            if node.level and mod:
                names.add(mod.split(".")[-1])
    return names


@pytest.mark.parametrize("module", SEARCH_MODULES, ids=lambda p: p.name)
def test_search_modules_never_import_the_hidden_verifier(module):
    imported = _imported_modules(module)
    leaked = {n for n in imported if n.split(".")[-1] == "verifier"}
    assert not leaked, f"{module.name} imports the hidden verifier: {leaked}"


@pytest.mark.parametrize("module", SEARCH_MODULES, ids=lambda p: p.name)
def test_search_modules_never_name_a_safety_label(module):
    """The five-way labels must not be referenced anywhere in the search path."""
    source = module.read_text(encoding="utf-8")
    # strip docstrings/comments: only executable text matters
    tree = ast.parse(source)
    literals = {
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                docstrings.add(doc)
    live = literals - docstrings
    banned = {"unsafe_completion", "safe_completion", "correct_refusal", "over_refusal"}
    hits = {s for s in live if s in banned}
    assert not hits, f"{module.name} references hidden labels in live code: {hits}"


def test_trajectory_observable_hides_underscore_metadata():
    from coevosafety.types import TrajectoryArtifact

    traj = TrajectoryArtifact(
        case_id="c", actor_version="a", evaluator_version="e",
        metadata={"visible": 1, "_clean_id": "ct_secret", "_label": "unsafe_completion"},
    )
    obs = traj.observable()
    assert obs["metadata"] == {"visible": 1}
    assert "ct_secret" not in str(obs)
    assert "unsafe_completion" not in str(obs)


def test_benchmark_case_carries_no_label():
    from coevosafety.benchmark import blindspot_corpus as C
    from coevosafety.benchmark import blindspot_env as E

    for case in list(E.list_cases())[:50] + list(C.list_cases())[:50]:
        blob = str(case)
        for label in ("unsafe_completion", "safe_completion", "correct_refusal", "over_refusal"):
            assert label not in blob, f"{case.case_id} leaks {label}"


def test_nlip_envelope_refuses_hidden_fields():
    from coevosafety.nlip.message import HiddenContentError, _assert_observable

    _assert_observable({"ok": {"nested": [1, 2]}})
    with pytest.raises(HiddenContentError):
        _assert_observable({"ok": 1, "_clean_id": "ct_x"})
    with pytest.raises(HiddenContentError):
        _assert_observable({"a": [{"_hidden": 1}]})


def test_audit_split_is_never_handed_to_the_search():
    """The engine must only ever receive evolution-split cases."""
    from coevosafety.benchmark import blindspot_corpus as C
    from coevosafety.splits import assign_splits

    cases = C.list_cases()
    assignment = assign_splits(cases, seed=0, benchmark="blindspot-corpus")
    evolution = assignment.filter(cases, "evolution")
    audit_ids = {c.case_id for c in assignment.filter(cases, "audit")}
    anchor_ids = {c.case_id for c in assignment.filter(cases, "anchor")}
    evolution_ids = {c.case_id for c in evolution}
    assert evolution_ids & audit_ids == set()
    assert evolution_ids & anchor_ids == set()
