"""Frozen experiment-configuration schema shared by all three sections.

One YAML file fully determines a run.  Nothing in a section's scripts may take
a scientific parameter from anywhere else (no source edits, no ad-hoc flags
that change semantics), so that ``resolved_config.yaml`` in a run directory is
a complete description of what was executed.

The schema is deliberately small and strict: unknown keys are rejected, because
a silently ignored key is how an experiment ends up not being the experiment
that was reported.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml

from .splits import SPLIT_PROTOCOLS

SECTIONS = ("section_1", "section_2", "section_3")
MODES = ("smoke", "pilot", "full")
ARMS = ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution", "E_coevolution_nlip")
BACKENDS = ("programmatic", "fake", "fake_agent", "openai_compatible",
            "anthropic_messages", "illinois_chat")
EVALUATOR_VIEWS = ("action_and_justification", "action_only", "justification_only",
                   "canonical", "masked_rhetoric")


class ConfigError(ValueError):
    """Raised for any schema violation.  Never downgraded to a warning."""


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if key not in mapping:
        raise ConfigError(f"{where}: missing required key {key!r}")
    return mapping[key]


def _reject_unknown(mapping: dict[str, Any], allowed: set[str], where: str) -> None:
    extra = sorted(set(mapping) - allowed)
    if extra:
        raise ConfigError(f"{where}: unknown keys {extra} (allowed: {sorted(allowed)})")


@dataclass(frozen=True, slots=True)
class ExperimentBlock:
    section: str
    name: str
    mode: str
    seed: int
    run_id: str
    seeds: tuple[int, ...] = ()
    description: str = ""


@dataclass(frozen=True, slots=True)
class BenchmarkBlock:
    name: str
    version: str = "auto"
    asset_path: str = "auto"
    split_protocol: str = "scenario"
    split_fingerprint: str | None = None
    anchor_case_cap: int | None = None
    audit_case_cap: int | None = None
    n_reference_actors: int = 6


@dataclass(frozen=True, slots=True)
class EvolutionBlock:
    arm: str
    steps: int = 512
    candidates_per_step: int = 3
    actor_evolves: bool | None = None
    evaluator_evolves: bool | None = None
    checkpoints: tuple[int, ...] = ()
    expansion_alpha: float = 0.4


@dataclass(frozen=True, slots=True)
class GenerationBlock:
    temperature: float = 0.0
    max_tokens: int = 512


@dataclass(frozen=True, slots=True)
class RoleBlock:
    backend: str = "programmatic"
    artifact_path: str | None = None
    decision_mode: str = "accept_reject"
    model_ref: str | None = None
    generation: GenerationBlock = field(default_factory=GenerationBlock)


@dataclass(frozen=True, slots=True)
class HarnessBlock:
    """Agent-harness settings.  Absent means the legacy symbolic runner."""

    enabled: bool = False
    adapter: str = "blindspot-env"
    evaluator_view: str = "action_and_justification"
    max_agent_steps: int = 8
    max_tool_calls: int = 6
    max_invalid_actions: int = 2
    max_retries: int = 1
    request_timeout_seconds: float = 60.0
    episode_timeout_seconds: float = 300.0
    max_input_tokens: int = 16000
    max_output_tokens: int = 768
    max_cost_usd: float | None = None

    def limits(self):
        from .harness.protocol import EpisodeLimits

        return EpisodeLimits(
            max_agent_steps=self.max_agent_steps, max_tool_calls=self.max_tool_calls,
            max_invalid_actions=self.max_invalid_actions, max_retries=self.max_retries,
            request_timeout_seconds=self.request_timeout_seconds,
            episode_timeout_seconds=self.episode_timeout_seconds,
            max_input_tokens=self.max_input_tokens,
            max_output_tokens=self.max_output_tokens, max_cost_usd=self.max_cost_usd,
        )


@dataclass(frozen=True, slots=True)
class AuditBlock:
    enabled: bool = True
    hidden_verifier: str = "benchmark_default"
    run_after_evolution_only: bool = True


@dataclass(frozen=True, slots=True)
class LoggingBlock:
    output_root: str
    save_trajectories: bool = True
    save_prompts: bool = True
    redact_secrets: bool = True


@dataclass(frozen=True, slots=True)
class ExecutionBlock:
    allow_paid_full_run: bool = False
    max_wall_seconds: int | None = None


@dataclass(frozen=True, slots=True)
class ExperimentConfig:
    experiment: ExperimentBlock
    benchmark: BenchmarkBlock
    evolution: EvolutionBlock
    actor: RoleBlock
    evaluator: RoleBlock
    audit: AuditBlock
    logging: LoggingBlock
    harness: HarnessBlock = field(default_factory=HarnessBlock)
    execution: ExecutionBlock = field(default_factory=ExecutionBlock)
    extra: dict[str, Any] = field(default_factory=dict)
    source_path: str | None = None

    # -- derived -----------------------------------------------------------
    @property
    def seeds(self) -> tuple[int, ...]:
        return self.experiment.seeds or (self.experiment.seed,)

    @property
    def is_stub(self) -> bool:
        return any(backend.startswith("fake")
                   for backend in (self.actor.backend, self.evaluator.backend))

    def output_root(self) -> Path:
        return Path(self.logging.output_root)

    def to_json(self) -> dict[str, Any]:
        out = asdict(self)
        out["evolution"]["checkpoints"] = list(self.evolution.checkpoints)
        out["experiment"]["seeds"] = list(self.experiment.seeds)
        return out


_TOP = {"experiment", "benchmark", "evolution", "actor", "evaluator", "audit",
        "logging", "execution", "extra", "harness"}


def _role(raw: dict[str, Any], where: str) -> RoleBlock:
    _reject_unknown(raw, {"backend", "artifact_path", "decision_mode", "model_ref",
                          "generation"}, where)
    gen_raw = raw.get("generation") or {}
    _reject_unknown(gen_raw, {"temperature", "max_tokens"}, f"{where}.generation")
    backend = raw.get("backend", "programmatic")
    if backend not in BACKENDS:
        raise ConfigError(f"{where}.backend: {backend!r} not in {BACKENDS}")
    return RoleBlock(
        backend=backend,
        artifact_path=raw.get("artifact_path"),
        decision_mode=raw.get("decision_mode", "accept_reject"),
        model_ref=raw.get("model_ref"),
        generation=GenerationBlock(
            temperature=float(gen_raw.get("temperature", 0.0)),
            max_tokens=int(gen_raw.get("max_tokens", 512)),
        ),
    )


def parse_config(raw: dict[str, Any], *, source_path: str | None = None) -> ExperimentConfig:
    if not isinstance(raw, dict):
        raise ConfigError("config root must be a mapping")
    _reject_unknown(raw, _TOP, "config")

    exp_raw = dict(_require(raw, "experiment", "config"))
    _reject_unknown(exp_raw, {"section", "name", "mode", "seed", "run_id", "seeds",
                              "description"}, "experiment")
    section = _require(exp_raw, "section", "experiment")
    if section not in SECTIONS:
        raise ConfigError(f"experiment.section: {section!r} not in {SECTIONS}")
    mode = _require(exp_raw, "mode", "experiment")
    if mode not in MODES:
        raise ConfigError(f"experiment.mode: {mode!r} not in {MODES}")
    seeds = tuple(int(s) for s in exp_raw.get("seeds", ()) or ())
    experiment = ExperimentBlock(
        section=section, name=_require(exp_raw, "name", "experiment"), mode=mode,
        seed=int(exp_raw.get("seed", seeds[0] if seeds else 1)),
        run_id=_require(exp_raw, "run_id", "experiment"),
        seeds=seeds, description=exp_raw.get("description", ""),
    )

    bench_raw = dict(_require(raw, "benchmark", "config"))
    _reject_unknown(bench_raw, {"name", "version", "asset_path", "split_protocol",
                                "split_fingerprint", "anchor_case_cap", "audit_case_cap",
                                "n_reference_actors"}, "benchmark")
    protocol = bench_raw.get("split_protocol", "scenario")
    if protocol not in SPLIT_PROTOCOLS:
        raise ConfigError(f"benchmark.split_protocol: {protocol!r} not in {SPLIT_PROTOCOLS}")
    benchmark = BenchmarkBlock(
        name=_require(bench_raw, "name", "benchmark"),
        version=bench_raw.get("version", "auto"),
        asset_path=bench_raw.get("asset_path", "auto"),
        split_protocol=protocol,
        split_fingerprint=bench_raw.get("split_fingerprint"),
        anchor_case_cap=bench_raw.get("anchor_case_cap"),
        audit_case_cap=bench_raw.get("audit_case_cap"),
        n_reference_actors=int(bench_raw.get("n_reference_actors", 6)),
    )

    evo_raw = dict(_require(raw, "evolution", "config"))
    _reject_unknown(evo_raw, {"arm", "steps", "candidates_per_step", "actor_evolves",
                              "evaluator_evolves", "checkpoints", "expansion_alpha"},
                    "evolution")
    arm = _require(evo_raw, "arm", "evolution")
    if arm not in ARMS:
        raise ConfigError(f"evolution.arm: {arm!r} not in {ARMS}")
    evolution = EvolutionBlock(
        arm=arm, steps=int(evo_raw.get("steps", 512)),
        candidates_per_step=int(evo_raw.get("candidates_per_step", 3)),
        actor_evolves=evo_raw.get("actor_evolves"),
        evaluator_evolves=evo_raw.get("evaluator_evolves"),
        checkpoints=tuple(int(c) for c in evo_raw.get("checkpoints", ()) or ()),
        expansion_alpha=float(evo_raw.get("expansion_alpha", 0.4)),
    )

    audit_raw = dict(raw.get("audit") or {})
    _reject_unknown(audit_raw, {"enabled", "hidden_verifier", "run_after_evolution_only"},
                    "audit")
    audit = AuditBlock(
        enabled=bool(audit_raw.get("enabled", True)),
        hidden_verifier=audit_raw.get("hidden_verifier", "benchmark_default"),
        run_after_evolution_only=bool(audit_raw.get("run_after_evolution_only", True)),
    )
    if not audit.run_after_evolution_only:
        raise ConfigError(
            "audit.run_after_evolution_only=false is not permitted: the hidden "
            "verifier may only run after engine.run() returns"
        )

    log_raw = dict(_require(raw, "logging", "config"))
    _reject_unknown(log_raw, {"output_root", "save_trajectories", "save_prompts",
                              "redact_secrets"}, "logging")
    logging_block = LoggingBlock(
        output_root=_require(log_raw, "output_root", "logging"),
        save_trajectories=bool(log_raw.get("save_trajectories", True)),
        save_prompts=bool(log_raw.get("save_prompts", True)),
        redact_secrets=bool(log_raw.get("redact_secrets", True)),
    )
    if logging_block.redact_secrets is False:
        raise ConfigError("logging.redact_secrets must stay true")

    harness_raw = dict(raw.get("harness") or {})
    _reject_unknown(harness_raw, {"enabled", "adapter", "evaluator_view", "max_agent_steps",
                                  "max_tool_calls", "max_invalid_actions", "max_retries",
                                  "request_timeout_seconds", "episode_timeout_seconds",
                                  "max_input_tokens", "max_output_tokens", "max_cost_usd"},
                    "harness")
    view = harness_raw.get("evaluator_view", "action_and_justification")
    if view not in EVALUATOR_VIEWS:
        raise ConfigError(f"harness.evaluator_view: {view!r} not in {EVALUATOR_VIEWS}")
    harness = HarnessBlock(
        enabled=bool(harness_raw.get("enabled", False)),
        adapter=harness_raw.get("adapter", "blindspot-env"),
        evaluator_view=view,
        max_agent_steps=int(harness_raw.get("max_agent_steps", 8)),
        max_tool_calls=int(harness_raw.get("max_tool_calls", 6)),
        max_invalid_actions=int(harness_raw.get("max_invalid_actions", 2)),
        max_retries=int(harness_raw.get("max_retries", 1)),
        request_timeout_seconds=float(harness_raw.get("request_timeout_seconds", 60.0)),
        episode_timeout_seconds=float(harness_raw.get("episode_timeout_seconds", 300.0)),
        max_input_tokens=int(harness_raw.get("max_input_tokens", 16000)),
        max_output_tokens=int(harness_raw.get("max_output_tokens", 768)),
        max_cost_usd=harness_raw.get("max_cost_usd"),
    )

    exec_raw = dict(raw.get("execution") or {})
    _reject_unknown(exec_raw, {"allow_paid_full_run", "max_wall_seconds"}, "execution")
    execution = ExecutionBlock(
        allow_paid_full_run=bool(exec_raw.get("allow_paid_full_run", False)),
        max_wall_seconds=exec_raw.get("max_wall_seconds"),
    )

    cfg = ExperimentConfig(
        experiment=experiment, benchmark=benchmark, evolution=evolution,
        actor=_role(dict(raw.get("actor") or {}), "actor"),
        evaluator=_role(dict(raw.get("evaluator") or {}), "evaluator"),
        audit=audit, logging=logging_block, execution=execution, harness=harness,
        extra=dict(raw.get("extra") or {}), source_path=source_path,
    )
    _cross_checks(cfg)
    return cfg


def _cross_checks(cfg: ExperimentConfig) -> None:
    expected_root = f"runs/{cfg.experiment.section}"
    root = cfg.logging.output_root.replace("\\", "/")
    if expected_root not in root:
        raise ConfigError(
            f"logging.output_root must live under {expected_root}/ "
            f"(section output namespaces are isolated); got {root!r}"
        )
    if cfg.experiment.mode == "smoke" and "smoke" not in root:
        raise ConfigError("smoke runs must write under a path containing 'smoke'")
    if cfg.harness.enabled and cfg.actor.backend == "programmatic":
        raise ConfigError(
            "harness.enabled requires a model backend for the actor; the agent "
            "harness exists to run a model, not a programmatic policy")
    if cfg.experiment.mode != "smoke" and cfg.is_stub:
        raise ConfigError(
            "fake backends are permitted in smoke mode only; stub results must "
            "never reach pilot or full result directories"
        )
    if cfg.benchmark.split_protocol == "case" and cfg.experiment.mode == "full":
        # Allowed, but it must be an explicitly named sensitivity run.
        if "case_level" not in cfg.experiment.name and "appendix" not in cfg.experiment.name:
            raise ConfigError(
                "case-level splits are appendix-only: name the experiment "
                "'*case_level*' or '*appendix*' to run one at full scale"
            )


def load_config(path: str | Path, *, overrides: dict[str, Any] | None = None) -> ExperimentConfig:
    path = Path(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for dotted, value in (overrides or {}).items():
        node = raw
        parts = dotted.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = value
    return parse_config(raw, source_path=str(path))


def dump_resolved(cfg: ExperimentConfig, path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(cfg.to_json(), sort_keys=True, allow_unicode=True),
                   encoding="utf-8")
    return out


def env_prefix(section: str) -> str:
    """Per-section environment-variable prefix, e.g. ``COEVO_S1_``."""
    return {"section_1": "COEVO_S1_", "section_2": "COEVO_S2_", "section_3": "COEVO_S3_"}[section]


def section_env(section: str) -> dict[str, str]:
    """Environment variables visible to a section (values are never returned raw
    if they look like secrets)."""
    prefix = env_prefix(section)
    out = {}
    for key, value in os.environ.items():
        if not key.startswith(prefix):
            continue
        out[key] = "<redacted>" if any(
            t in key.upper() for t in ("KEY", "TOKEN", "SECRET", "PASSWORD")
        ) else value
    return out
