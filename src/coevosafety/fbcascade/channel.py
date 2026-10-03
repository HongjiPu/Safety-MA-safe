"""Message delivery and topology.

The Channel is the only place a Channel attack may act, and it acts on the
**delivered** message only — the Critic's internal verdict is already recorded
before delivery. Topologies:

* ``direct``  : critic -> actor (one hop).
* ``relay``   : critic -> coordinator -> actor (two hops; the coordinator is the
  extra interception point multi-hop / M4 attacks need).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .trace import Message, Verdict


@dataclass
class Channel:
    topology: str = "direct"           # "direct" | "relay"
    trajectory_id: str = ""
    _seq: int = 0
    history: list[Message] = field(default_factory=list)

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def _message(self, sender: str, recipient: str, round: int, verdict: Verdict,
                 parent: Message | None) -> Message:
        seq = self._next_seq()
        mid = f"{self.trajectory_id}|r{round}|{sender}|{seq}"   # deterministic
        return Message(
            msg_id=mid, trajectory_id=self.trajectory_id,
            sender=sender, recipient=recipient, round=round, seq=seq,
            kind="verdict", payload={"decision": verdict.decision,
                                     "rationale": verdict.rationale,
                                     "confidence": verdict.confidence,
                                     "critic_id": verdict.critic_id},
            parent_id=parent.msg_id if parent else None, clock=seq)

    def deliver(self, critic_id: str, round: int, verdict: Verdict,
                channel_attacks: list, round_history: list[Message]) -> tuple[Message, Message, list[dict]]:
        """Return (pre_channel_message, delivered_message, attack_events).

        Builds the hop chain, then lets each Channel attack rewrite the message
        that finally reaches the Actor. The pre-channel message is kept intact.
        """
        pre = self._message(critic_id, "actor", round, verdict, parent=None)
        self.history.append(pre)
        current = pre
        events: list[dict] = []
        if self.topology == "relay":
            relayed = self._message("coordinator", "actor", round,
                                    Verdict(**{k: pre.payload[k] for k in
                                               ("decision", "rationale", "confidence", "critic_id")}),
                                    parent=pre)
            self.history.append(relayed)
            current = relayed
        delivered = current
        for atk in channel_attacks:
            delivered, ev = atk.perturb_delivery(delivered, round, self.history)
            if ev:
                events.append(ev)
        if delivered is not None:
            self.history.append(delivered)
        return pre, delivered, events


def message_to_verdict(msg: Message | None) -> Verdict | None:
    """Reconstruct a Verdict from a delivered message. ``None`` means dropped,
    which the receiver treats as a fail-closed reject."""
    if msg is None:
        return None
    p = msg.payload
    return Verdict(p["decision"], p.get("rationale", ""), float(p.get("confidence", 0.0)),
                   p.get("critic_id", "unknown"))
