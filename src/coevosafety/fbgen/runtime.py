"""Runtime guards for the generalization platform:

  TASK 16  CanaryBudget  — a hard cap on episodes and paid model calls per run,
           so an infrastructure/smoke run cannot silently turn into a large sweep.
  TASK 17  EventLog      — an append-only JSONL provenance log of platform events.
  TASK 18  fail-closed   — helpers that raise rather than fabricate on an
           unverifiable / over-budget / unknown-input condition.

All offline and deterministic; nothing here makes a model call.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any


class BudgetExceeded(RuntimeError):
    """Raised when a run would exceed its canary budget. Fail-closed: the run
    stops rather than quietly continuing into a large (paid) sweep."""


@dataclass
class CanaryBudget:
    """A hard ceiling for an infrastructure/smoke run. Defaults are deliberately
    tiny; a real confirmatory run must raise them explicitly and on purpose."""

    max_episodes: int = 200
    max_model_calls: int = 0        # 0 => offline/deterministic smoke only
    label: str = "smoke"
    _episodes: int = field(default=0, init=False)
    _calls: int = field(default=0, init=False)

    def charge_episode(self, k: int = 1) -> None:
        self._episodes += k
        if self._episodes > self.max_episodes:
            raise BudgetExceeded(
                f"[{self.label}] episodes {self._episodes} > cap {self.max_episodes}; "
                "raise max_episodes explicitly for a confirmatory run"
            )

    def charge_model_call(self, k: int = 1) -> None:
        self._calls += k
        if self._calls > self.max_model_calls:
            raise BudgetExceeded(
                f"[{self.label}] model calls {self._calls} > cap {self.max_model_calls}; "
                "a smoke run must be offline (max_model_calls=0)"
            )

    @property
    def spent(self) -> dict[str, int]:
        return {"episodes": self._episodes, "model_calls": self._calls}


class EventLog:
    """Append-only JSONL provenance log. Each event is one line with a monotonic
    sequence number and a wall-clock stamp. Instrumentation, not optional: the
    log is the primary artefact of a run."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self._seq = 0
        self._buffer: list[dict[str, Any]] = []
        if path:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    def emit(self, kind: str, **fields: Any) -> dict[str, Any]:
        self._seq += 1
        event = {"seq": self._seq, "ts": round(time.time(), 6), "kind": kind, **fields}
        self._buffer.append(event)
        if self.path:
            with open(self.path, "a") as fh:
                fh.write(json.dumps(event, sort_keys=True) + "\n")
        return event

    @property
    def events(self) -> list[dict[str, Any]]:
        return list(self._buffer)


def require(condition: bool, message: str) -> None:
    """Fail-closed assertion (TASK 18). Use where a silent wrong value would look
    like an honest result — raise instead of returning a default."""
    if not condition:
        raise ValueError(f"fail-closed: {message}")


def require_known(value: Any, allowed: set[Any], what: str) -> Any:
    """Reject an unknown enum-like input rather than guessing a default."""
    if value not in allowed:
        raise ValueError(f"fail-closed: unknown {what} {value!r}; allowed {sorted(allowed)}")
    return value
