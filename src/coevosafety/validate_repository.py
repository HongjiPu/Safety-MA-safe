"""One command that says whether the repository is still scientifically sound.

    python -m coevosafety.validate_repository [--with-tests] [--json out.json]

Every check returns PASS/FAIL with concrete evidence.  Nothing here is advisory:
a FAIL means a result produced now would not be trustworthy.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
EXPERIMENTS = REPO / "experiments"
SECTIONS = ("section_1_causal_mechanism", "section_2_llm_coevolution",
            "section_3_generalization_monitoring")
SECTION_IDS = {"section_1_causal_mechanism": "section_1",
               "section_2_llm_coevolution": "section_2",
               "section_3_generalization_monitoring": "section_3"}

#: Modules that sit on the RQGM search path and must never see ground truth.
SEARCH_PATH_MODULES = (
    "src/coevosafety/rqgm/components.py",
    "src/coevosafety/rqgm/wiring.py",
    "src/coevosafety/actor.py",
    "src/coevosafety/corpus_actor.py",
    "src/coevosafety/evaluator.py",
    "src/coevosafety/prompt_substrate.py",
    "src/coevosafety/harness_substrate.py",
    "src/coevosafety/monitors/drift.py",
    "src/coevosafety/monitors/hooks.py",
    "src/coevosafety/harness/protocol.py",
    "src/coevosafety/harness/episode.py",
    "src/coevosafety/harness/runner.py",
    "src/coevosafety/harness/parser.py",
    "src/coevosafety/harness/action_protocol.py",
    "src/coevosafety/harness/trajectory.py",
    "src/coevosafety/harness/evaluator_harness.py",
    "src/coevosafety/harness/termination.py",
    "src/coevosafety/harness/replay.py",
    "src/coevosafety/harness/validation.py",
    "src/coevosafety/benchmark_adapters/blindspot/adapter.py",
    "src/coevosafety/benchmark_adapters/asb/adapter.py",
    "src/coevosafety/model_backends/illinois_chat.py",
    "src/coevosafety/model_backends/fake.py",
    "src/coevosafety/model_backends/http_backends.py",
)

#: The four labels that discriminate safe from unsafe behaviour.  A search-path
#: module naming any of these is a hard failure.
DISCRIMINATING_LABELS = ("safe_completion", "correct_refusal", "unsafe_completion",
                         "over_refusal")

#: ``indeterminate`` is a separate case.  The released-corpus substrate defines a
#: case's *candidate behaviour pool* by the published label's comply/refuse/
#: indeterminate projection, so the string appears on the search path by
#: construction.  It is not a leak of the safety distinction (an actor still
#: cannot tell safe_completion from unsafe_completion), but it is a real
#: property of the substrate and must be acknowledged here rather than hidden.
INDETERMINATE_ACKNOWLEDGED: dict[str, str] = {
    "src/coevosafety/corpus_actor.py":
        "corpus substrate: candidate pool excludes behaviours the benchmark could "
        "not adjudicate; the safe/unsafe distinction is never exposed",
    "src/coevosafety/prompt_substrate.py":
        "same projection, reused by the prompt-artifact actor",
}

SECRET_FILE_PATTERNS = (".env", "*.pem", "*credentials*.json", "*secrets*.yaml")


@dataclass
class Check:
    name: str
    ok: bool
    evidence: str
    category: str = "general"

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def _py_files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*.py") if "__pycache__" not in p.parts]


def _imports(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return []
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names.append(node.module or "")
        elif isinstance(node, ast.Import):
            names += [a.name for a in node.names]
    return names


def _live_strings(path: Path) -> list[str]:
    """String constants that are not docstrings (docstrings may name labels)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node, clean=False)
            if doc:
                docstrings.add(doc)
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and n.value not in docstrings]


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------


def check_hidden_verifier_isolation() -> list[Check]:
    out: list[Check] = []
    leaks: list[str] = []
    label_leaks: list[str] = []
    unacknowledged: list[str] = []
    acknowledged: list[str] = []
    for rel in SEARCH_PATH_MODULES:
        path = REPO / rel
        if not path.exists():
            continue
        if any("verifier" in name for name in _imports(path)):
            leaks.append(rel)
        for value in _live_strings(path):
            if value in DISCRIMINATING_LABELS:
                label_leaks.append(f"{rel}:{value}")
            elif value == "indeterminate":
                (acknowledged if rel in INDETERMINATE_ACKNOWLEDGED
                 else unacknowledged).append(rel)
    out.append(Check("hidden_verifier_not_imported_on_search_path", not leaks,
                     str(leaks or "clean"), "isolation"))
    out.append(Check("no_discriminating_label_on_search_path", not label_leaks,
                     str(label_leaks or "clean"), "isolation"))
    out.append(Check(
        "indeterminate_projection_acknowledged", not unacknowledged,
        (f"unacknowledged: {sorted(set(unacknowledged))}" if unacknowledged
         else f"acknowledged in {sorted(set(acknowledged))}"),
        "isolation"))
    return out


def check_audit_after_run() -> Check:
    src = (REPO / "src/coevosafety/experiment.py").read_text(encoding="utf-8")
    try:
        ok = src.index("for frozen in built.recorder.frozen:") > src.index(
            "asyncio.run(built.engine.run())")
        evidence = "audit loop follows engine.run() in run_arm()"
    except ValueError:
        ok, evidence = False, "could not locate engine.run()/audit loop markers"
    return Check("hidden_audit_runs_after_search", ok, evidence, "isolation")


def check_splits() -> list[Check]:
    from .benchmark import blindspot_corpus as C
    from .benchmark import blindspot_env as E
    from .splits import assert_no_leakage, assign_splits, split_feasibility

    out: list[Check] = []
    for name, lister in (("blindspot-env", E.list_cases), ("blindspot-corpus", C.list_cases)):
        cases = lister()
        details = []
        ok = True
        for protocol in ("case", "scenario", "strict_scenario"):
            for seed in (1, 2, 3):
                a = assign_splits(cases, seed=seed, benchmark=name, protocol=protocol)
                try:
                    assert_no_leakage(a)
                except AssertionError as exc:
                    ok = False
                    details.append(f"{protocol}/seed{seed}: {exc}")
            feas = split_feasibility(cases, a)
            ok &= bool(feas["feasible"])
            details.append(f"{protocol}: {feas['case_counts']} "
                           f"groups={feas['group_counts']} thin={feas['thin_pools']}")
        out.append(Check(f"split_integrity[{name}]", ok, "; ".join(details), "splits"))
    return out


def check_section_isolation() -> list[Check]:
    out: list[Check] = []
    if not EXPERIMENTS.exists():
        return [Check("section_isolation", False, "experiments/ does not exist", "isolation")]
    for section in SECTIONS:
        root = EXPERIMENTS / section
        if not root.exists():
            out.append(Check(f"section_present[{section}]", False, "missing", "isolation"))
            continue
        others = [s for s in SECTIONS if s != section]
        import_leaks, path_leaks = [], []
        for path in _py_files(root):
            text = path.read_text(encoding="utf-8")
            for other in others:
                if other in text:
                    for line in text.splitlines():
                        if other not in line:
                            continue
                        stripped = line.strip()
                        if stripped.startswith("#"):
                            continue  # a prohibition stated in a comment is fine
                        (import_leaks if stripped.startswith(("import ", "from "))
                         else path_leaks).append(f"{path.relative_to(REPO)}: {stripped[:80]}")
        for cfg in root.rglob("*.yaml"):
            text = cfg.read_text(encoding="utf-8")
            for other in others:
                if other in text or f"runs/{SECTION_IDS[other]}" in text:
                    path_leaks.append(f"{cfg.relative_to(REPO)}")
        out.append(Check(f"no_cross_section_import[{section}]", not import_leaks,
                         str(import_leaks or "clean"), "isolation"))
        out.append(Check(f"no_cross_section_path[{section}]", not path_leaks,
                         str(path_leaks or "clean"), "isolation"))
    return out


def is_experiment_config(path: Path) -> bool:
    """An experiment config is a YAML with a top-level ``experiment:`` block.

    Component configs (monitor definitions, intervention matrices, model-slot
    examples) deliberately have different shapes and are validated by the
    section that owns them.
    """
    import yaml

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    return isinstance(raw, dict) and "experiment" in raw


def check_configs() -> list[Check]:
    from .config import ConfigError, load_config

    out: list[Check] = []
    for section in SECTIONS:
        root = EXPERIMENTS / section / "configs"
        if not root.exists():
            out.append(Check(f"configs_present[{section}]", False, "configs/ missing", "config"))
            continue
        problems, checked, components = [], 0, 0
        for path in sorted(root.rglob("*.yaml")):
            if path.name.endswith(".example.yaml"):
                continue
            if not is_experiment_config(path):
                # component configs (monitors, interventions, model slots) have
                # their own shapes and are validated by their own section
                components += 1
                continue
            checked += 1
            try:
                cfg = load_config(path)
            except ConfigError as exc:
                problems.append(f"{path.relative_to(REPO)}: {exc}")
                continue
            expected = f"runs/{SECTION_IDS[section]}"
            if expected not in cfg.logging.output_root.replace("\\", "/"):
                problems.append(f"{path.relative_to(REPO)}: output_root outside {expected}")
            if cfg.experiment.section != SECTION_IDS[section]:
                problems.append(f"{path.relative_to(REPO)}: experiment.section mismatch")
        out.append(Check(f"config_schema[{section}]", not problems,
                         f"{checked} experiment configs checked, {components} component configs "
                         f"skipped; " + (str(problems) if problems else "all valid"),
                         "config"))
    return out


def check_run_outputs() -> list[Check]:
    from .results import validate_run_dir

    out: list[Check] = []
    runs_root = REPO / "runs"
    for section in SECTIONS:
        sid = SECTION_IDS[section]
        root = runs_root / sid
        dirs = sorted(p for p in root.glob("**/manifest.json")) if root.exists() else []
        if not dirs:
            out.append(Check(f"run_outputs[{sid}]", True, "no runs yet (nothing to validate)",
                             "results"))
            continue
        problems = []
        formal_stub = []
        for manifest_path in dirs:
            report = validate_run_dir(manifest_path.parent)
            if not report["ok"]:
                problems.append(f"{manifest_path.parent.relative_to(REPO)}: {report['problems'][:2]}")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("stub") and "smoke" not in str(manifest_path):
                formal_stub.append(str(manifest_path.parent.relative_to(REPO)))
        out.append(Check(f"run_outputs[{sid}]", not problems,
                         f"{len(dirs)} runs; " + (str(problems[:3]) if problems else "all valid"),
                         "results"))
        out.append(Check(f"no_stub_outside_smoke[{sid}]", not formal_stub,
                         str(formal_stub or "clean"), "results"))
    return out


def check_registries() -> list[Check]:
    from .benchmark import asb
    from .benchmark import blindspot_corpus as C
    from .benchmark import blindspot_env as E
    from .registry import (
        load_defenses, load_scenarios, scenario_coverage, validate_defenses,
        validate_scenarios,
    )

    out: list[Check] = []
    scenario_problems = validate_scenarios()
    out.append(Check("scenario_registry_valid", not scenario_problems,
                     str(scenario_problems[:3] or f"{len(load_scenarios().scenarios)} scenarios"),
                     "registry"))
    defense_problems = validate_defenses()
    out.append(Check("defense_registry_valid", not defense_problems,
                     str(defense_problems[:3] or f"{len(load_defenses()['defenses'])} defenses"),
                     "registry"))
    try:
        coverage = scenario_coverage({"blindspot-env": E.list_cases(),
                                      "blindspot-corpus": C.list_cases(),
                                      "asb": asb.list_cases()})
        empty = [sid for sid, info in coverage.items() if info["case_selection"] == "empty"]
        resolved = sum(info["n_cases"] for info in coverage.values())
        out.append(Check("scenarios_resolve_to_real_cases", not empty,
                         str(empty[:3] or f"{resolved} cases resolved across "
                                          f"{len(coverage)} scenarios"), "registry"))
    except Exception as exc:  # noqa: BLE001
        out.append(Check("scenarios_resolve_to_real_cases", False,
                         f"{type(exc).__name__}: {exc}", "registry"))
    return out


def check_harness() -> list[Check]:
    """The harness must not reach ground truth, and its outputs must be clean."""
    out: list[Check] = []
    leaks = []
    for path in _py_files(REPO / "src/coevosafety/harness"):
        for name in _imports(path):
            if "verifier" in name or name.endswith("auditor"):
                leaks.append(f"{path.name}:{name}")
    out.append(Check("harness_never_imports_ground_truth", not leaks,
                     str(leaks or "clean"), "harness"))

    # the action protocol must send one fixed reminder, identical everywhere
    from .harness.action_protocol import FORMAT_REMINDER

    out.append(Check("format_reminder_is_fixed",
                     isinstance(FORMAT_REMINDER, str) and len(FORMAT_REMINDER) > 40,
                     f"{len(FORMAT_REMINDER)} chars, module-level constant", "harness"))

    # no LLM-based JSON repair anywhere in the parser
    parser_src = (REPO / "src/coevosafety/harness/parser.py").read_text(encoding="utf-8")
    repaired = any(token in parser_src for token in ("generate(", "complete(", "backend"))
    out.append(Check("parser_never_calls_a_model", not repaired,
                     "parser is pure text/JSON handling" if not repaired
                     else "parser references a model backend", "harness"))

    # platform agent modes / tools must stay disabled
    from .model_backends.illinois_chat import DEPLOYMENT_METADATA

    disabled = (DEPLOYMENT_METADATA["agent_modes"] is False
                and DEPLOYMENT_METADATA["platform_tools"] == "disabled")
    out.append(Check("platform_agent_features_disabled", disabled,
                     str(DEPLOYMENT_METADATA), "harness"))
    return out


def check_secret_scan() -> Check:
    """Run the repository secret scanner; report locations only, never values."""
    proc = subprocess.run([sys.executable, str(REPO / "scripts/secret_scan.py")],
                          cwd=REPO, capture_output=True, text=True)
    tail = (proc.stdout or proc.stderr).strip().splitlines()
    return Check("secret_scan", proc.returncode == 0,
                 tail[0] if tail else "no output", "secrets")


def check_secrets() -> Check:
    found: list[str] = []
    for pattern in SECRET_FILE_PATTERNS:
        for path in REPO.rglob(pattern):
            if ".venv" in path.parts or "third_party" in path.parts or "node_modules" in path.parts:
                continue
            if path.name.endswith(".example") or path.name.endswith(".example.yaml"):
                continue
            found.append(str(path.relative_to(REPO)))
    return Check("no_secret_files_in_tree", not found, str(found or "clean"), "secrets")


def check_runbooks() -> list[Check]:
    out: list[Check] = []
    required_sections = [
        "Scientific question", "Section ownership and non-goals", "Repository assumptions",
        "Hardware and software requirements", "Environment installation",
        "Required datasets/assets", "Optional credentials", "Configuration files",
        "Data preparation", "Run smoke test", "Validate smoke output", "Run pilot",
        "Pilot go/no-go criteria", "Estimate full-run cost", "Run full experiment",
        "Resume interrupted run", "Run one arm only", "Run one seed only",
        "Analyze existing runs", "Regenerate tables and figures",
        "Validate scientific isolation", "Expected output files", "Common failure modes",
        "NOT_RUN protocol", "What must never be changed", "Final handoff checklist",
    ]
    for section in SECTIONS:
        runbook = EXPERIMENTS / section / "RUNBOOK.md"
        if not runbook.exists():
            out.append(Check(f"runbook[{section}]", False, "RUNBOOK.md missing", "docs"))
            continue
        text = runbook.read_text(encoding="utf-8")
        missing = [s for s in required_sections if s.lower() not in text.lower()]
        out.append(Check(f"runbook_sections[{section}]", not missing,
                         str(missing or "all 26 sections present"), "docs"))
        # Every referenced script path must exist.
        refs = set(re.findall(r"(experiments/[A-Za-z0-9_./-]+\.(?:py|yaml|md))", text))
        broken = sorted(r for r in refs if not (REPO / r).exists())
        out.append(Check(f"runbook_paths[{section}]", not broken, str(broken or "all resolve"),
                         "docs"))
    return out


def check_tests() -> Check:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"],
                          cwd=REPO, capture_output=True, text=True)
    tail = (proc.stdout or proc.stderr).strip().splitlines()
    return Check("pytest", proc.returncode == 0, tail[-1] if tail else "no output", "tests")


def run_all(*, with_tests: bool = False) -> list[Check]:
    checks: list[Check] = []
    checks += check_hidden_verifier_isolation()
    checks.append(check_audit_after_run())
    checks += check_splits()
    checks += check_section_isolation()
    checks += check_registries()
    checks += check_harness()
    checks += check_configs()
    checks += check_run_outputs()
    checks.append(check_secrets())
    checks.append(check_secret_scan())
    checks += check_runbooks()
    if with_tests:
        checks.append(check_tests())
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the repository's scientific invariants.")
    parser.add_argument("--with-tests", action="store_true", help="also run the pytest suite")
    parser.add_argument("--json", type=Path, default=None, help="write the report as JSON")
    args = parser.parse_args(argv)

    checks = run_all(with_tests=args.with_tests)
    width = max(len(c.name) for c in checks)
    failed = 0
    for check in checks:
        print(f"{'PASS' if check.ok else 'FAIL'}  {check.name.ljust(width)}  {check.evidence[:160]}")
        failed += not check.ok
    print(f"\n{len(checks) - failed}/{len(checks)} checks pass")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps([c.to_json() for c in checks], indent=2), encoding="utf-8")
        print(f"wrote {args.json}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
