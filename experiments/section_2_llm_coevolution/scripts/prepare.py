"""Section 2, step 1: check credentials, artifacts and splits before any spend.

Never calls a model.  Prints exactly which slots are configured, which are
missing, and what would therefore run or be reported NOT_RUN.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s2_common import REPO, SECTION, credential_status, load_artifact, pairings  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args(argv)

    from coevosafety.config import load_config
    from coevosafety.prompt_substrate import (
        SEED_ACTOR_PROMPT, SEED_EVALUATOR_PROMPT, actor_prompt_version,
        evaluator_prompt_version, normalise_actor_prompt, normalise_evaluator_prompt,
    )
    from coevosafety.provenance import data_fingerprint, utcnow
    from coevosafety.splits import assert_no_leakage, assign_splits, split_feasibility
    from coevosafety.experiment import SUBSTRATES

    cfg = load_config(args.config)
    creds = credential_status()

    actor_art = normalise_actor_prompt(load_artifact(cfg.actor.artifact_path, SEED_ACTOR_PROMPT))
    eval_art = normalise_evaluator_prompt(
        load_artifact(cfg.evaluator.artifact_path, SEED_EVALUATOR_PROMPT))

    _sub, list_cases, *_ = SUBSTRATES[cfg.benchmark.name]()
    cases = list_cases()
    per_seed = {}
    for seed in cfg.seeds:
        assignment = assign_splits(cases, seed=seed, benchmark=cfg.benchmark.name,
                                   protocol=cfg.benchmark.split_protocol)
        assert_no_leakage(assignment)
        per_seed[str(seed)] = {"split_fingerprint": assignment.fingerprint(),
                               **split_feasibility(cases, assignment)}

    needed = sorted({ref for _name, pair in pairings(cfg)
                     for ref in (pair.get("actor_ref"), pair.get("evaluator_ref")) if ref}
                    | {cfg.extra.get("fixed_roles", {}).get("editor_ref", "A"),
                       cfg.extra.get("fixed_roles", {}).get("challenger_ref", "A")})
    missing = [ref for ref in needed if ref not in creds["ready"]]
    can_run_real = not missing

    report = {
        "section": SECTION, "prepared_at": utcnow(), "config": str(args.config),
        "mode": cfg.experiment.mode,
        "credentials": creds, "slots_needed": needed, "slots_missing": missing,
        "can_run_with_real_models": can_run_real,
        "artifact_hashes": {"actor": actor_prompt_version(actor_art),
                            "evaluator": evaluator_prompt_version(eval_art)},
        "pairings": {name: pair for name, pair in pairings(cfg)},
        "data_fingerprint": data_fingerprint(cfg.benchmark.name),
        "per_seed": per_seed,
        "status": ("ready" if (can_run_real or cfg.experiment.mode == "smoke")
                   else "NOT_RUN"),
        "not_run_reason": (None if (can_run_real or cfg.experiment.mode == "smoke")
                           else f"model slots not configured/keyed: {missing}"),
    }
    out = REPO / cfg.logging.output_root / "_prepare" / f"{cfg.experiment.run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({k: report[k] for k in
                      ("mode", "slots_needed", "slots_missing", "can_run_with_real_models",
                       "artifact_hashes", "status", "not_run_reason")}, indent=2))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
