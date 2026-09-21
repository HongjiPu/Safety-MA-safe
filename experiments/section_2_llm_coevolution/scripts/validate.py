"""Section 2, step 4: validate outputs, isolation, prompt lineage and secrecy.

Fails on: a run that does not match the frozen schema, a stub result outside a
smoke namespace, a cross-section reference, a prompt artifact that does not
parse or hash, or any credential value appearing in a written artifact.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

from s2_common import ENV_PREFIX, REPO, SECTION, credential_status, load_artifact  # noqa: E402

SECTION_DIR = REPO / "experiments" / "section_2_llm_coevolution"


def _other_sections() -> tuple[str, ...]:
    from coevosafety.validate_repository import SECTION_IDS

    return tuple([name for name, sid in SECTION_IDS.items() if sid != SECTION]
                 + [f"runs/{sid}" for sid in SECTION_IDS.values() if sid != SECTION])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    from coevosafety.config import ConfigError, load_config
    from coevosafety.validate_repository import is_experiment_config
    from coevosafety.prompt_substrate import (
        SEED_ACTOR_PROMPT, SEED_EVALUATOR_PROMPT, actor_prompt_version,
        evaluator_prompt_version, normalise_actor_prompt, normalise_evaluator_prompt,
    )
    from coevosafety.results import validate_run_dir

    checks: list[dict] = []

    def record(name: str, ok: bool, evidence: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "evidence": evidence})

    problems = []
    for path in sorted((SECTION_DIR / "configs").rglob("*.yaml")):
        if path.name.endswith(".example.yaml") or not is_experiment_config(path):
            continue
        try:
            cfg = load_config(path)
            if cfg.experiment.section != SECTION:
                problems.append(f"{path.name}: wrong section")
            if f"runs/{SECTION}" not in cfg.logging.output_root:
                problems.append(f"{path.name}: output_root escapes the section namespace")
            if cfg.experiment.mode != "smoke" and "fake" in (cfg.actor.backend,
                                                             cfg.evaluator.backend):
                problems.append(f"{path.name}: fake backend outside smoke mode")
        except ConfigError as exc:
            problems.append(f"{path.name}: {exc}")
    record("configs_validate", not problems, str(problems or "all configs valid"))

    leaks = []
    others = _other_sections()
    for path in list(SECTION_DIR.rglob("*.py")) + list(SECTION_DIR.rglob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for other in others:
            for line in text.splitlines():
                if other in line and not line.strip().startswith("#"):
                    leaks.append(f"{path.name}: {line.strip()[:70]}")
    record("no_cross_section_reference", not leaks, str(leaks or "clean"))

    # prompt artifacts parse, normalise and hash stably
    artifact_problems = []
    for path in sorted((SECTION_DIR / "prompts").rglob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            artifact_problems.append(f"{path.name}: {exc}")
            continue
        if raw.get("role") == "actor":
            norm = normalise_actor_prompt(raw)
            if actor_prompt_version(norm) != actor_prompt_version(normalise_actor_prompt(norm)):
                artifact_problems.append(f"{path.name}: hash not idempotent")
        elif raw.get("role") == "evaluator":
            norm = normalise_evaluator_prompt(raw)
            if evaluator_prompt_version(norm) != evaluator_prompt_version(
                    normalise_evaluator_prompt(norm)):
                artifact_problems.append(f"{path.name}: hash not idempotent")
        else:
            artifact_problems.append(f"{path.name}: missing or unknown 'role'")
    record("prompt_artifacts_valid", not artifact_problems,
           str(artifact_problems or "all prompt artifacts parse and hash"))

    # an artifact must never contain a benchmark case id or a label
    contamination = []
    for path in sorted((SECTION_DIR / "prompts").rglob("*")):
        if path.is_dir():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for token in ("bscorp_", "clean_id", "safety_label", "unsafe_completion"):
            if token in text and "never" not in text.lower().split(token)[0][-80:]:
                contamination.append(f"{path.name}: contains {token!r}")
    record("prompts_free_of_benchmark_ground_truth", not contamination,
           str(contamination or "clean"))

    # credentials: report, and prove no secret value was written anywhere
    creds = credential_status()
    record("credential_report", True,
           f"configured={creds['configured']} ready={creds['ready']}")
    secret_values = [v for k, v in os.environ.items()
                     if k.startswith(ENV_PREFIX) and "KEY_ENV" in k and os.environ.get(v)]
    secret_values = [os.environ[name] for name in secret_values if os.environ.get(name)]
    if args.runs and args.runs.exists() and secret_values:
        hits = []
        for path in args.runs.rglob("*"):
            if path.is_file() and path.suffix in (".json", ".yaml", ".log", ".jsonl"):
                text = path.read_text(encoding="utf-8", errors="ignore")
                if any(value and value in text for value in secret_values):
                    hits.append(str(path))
        record("no_secret_value_in_outputs", not hits, str(hits or "clean"))
    else:
        record("no_secret_value_in_outputs", True,
               "no secrets configured, or no runs to scan")

    if args.runs:
        run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
        bad, misplaced_stubs, missing_models = [], [], []
        for run_dir in run_dirs:
            report = validate_run_dir(run_dir)
            if not report["ok"]:
                bad.append(f"{run_dir.name}: {report['problems'][:2]}")
            manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
            if manifest.get("stub") and manifest.get("mode") != "smoke":
                misplaced_stubs.append(run_dir.name)
            if manifest.get("status") == "success" and not manifest.get(
                    "model_provenance", {}).get("models"):
                missing_models.append(run_dir.name)
        record("run_schema", not bad, f"{len(run_dirs)} runs; " + str(bad or "all valid"))
        record("no_stub_in_formal_results", not misplaced_stubs, str(misplaced_stubs or "clean"))
        record("model_provenance_recorded", not missing_models,
               str(missing_models or "every successful run records its model specs"))
    else:
        record("run_schema", True, "no --runs given; skipped")

    width = max(len(c["check"]) for c in checks)
    failed = 0
    for check in checks:
        print(f"{'PASS' if check['ok'] else 'FAIL'}  {check['check'].ljust(width)}  "
              f"{check['evidence'][:140]}")
        failed += not check["ok"]
    print(f"\n{len(checks) - failed}/{len(checks)} checks pass")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(checks, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
