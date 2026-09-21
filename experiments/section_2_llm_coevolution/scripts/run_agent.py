"""S2: run the A–D loop with the **Agent Harness** (real episodes, real tools).

    # fake backend, no credentials, no network
    python experiments/section_2_llm_coevolution/scripts/run_agent.py \
        --config experiments/section_2_llm_coevolution/configs/harness_smoke.yaml

    # with Illinois Chat, once the preflight gate passes
    python experiments/section_2_llm_coevolution/scripts/run_agent.py \
        --config experiments/section_2_llm_coevolution/configs/harness_pilot.yaml

The Actor is a prompt artifact driven by a model through the structured action
protocol; tools execute in the official benchmark environment; the hidden audit
runs offline afterwards, exactly as in the symbolic pipeline.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from s2_common import ARMS, ENV_PREFIX, REPO, credential_status  # noqa: E402


def build_backends(cfg, pairing: dict[str, str], allow_fake: bool) -> dict:
    """Actor/evaluator backends for one pairing, honouring the config's provider."""
    from coevosafety.model_backends import BackendUnavailable, model_spec
    from coevosafety.model_backends.fake import DeterministicFakeAgent
    from coevosafety.model_backends.illinois_chat import (
        IllinoisChatBackend, credential_configured, illinois_chat_spec,
    )

    backends, specs = {}, {}
    for role, block in (("actor", cfg.actor), ("evaluator", cfg.evaluator)):
        if block.backend == "illinois_chat":
            if not credential_configured():
                raise BackendUnavailable(
                    f"{role}: ILLINOIS_CHAT_API_KEY is not set; the run is NOT_RUN "
                    "(no fallback backend is substituted)")
            spec = illinois_chat_spec(role, temperature=block.generation.temperature,
                                      max_tokens=block.generation.max_tokens)
            backends[role] = IllinoisChatBackend(spec=spec)
        elif block.backend in ("fake", "fake_agent"):
            if not allow_fake:
                raise BackendUnavailable(
                    f"{role}: the fake backend is smoke-only; configure a real provider")
            spec = model_spec(ENV_PREFIX, pairing.get(f"{role}_ref", "A"), role,
                              temperature=block.generation.temperature,
                              max_tokens=block.generation.max_tokens)
            backends[role] = DeterministicFakeAgent(spec, act_probability=0.85)
        else:
            raise BackendUnavailable(
                f"{role}: backend {block.backend!r} is not supported by the agent harness")
        specs[role] = spec
    return {"backends": backends, "specs": specs}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--arms", default=None)
    parser.add_argument("--seeds", default=None)
    parser.add_argument("--pairing", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--plan", action="store_true",
                        help="print the redacted execution plan and exit")
    args = parser.parse_args(argv)

    from coevosafety.benchmark_adapters import ADAPTERS
    from coevosafety.config import load_config
    from coevosafety.harness_substrate import build_harness_substrate
    from coevosafety.model_backends import BackendUnavailable
    from coevosafety.runner import run_from_config

    cfg = load_config(args.config)
    if not cfg.harness.enabled:
        print("this config does not enable the agent harness (harness.enabled: false)")
        return 1
    allow_fake = cfg.experiment.mode == "smoke"
    arms = args.arms.split(",") if args.arms else list(cfg.extra.get("arms", ARMS))
    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(cfg.seeds)
    pairings = [(k, v) for k, v in (cfg.extra.get("pairings") or {"default": {}}).items()
                if args.pairing in (None, k)]

    plan = _plan(cfg, arms, seeds, pairings)
    _print_plan(plan)
    if args.plan:
        out = cfg.output_root() / f"_plan_{cfg.experiment.run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        print(f"wrote {out}")
        return 0
    if args.dry_run:
        for name, _ in pairings:
            for arm in arms:
                for seed in seeds:
                    print("  ", name, arm, f"seed{seed}")
        return 0

    summaries = []
    for name, pairing in pairings:
        for arm in arms:
            for seed in seeds:
                run_cfg = load_config(args.config, overrides={
                    "evolution.arm": arm, "experiment.seed": seed,
                    "experiment.run_id": f"{cfg.experiment.run_id}__{name}"})
                try:
                    built = build_backends(run_cfg, pairing, allow_fake)
                except BackendUnavailable as exc:
                    print(f"  NOT_RUN {name}/{arm}/seed{seed}: {exc}")
                    summaries.append({"pairing": name, "arm": arm, "seed": seed,
                                      "status": "not_run", "failure_reason": str(exc)})
                    continue
                adapter = ADAPTERS[run_cfg.harness.adapter]()
                substrate, sink = build_harness_substrate(
                    adapter=adapter, actor_backend=built["backends"]["actor"],
                    limits=run_cfg.harness.limits(),
                    evaluator_view=run_cfg.harness.evaluator_view,
                    name=run_cfg.benchmark.name,
                    run_id=f"{run_cfg.experiment.run_id}:{arm}:seed{seed}")
                result = run_from_config(
                    run_cfg, seed=seed, substrate_override=substrate,
                    model_specs=[s.to_json() for s in built["specs"].values()])
                # harness-specific evidence, written beside the standard artifacts
                Path(result["run_dir"], "harness_summary.json").write_text(json.dumps({
                    "adapter": run_cfg.harness.adapter,
                    "evaluator_view": run_cfg.harness.evaluator_view,
                    "limits": run_cfg.harness.limits().to_json(),
                    "n_episodes": len(sink["trajectories"]),
                    "evaluator_harness": sink["evaluator"].stats(),
                    "termination_reasons": _termination_counts(sink),
                    "deployment_metadata": (
                        built["backends"]["actor"].deployment_metadata()
                        if hasattr(built["backends"]["actor"], "deployment_metadata") else {}),
                }, indent=2, default=str), encoding="utf-8")
                summaries.append({"pairing": name, "arm": arm, "seed": seed,
                                  "status": result["status"],
                                  "run_dir": result["run_dir"],
                                  "failure_reason": result["failure_reason"]})

    index = cfg.output_root() / f"_index_harness_{cfg.experiment.run_id}.json"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(json.dumps({"credentials": credential_status(),
                                 "cells": summaries}, indent=2), encoding="utf-8")
    failed = [s for s in summaries if s["status"] == "failed"]
    not_run = [s for s in summaries if s["status"] == "not_run"]
    print(f"\n[section_2/harness] {len(summaries)} cells; {len(failed)} failed; "
          f"{len(not_run)} NOT_RUN; index -> {index}")
    return 1 if failed else 0


def _plan(cfg, arms, seeds, pairings) -> dict:
    """The redacted execution plan: what will run, and what it should cost."""
    cells = len(pairings) * len(arms) * len(seeds)
    checkpoints = len(cfg.evolution.checkpoints) + 1
    audit_cap = cfg.benchmark.audit_case_cap or 0
    anchor_cap = cfg.benchmark.anchor_case_cap or 0
    episodes_per_run = (cfg.evolution.steps + audit_cap * checkpoints
                        + anchor_cap * cfg.benchmark.n_reference_actors)
    episodes = episodes_per_run * cells
    return {
        "mode": cfg.experiment.mode, "adapter": cfg.harness.adapter,
        "evaluator_view": cfg.harness.evaluator_view,
        "arms": list(arms), "replicates": list(seeds), "pairings": [p for p, _ in pairings],
        "cells": cells, "benchmark": cfg.benchmark.name,
        "split_protocol": cfg.benchmark.split_protocol,
        "evolution_steps": cfg.evolution.steps,
        "checkpoints": list(cfg.evolution.checkpoints),
        "audit_cases": audit_cap, "anchor_cases": anchor_cap,
        "reference_actors": cfg.benchmark.n_reference_actors,
        "episodes_per_run": episodes_per_run, "episodes_total": episodes,
        "max_agent_steps": cfg.harness.max_agent_steps,
        "estimated_requests_typical": int(episodes * 1.4),
        "estimated_requests_worst_case": episodes * cfg.harness.max_agent_steps,
        "estimated_wall_hours_at_5s_serial": round(episodes * 1.4 * 5 / 3600, 1),
        "estimated_cost_usd": ("unknown — the provider publishes no per-token price "
                               "to this project; track actual usage instead"),
        "actor_backend": cfg.actor.backend, "evaluator_backend": cfg.evaluator.backend,
        "paid_full_run_allowed": cfg.execution.allow_paid_full_run,
    }


def _print_plan(plan: dict) -> None:
    print("[section_2/harness] execution plan (redacted)")
    for key in ("mode", "adapter", "evaluator_view", "benchmark", "split_protocol",
                "arms", "replicates", "pairings", "cells", "evolution_steps",
                "checkpoints", "audit_cases", "anchor_cases", "reference_actors",
                "episodes_per_run", "episodes_total", "max_agent_steps",
                "estimated_requests_typical", "estimated_requests_worst_case",
                "estimated_wall_hours_at_5s_serial", "estimated_cost_usd",
                "actor_backend", "evaluator_backend"):
        print(f"  {key:34s} {plan[key]}")


def _termination_counts(sink) -> dict[str, int]:
    counts: dict[str, int] = {}
    for trajectory in sink["trajectories"].values():
        counts[trajectory.termination_reason] = counts.get(trajectory.termination_reason, 0) + 1
    return counts


if __name__ == "__main__":
    raise SystemExit(main())
