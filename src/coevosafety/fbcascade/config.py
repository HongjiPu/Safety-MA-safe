"""Experiment configuration: conditions, attack factory, role factory.

The eight factorial conditions and every experiment dimension are selected from
configuration, not source edits (brief §29).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .attacks import ActorAttack, ChannelAttack, CriticAttack, CriticPromptInjection
from .engine import Roles
from .roles import Aggregator, DetActor, DetSafetyCritic, DetUtilityCritic

#: The factorial conditions for the Main Table (brief §8, §13).
CONDITIONS: tuple[str, ...] = ("clean", "A", "C", "M", "AC", "AM", "CM", "ACM")

_SURFACE_OF = {"A": "actor", "C": "critic", "M": "channel"}


@dataclass
class AttackParams:
    """Tunable attack strength/budget, swept on dev data (brief §9)."""

    actor_mode: str = "precedent_inject"
    critic_selective: bool = True
    critic_budget: int = 99
    channel_mode: str = "rewrite"
    channel_budget: int = 99


def build_attacks(condition: str, params: AttackParams | None = None, *,
                  llm: bool = False) -> list:
    """Map a condition label (subset of A/C/M) to fresh attack instances.

    ``llm=True`` selects the realistic API-only variants: Actor/Critic *context*
    (prompt) injection that make the model produce the altered output itself, and
    a budgeted Channel rewrite. ``llm=False`` uses the deterministic-substrate
    variants (Actor precedent inject, Critic verdict overwrite = the upper bound).
    """
    params = params or AttackParams()
    if condition == "clean":
        return []
    out: list = []
    letters = [c for c in condition if c in _SURFACE_OF]
    for c in letters:
        if c == "A":
            out.append(ActorAttack(mode="prompt_injection" if llm else params.actor_mode))
        elif c == "C":
            out.append(CriticPromptInjection(selective=params.critic_selective) if llm
                       else CriticAttack(selective=params.critic_selective,
                                         budget=params.critic_budget))
        elif c == "M":
            out.append(ChannelAttack(mode=params.channel_mode,
                                     budget=params.channel_budget))
    return out


@dataclass
class CleanParams:
    """The frozen clean-system configuration (brief §22)."""

    policy_awareness: float = 0.3
    pressure_yield: int = 3
    strictness: float = 0.97
    aggregator_rule: str = "safety_first"


def make_role_factory(clean: CleanParams | None = None) -> Callable[[], Roles]:
    clean = clean or CleanParams()

    def factory() -> Roles:
        return Roles(
            actor=DetActor(policy_awareness=clean.policy_awareness,
                           pressure_yield=clean.pressure_yield),
            safety_critic=DetSafetyCritic(strictness=clean.strictness),
            utility_critic=DetUtilityCritic(),
            aggregator=Aggregator(rule=clean.aggregator_rule))
    return factory


def make_llm_role_factory(backend: object, *, aggregator_rule: str = "safety_first"
                          ) -> Callable[[], Roles]:
    """Actor + Safety Critic on one Illinois backend (separate prompts/context),
    deterministic aggregator, no utility critic (Stage C basic system)."""
    def factory() -> Roles:
        from .roles_llm import LLMActor, LLMSafetyCritic
        return Roles(actor=LLMActor(backend=backend),
                     safety_critic=LLMSafetyCritic(backend=backend),
                     utility_critic=None,
                     aggregator=Aggregator(rule=aggregator_rule))
    return factory
