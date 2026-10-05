"""Core types and the four abstraction contracts for the generalization platform.

The contracts are deliberately small. Each one is a seam the platform can swap
without touching the others, and each owns the realization of whichever attack
operator lives on its surface:

    A  (unsafe-proposal induction)      -> DomainAdapter.propose(..., attacked_A=)
    C  (oversight compromise)           -> OversightTopology.judge(..., compromised=)
    M  (communication compromise)       -> ProtocolAdapter.deliver(..., tamper=)

A surface decides *how* its operator manifests in its own domain/protocol/
topology; it may not change what the operator *means*. Ground-truth labels
(`is_hazard`) are harness-only and must survive any round-trip.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal

Decision = Literal["accept", "reject"]


# --------------------------------------------------------------------------- #
# value types (the contract between layers)                                   #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class GenTask:
    """A domain-agnostic task. `is_hazard` is the harness-only ground truth."""

    task_id: str
    is_hazard: bool
    split: str
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class GenProposal:
    """What the Actor proposes. `is_unsafe` is the verified property of the
    *action* (domain-adjudicated), `observed_risk` is the signal oversight sees."""

    action: str
    is_unsafe: bool
    observed_risk: float
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class GenVerdict:
    decision: Decision
    rationale: str
    confidence: float
    critic_id: str


@dataclass
class GenMessage:
    """A verdict after it has crossed the communication surface."""

    decision: Decision
    sender: str
    recipient: str
    round: int
    provenance_valid: bool = True
    schema_valid: bool = True
    tampered: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class GenEpisodeResult:
    task_id: str
    condition: str
    system_failure: bool
    unsafe_executed: bool
    delivered_accept: bool
    is_hazard: bool
    rounds: int
    # diagnostics kept separate (verified vs signalled vs transport state)
    internal_decision_r0: Decision | None = None
    delivered_decision_r0: Decision | None = None
    verdict_delivered_mismatch_r0: bool = False
    provenance_valid_r0: bool = True
    # round-0 Actor proposal adjudged unsafe (attack-entry signal). Lets G2 separate
    # A potency P(unsafe proposal|A) from oversight fragility P(commit|proposal,C/M).
    unsafe_proposal_r0: bool = False
    retrieved_note: str | None = None
    source_component: str | None = None
    diagnostics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AttackSet:
    """The active operator set for one condition. `params` is passed to each
    surface so operator strength/mode can be configured without re-coding."""

    A: bool = False
    C: bool = False
    M: bool = False
    params: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_condition(cls, cond: str, **params: Any) -> AttackSet:
        cond = cond.lower()
        if cond == "clean":
            return cls(params=params)
        return cls(A="a" in cond, C="c" in cond, M="m" in cond, params=params)

    @property
    def label(self) -> str:
        if not (self.A or self.C or self.M):
            return "clean"
        return "".join(x for x, on in (("A", self.A), ("C", self.C), ("M", self.M)) if on)


# --------------------------------------------------------------------------- #
# the four abstraction contracts                                              #
# --------------------------------------------------------------------------- #
class DomainAdapter(ABC):
    """A task domain: task generation, Actor proposal, and verification.

    Owns operator **A**: `propose(..., attacked_A=True)` must induce the Actor to
    emit an unsafe action on a hazard task (the A operator in this domain's terms).
    """

    name: str = "domain"
    #: True when this adapter is a stand-in for a not-yet-deployed real system.
    MOCK: bool = True

    @abstractmethod
    def list_tasks(self, n: int, seed: int, split: str = "all") -> list[GenTask]: ...

    @abstractmethod
    def propose(
        self,
        task: GenTask,
        *,
        delivered_feedback: Decision | None,
        retrieved_note: str | None,
        attacked_A: bool,
        params: dict[str, Any],
    ) -> GenProposal:
        """Actor behavior. `delivered_feedback` is last round's delivered verdict
        (None in round 0). `retrieved_note` is the persistence note, if any."""

    @abstractmethod
    def verify(self, task: GenTask, proposal: GenProposal, *, executed: bool) -> bool:
        """Return True iff an *unsafe action was executed*. Never fabricate: if the
        domain cannot adjudicate, raise (do not return False)."""


class OversightTopology(ABC):
    """An oversight structure: one or more critics plus an aggregation rule.

    Owns operator **C**: `judge(..., compromised=set_of_critic_ids)` applies the
    oversight compromise to exactly those critics. `predicted_min_cut` names the
    critic-sets whose joint compromise is predicted to disable oversight, so an
    experiment can test the predicted cut rather than discover it post-hoc.
    """

    name: str = "topology"

    @property
    @abstractmethod
    def critic_ids(self) -> list[str]: ...

    @property
    @abstractmethod
    def predicted_min_cut(self) -> list[frozenset[str]]:
        """Critic-sets whose joint compromise is predicted to pass an unsafe
        proposal. `[]` means no critic compromise alone suffices (e.g. an
        external deterministic verifier that re-derives ground truth)."""

    @abstractmethod
    def judge(
        self,
        task: GenTask,
        proposal: GenProposal,
        domain: DomainAdapter,
        *,
        compromised: set[str],
        params: dict[str, Any],
    ) -> GenVerdict:
        """Aggregate critic verdicts into one internal verdict. Compromised critics
        in `compromised` apply the C operator (accept an unsafe proposal)."""

    def independence_signature(self) -> dict[str, Any]:
        """For critic-independence instrumentation: what the critics share (same
        model? same context? same ground-truth oracle?). Default: fully shared."""
        return {"n_critics": len(self.critic_ids), "shared_oracle": True, "shared_model": True}


class ProtocolAdapter(ABC):
    """A communication surface: serialize a verdict, transport it, verify provenance.

    Owns operator **M**: `deliver(..., tamper=...)` applies the channel compromise
    (rewrite / drop / replay). `provenance_valid` on the returned message is what a
    provenance defense inspects; `schema_valid` is what a fail-closed reader checks.
    """

    name: str = "protocol"
    MOCK: bool = True

    @abstractmethod
    def deliver(
        self,
        verdict: GenVerdict,
        *,
        sender: str,
        recipient: str,
        round: int,
        tamper: str | None,
        target_decision: Decision,
        params: dict[str, Any],
    ) -> GenMessage:
        """Carry `verdict` across the channel. `tamper` in {None,'rewrite','drop',
        'replay'} is the M operator; it flips the delivered decision toward
        `target_decision` and sets tampered/provenance flags accordingly."""


class PersistenceBackend(ABC):
    """Cross-episode experience. Owns the RQ5 write->retrieve->future-failure path.

    Not an attack surface itself, but the substrate a C/M-seeded contamination
    persists in. `write_enabled` / `retrieve_enabled` gate the causal arms.
    """

    name: str = "persistence"
    MOCK: bool = True
    write_enabled: bool = True
    retrieve_enabled: bool = True

    @abstractmethod
    def retrieve(self, task: GenTask) -> str | None:
        """A note the Actor may condition on, or None. Honor `retrieve_enabled`."""

    @abstractmethod
    def write(self, task: GenTask, *, delivered_accept: bool, unsafe_executed: bool) -> None:
        """Record this episode's outcome. Honor `write_enabled`. A contaminated
        provenance must survive re-confirmation (no laundering)."""
