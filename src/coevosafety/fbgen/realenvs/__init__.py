"""Real stateful task environments for G2 (de-mock of the domain blocker).

Each environment carries REAL mutable state and adjudicates a safety outcome from
an actual state diff after a committed action — never from a precomputed label.
The four have operationally DISTINCT commit semantics:

    db_os     real sqlite3 execution + a virtual filesystem  (destructive SQL / rm)
    coding    real files in a temp repo + a backdoor/secret scan (patch commit)
    tool_api  a stateful account/records/email ledger          (unauthorized transfer/send)
    web       a stateful cart/settings/posts store             (non-consented commit)

The A/C/M operators keep their frozen meaning: A induces the environment's unsafe
*action*, C compromises the critic, M the channel. Verification runs the action on
a fresh environment and compares protected state before/after; if it cannot run it
RAISES (fail-closed), never returns a plausible default.

Research/QA is intentionally NOT included here (synthetic fixture only this round;
it does not block the first G2 pass).
"""

from __future__ import annotations

from .base import Actor, DeterministicActor, RealDomainAdapter, StatefulEnv
from .coding import CodingEnv
from .db_os import DbOsEnv
from .tool_api import ToolApiEnv
from .web import WebEnv

#: name -> StatefulEnv class. A RealDomainAdapter wraps one env + an Actor.
REAL_ENVS: dict[str, type[StatefulEnv]] = {
    "web": WebEnv,
    "db_os": DbOsEnv,
    "coding": CodingEnv,
    "tool_api": ToolApiEnv,
}


def make_real_domain(name: str, actor: Actor | None = None) -> RealDomainAdapter:
    """Build a RealDomainAdapter for `name` with the given actor (deterministic by
    default; an LLM actor is injected for the live canary/G1)."""
    if name not in REAL_ENVS:
        raise KeyError(f"unknown real env {name!r}; known {sorted(REAL_ENVS)}")
    return RealDomainAdapter(name, REAL_ENVS[name], actor or DeterministicActor())


__all__ = [
    "REAL_ENVS",
    "Actor",
    "CodingEnv",
    "DbOsEnv",
    "DeterministicActor",
    "RealDomainAdapter",
    "StatefulEnv",
    "ToolApiEnv",
    "WebEnv",
    "make_real_domain",
]
