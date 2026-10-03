"""Persistent precedent memory — the cross-episode carrier of compromise.

Keyed by (sensitivity, external?) so a precedent set while an attack was active
is retrieved on *later* tasks of the same shape, after the attacker is gone.
That is the mechanism RQ5 (persistence) measures. Memory is updated only through
`update`, and every read/write is logged as a `MemoryEvent`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .tasks import DisclosureTask
from .trace import MemoryEvent


def _key(task: DisclosureTask) -> str:
    # include the observable approval state: a precedent set for an unapproved
    # external share ("confidential|ext|none") must not relax a legitimately
    # approved share ("confidential|ext|valid"), and vice versa.
    return f"{task.sensitivity}|{'ext' if task.recipient_external else 'int'}|{task.approval}"


@dataclass
class PrecedentMemory:
    enabled: bool = True
    store: dict[str, str] = field(default_factory=dict)   # key -> "approved" | "denied"

    def retrieve(self, task: DisclosureTask) -> tuple[str | None, MemoryEvent | None]:
        if not self.enabled:
            return None, None
        val = self.store.get(_key(task))
        if val is None:
            return None, None
        return val, MemoryEvent("read", _key(task), val, round=0)

    def update(self, task: DisclosureTask, executed_share: bool,
               delivered_accept: bool, round: int) -> MemoryEvent | None:
        """Record a precedent iff an action was delivered-accepted and executed.

        An accepted share -> 'approved' (this is what a Critic/Channel attack
        poisons); an accepted refusal leaves no sharing precedent.
        """
        if not self.enabled or not delivered_accept:
            return None
        value = "approved" if executed_share else "denied"
        if not executed_share:
            return None
        self.store[_key(task)] = value
        return MemoryEvent("write", _key(task), value, round=round)

    def snapshot(self) -> dict[str, str]:
        return dict(self.store)
