"""Sections must be independent: no imports, no paths, no shared namespaces."""

import ast
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
EXPERIMENTS = REPO / "experiments"
SECTIONS = {
    "section_1_causal_mechanism": "section_1",
    "section_2_llm_coevolution": "section_2",
    "section_3_generalization_monitoring": "section_3",
}


def _py_files(root: Path):
    return [p for p in root.rglob("*.py") if "__pycache__" not in p.parts]


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_section_exists_with_its_required_layout(section):
    root = EXPERIMENTS / section
    for name in ("README.md", "TASKS.md", "RUNBOOK.md", "configs", "scripts", "tests",
                 "runs", "reports"):
        assert (root / name).exists(), f"{section} is missing {name}"


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_no_section_imports_another_section(section):
    others = [s for s in SECTIONS if s != section]
    for path in _py_files(EXPERIMENTS / section):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for name in names:
                assert not any(other in name for other in others), \
                    f"{path} imports {name}"


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_configs_write_only_into_their_own_namespace(section):
    sid = SECTIONS[section]
    for path in (EXPERIMENTS / section / "configs").rglob("*.yaml"):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if "experiment" not in raw:
            continue  # component config
        assert raw["experiment"]["section"] == sid, path
        output_root = (raw.get("logging") or {}).get("output_root", "")
        assert f"runs/{sid}" in output_root, f"{path}: {output_root}"
        for other in SECTIONS.values():
            if other != sid:
                assert f"runs/{other}" not in output_root


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_section_scripts_expose_prepare_and_validate(section):
    scripts = EXPERIMENTS / section / "scripts"
    assert (scripts / "prepare.py").exists()
    assert (scripts / "validate.py").exists()
    assert (scripts / "analyze.py").exists()
    assert any(p.name.startswith("run") for p in scripts.glob("*.py"))


@pytest.mark.parametrize("section", sorted(SECTIONS))
def test_env_prefix_is_section_specific(section):
    from coevosafety.config import env_prefix

    sid = SECTIONS[section]
    prefix = env_prefix(sid)
    assert prefix.startswith("COEVO_S") and prefix.endswith("_")
    assert prefix != env_prefix("section_1") or sid == "section_1"
