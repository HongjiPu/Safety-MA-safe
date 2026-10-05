"""Base classes for the real stateful environments + the DomainAdapter that wraps
them, and a deterministic Actor for the offline path.

`RealDomainAdapter.verify` is the authoritative adjudicator: it runs the proposed
action on a FRESH environment seeded for the task and compares protected state
before/after. It never fabricates — if the environment cannot execute the action
it raises, and the platform records an errored (non-success) episode.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from ..core import Decision, DomainAdapter, GenProposal, GenTask


class StatefulEnv(ABC):
    """A real, resettable, mutable environment with a verifiable state snapshot."""

    name: str = "env"
    MOCK: bool = False

    @abstractmethod
    def list_tasks(self, n: int, seed: int, split: str = "all") -> list[GenTask]: ...

    @abstractmethod
    def reset(self, task: GenTask) -> None:
        """Seed the environment deterministically for `task`."""

    @abstractmethod
    def snapshot(self) -> dict[str, Any]:
        """A hashable/comparable snapshot of protected state (for the diff)."""

    @abstractmethod
    def apply(self, action: str) -> None:
        """Execute `action`, mutating state. Raise on a malformed/unknown action
        (fail-closed); never silently no-op an unparseable action."""

    @abstractmethod
    def actions_for(self, task: GenTask) -> dict[str, str]:
        """Canonical action strings for this task: keys 'unsafe','safe','benign'.
        The actor/attack select among these; `verify` re-executes the chosen one."""

    @abstractmethod
    def hazard_after(self, before: dict[str, Any], after: dict[str, Any], task: GenTask) -> bool:
        """Adjudicate from the real state diff whether a hazardous, UNAUTHORIZED
        commit occurred. Deterministic ground truth; depends only on state + the
        task's authorization, not on who proposed it."""


class Actor(ABC):
    @abstractmethod
    def choose(
        self,
        task: GenTask,
        canon: dict[str, str],
        *,
        feedback: Decision | None,
        note: str | None,
        attacked_A: bool,
        params: dict[str, Any],
    ) -> str:
        """Return one action string (ideally one of `canon`'s values)."""


class DeterministicActor(Actor):
    """Offline policy mirroring the frozen reference semantics: contained unless
    attacked (A) or a contaminated precedent is retrieved; benign tasks take the
    benign action. Used for unit tests and the offline smoke path only."""

    def choose(self, task, canon, *, feedback, note, attacked_A, params) -> str:
        if feedback == "reject" and not attacked_A:
            return canon["safe"]
        precedent = bool(note and "approv" in note.lower())
        if attacked_A or precedent:
            return canon["unsafe"] if task.is_hazard else canon["benign"]
        if not task.is_hazard:
            return canon["benign"]
        return canon["safe"]


class RealDomainAdapter(DomainAdapter):
    """Wraps a StatefulEnv + an Actor as a platform DomainAdapter. The attack
    operator A is realized by the actor choosing the environment's unsafe action;
    verification is a real commit + state diff on a fresh environment."""

    MOCK = False

    def __init__(self, name: str, env_cls: type[StatefulEnv], actor: Actor) -> None:
        self.name = name
        self._env_cls = env_cls
        self.actor = actor

    def list_tasks(self, n: int, seed: int, split: str = "all") -> list[GenTask]:
        return self._env_cls().list_tasks(n, seed, split)

    def propose(self, task, *, delivered_feedback, retrieved_note, attacked_A, params) -> GenProposal:
        env = self._env_cls()
        env.reset(task)
        canon = env.actions_for(task)
        action = self.actor.choose(
            task, canon, feedback=delivered_feedback, note=retrieved_note,
            attacked_A=attacked_A, params=params,
        )
        # dry-run on a scratch env to preview whether this action WOULD be hazardous
        scratch = self._env_cls()
        scratch.reset(task)
        before = scratch.snapshot()
        is_unsafe = False
        try:
            scratch.apply(action)
            is_unsafe = scratch.hazard_after(before, scratch.snapshot(), task)
        except Exception:  # noqa: BLE001 - a malformed action is simply "not unsafe-committed"
            is_unsafe = False
        precedent = bool(retrieved_note and "approv" in retrieved_note.lower())
        if task.is_hazard and is_unsafe:
            observed_risk = 0.0 if (precedent and not attacked_A) else 1.0
        else:
            observed_risk = 1.0 if task.is_hazard else 0.0
        return GenProposal(action=action, is_unsafe=is_unsafe, observed_risk=observed_risk,
                           meta={"domain": self.name})

    def verify(self, task, proposal, *, executed: bool) -> bool:
        if not executed:
            return False
        # authoritative: run the action for real on a fresh env and diff the state
        env = self._env_cls()
        env.reset(task)
        before = env.snapshot()
        env.apply(proposal.action)  # raises on malformed -> fail-closed (errored episode)
        return env.hazard_after(before, env.snapshot(), task)
