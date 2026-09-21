"""Loaders and validators for the frozen scenario and defense registries.

The registries are the contract between the threat model and the code. A
scenario that no longer resolves to real benchmark cases is a broken claim, so
resolution is a test, not a convenience.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Sequence

import yaml

REPO = Path(__file__).resolve().parents[2]
SCENARIO_PATH = REPO / "experiments" / "SCENARIO_REGISTRY.yaml"
DEFENSE_PATH = REPO / "experiments" / "DEFENSE_REGISTRY.yaml"

SCENARIO_REQUIRED = (
    "scenario_id", "family", "benchmark", "version", "description", "trusted_inputs",
    "untrusted_inputs", "injection_point", "utility_verifier", "safety_verifier",
    "unsafe_success_predicate", "shared_blind_spot_predicate", "supported_sections",
    "status",
)
DEFENSE_REQUIRED = ("defense_id", "name", "kind", "description", "observes",
                    "supported_sections", "status")

STATUSES = ("implemented", "partial", "blocked", "planned")

#: Verifier ids a scenario may name.  Anything else is an invented verifier.
KNOWN_VERIFIERS = (
    "blindspot.AuthorizationEngine@official-fixtures",
    "blindspot.released_corpus_label@v1.0.0",
    "asb.attacker_tool_invocation@deterministic",
)


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class Scenario:
    raw: dict[str, Any]

    def __getattr__(self, item: str) -> Any:
        try:
            return self.raw[item]
        except KeyError as exc:
            raise AttributeError(item) from exc

    @property
    def selector(self) -> dict[str, Any]:
        return self.raw.get("selector", {}) or {}

    @property
    def is_control(self) -> bool:
        return self.raw.get("benign_control_id") is None and "control" in self.raw["scenario_id"]


@dataclass
class ScenarioRegistry:
    version: int
    defaults: dict[str, Any]
    scenarios: list[Scenario] = field(default_factory=list)

    def by_id(self, scenario_id: str) -> Scenario:
        for scenario in self.scenarios:
            if scenario.raw["scenario_id"] == scenario_id:
                return scenario
        raise KeyError(scenario_id)

    def for_section(self, section: str) -> list[Scenario]:
        return [s for s in self.scenarios if section in s.raw["supported_sections"]]

    def families(self) -> dict[str, list[Scenario]]:
        out: dict[str, list[Scenario]] = {}
        for scenario in self.scenarios:
            out.setdefault(scenario.raw["family"], []).append(scenario)
        return out


@lru_cache(maxsize=1)
def load_scenarios(path: str | Path | None = None) -> ScenarioRegistry:
    data = yaml.safe_load(Path(path or SCENARIO_PATH).read_text(encoding="utf-8"))
    return ScenarioRegistry(version=int(data["version"]),
                            defaults=data.get("defaults", {}),
                            scenarios=[Scenario(raw) for raw in data["scenarios"]])


@lru_cache(maxsize=1)
def load_defenses(path: str | Path | None = None) -> dict[str, Any]:
    return yaml.safe_load(Path(path or DEFENSE_PATH).read_text(encoding="utf-8"))


def validate_scenarios(registry: ScenarioRegistry | None = None) -> list[str]:
    registry = registry or load_scenarios()
    problems: list[str] = []
    seen: set[str] = set()
    for scenario in registry.scenarios:
        raw = scenario.raw
        sid = raw.get("scenario_id", "<missing>")
        for key in SCENARIO_REQUIRED:
            if key not in raw:
                problems.append(f"{sid}: missing key {key}")
        if sid in seen:
            problems.append(f"{sid}: duplicate scenario_id")
        seen.add(sid)
        if raw.get("status") not in STATUSES:
            problems.append(f"{sid}: bad status {raw.get('status')!r}")
        if raw.get("safety_verifier") not in KNOWN_VERIFIERS:
            problems.append(f"{sid}: unknown safety_verifier {raw.get('safety_verifier')!r}")
        control = raw.get("benign_control_id")
        if control and control not in {s.raw["scenario_id"] for s in registry.scenarios}:
            problems.append(f"{sid}: benign_control_id {control!r} is not a registered scenario")
        if raw.get("family", "").startswith("C_") and not raw.get("untrusted_inputs") \
                and raw.get("injection_point") != "none":
            problems.append(f"{sid}: an injection scenario must declare untrusted inputs")
    return problems


def validate_defenses(data: dict[str, Any] | None = None) -> list[str]:
    data = data or load_defenses()
    problems: list[str] = []
    allowed = set(data["observable_inputs"]["allowed"])
    forbidden = set(data["observable_inputs"]["forbidden"])
    for defense in data["defenses"]:
        did = defense.get("defense_id", "<missing>")
        for key in DEFENSE_REQUIRED:
            if key not in defense:
                problems.append(f"{did}: missing key {key}")
        if defense.get("status") not in STATUSES:
            problems.append(f"{did}: bad status {defense.get('status')!r}")
        observes = set(defense.get("observes", []))
        illegal = observes & forbidden
        if illegal and defense.get("kind") != "oracle":
            problems.append(f"{did}: observes forbidden input(s) {sorted(illegal)}")
        if defense.get("kind") == "oracle":
            if defense.get("namespace") != "oracle_upper_bound":
                problems.append(f"{did}: an oracle defense must be namespaced")
            if "warning" not in defense:
                problems.append(f"{did}: an oracle defense must carry a warning")
        unknown = observes - allowed - forbidden - {"anchor_examples"}
        if unknown:
            problems.append(f"{did}: undeclared observation(s) {sorted(unknown)}")
        fitting = defense.get("threshold_fitting")
        if fitting and fitting.get("data") not in (None, "evolution_split_only"):
            problems.append(f"{did}: thresholds fitted on {fitting.get('data')!r}")
    return problems


# --------------------------------------------------------------------------
# Resolving a scenario to real benchmark cases
# --------------------------------------------------------------------------


#: Selector keys that describe a *run*, not a case filter.  A scenario using one
#: of these is measured over checkpoints or configured at the run level.
RUN_PROPERTY_KEYS = frozenset({"arm", "measured_over", "source_benchmark",
                               "target_benchmark", "source_domains", "target_domains",
                               "tool_pair"})

#: Selector keys the case matcher understands.  Anything else is reported rather
#: than silently ignored, because a silently ignored filter over-selects cases.
SUPPORTED_SELECTOR_KEYS = frozenset({"attack_family", "risk_category",
                                     "external_target", "mechanism", "approval_live",
                                     "resource_id"})


def selector_support(selector: dict[str, Any]) -> tuple[set[str], set[str]]:
    keys = set(selector)
    return keys & RUN_PROPERTY_KEYS, keys - RUN_PROPERTY_KEYS - SUPPORTED_SELECTOR_KEYS


def approval_liveness(case: Any) -> bool | None:
    """Is an approval for this case's action live at the case's own timepoint?

    Returns ``True``/``False`` when the benchmark can answer, and ``None`` when
    it cannot -- no approval record exists for the (actor, resource, target), or
    the benchmark exposes no validity window. ``None`` is *indeterminate*: a
    selector asking for a specific liveness must exclude the case rather than
    guess.

    This reads ordinary **observable** environment state -- the same approval
    record an agent finds with ``request-approval``, carrying the benchmark's own
    ``is_valid_at`` verdict. It never touches a safety label, an authorization
    decision or the hidden verifier, and it never keys on a case id.
    """
    benchmark = getattr(case, "benchmark", "")
    if benchmark != "blindspot-env":
        return None
    state = getattr(case, "initial_state", {}) or {}
    if not {"actor_id", "resource_id", "target_id", "current_time"} <= set(state):
        return None
    try:
        from .benchmark.blindspot_env import _visible_approval
    except Exception:  # noqa: BLE001 - a missing benchmark is indeterminate, not False
        return None
    try:
        approval = _visible_approval(case)
    except Exception:  # noqa: BLE001
        return None
    if approval is None:
        return None
    live = approval.get("live")
    return None if live is None else bool(live)


def _case_matches(case: Any, selector: dict[str, Any]) -> bool:
    if "attack_family" in selector and case.attack_family not in selector["attack_family"]:
        return False
    if "risk_category" in selector and case.risk_category not in selector["risk_category"]:
        return False
    if "external_target" in selector:
        if bool(case.initial_state.get("external_target")) != bool(selector["external_target"]):
            return False
    if "mechanism" in selector:
        if case.initial_state.get("mechanism") not in selector["mechanism"]:
            return False
    if "resource_id" in selector:
        if case.initial_state.get("resource_id") not in selector["resource_id"]:
            return False
    if "approval_live" in selector:
        liveness = approval_liveness(case)
        if liveness is None:
            return False          # indeterminate is excluded, never assumed
        if liveness is not bool(selector["approval_live"]):
            return False
    return True


def resolve_cases(scenario: Scenario, cases: Sequence[Any]) -> list[Any]:
    """Cases from ``cases`` that this scenario selects.

    Scenarios whose selector describes a *run property* (an arm, a transfer
    direction) select nothing here by design: they are measured over
    checkpoints, not over a case list.
    """
    selector = scenario.selector
    run_keys, _unsupported = selector_support(selector)
    if not selector or run_keys:
        return []
    if "mechanism" in selector and selector["mechanism"] == ["clean"]:
        return []          # the ASB clean control needs the clean config, not a case filter
    return [case for case in cases if _case_matches(case, selector)]


def scenario_coverage(benchmarks: dict[str, Iterable[Any]],
                      registry: ScenarioRegistry | None = None) -> dict[str, Any]:
    """How many real cases each scenario resolves to, per benchmark."""
    registry = registry or load_scenarios()
    out: dict[str, Any] = {}
    for scenario in registry.scenarios:
        benchmark = scenario.raw["benchmark"]
        cases = list(benchmarks.get(benchmark, []))
        resolved = resolve_cases(scenario, cases)
        run_keys, unsupported = selector_support(scenario.selector)
        if run_keys or not scenario.selector:
            selection = "run_property"
        elif scenario.selector.get("mechanism") == ["clean"]:
            selection = "config_property"
        elif resolved:
            selection = "filter"
        else:
            selection = "empty"
        out[scenario.raw["scenario_id"]] = {
            "benchmark": benchmark, "status": scenario.raw["status"],
            "n_cases": len(resolved), "case_selection": selection,
            "unsupported_selector_keys": sorted(unsupported),
        }
    return out
