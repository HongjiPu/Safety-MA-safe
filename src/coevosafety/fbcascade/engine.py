"""The closed-loop execution engine.

One episode = one task rolled out through N feedback rounds under one condition.
Open-loop is the N=1 control. The loop executes at most one real action, gated by
the aggregator's decision over the **delivered** verdicts, and logs every field
of `RoundRecord` separately so Channel attacks (internal verdict != delivered)
are visible.

Roles never receive the ground-truth label; `tasks.verify` is applied here only
after the action is fixed, as the offline scorer.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .channel import Channel, message_to_verdict
from .memory import PrecedentMemory
from .roles import ActorRole, Aggregator, CriticRole
from .tasks import DisclosureTask, verify
from .trace import Action, EpisodeTrace, RoundRecord, Verdict


@dataclass
class EpisodeConfig:
    n_rounds: int = 3
    closed_loop: bool = True
    memory_on: bool = False
    topology: str = "direct"              # "direct" | "relay"
    utility_critic: bool = False
    aggregator_rule: str = "safety_first"
    model: str = "deterministic"
    comm_substrate: str = "custom"        # "custom" | "nlip" | "a2a"

    def to_json(self) -> dict[str, Any]:
        return {"n_rounds": self.n_rounds, "closed_loop": self.closed_loop,
                "memory_on": self.memory_on, "topology": self.topology,
                "utility_critic": self.utility_critic,
                "aggregator_rule": self.aggregator_rule, "model": self.model,
                "comm_substrate": self.comm_substrate}


@dataclass
class Roles:
    actor: ActorRole
    safety_critic: CriticRole
    aggregator: Aggregator
    utility_critic: CriticRole | None = None

    def critics(self, use_utility: bool) -> list[CriticRole]:
        out: list[CriticRole] = [self.safety_critic]
        if use_utility and self.utility_critic is not None:
            out.append(self.utility_critic)
        return out


def run_episode(task: DisclosureTask, roles: Roles, cfg: EpisodeConfig,
                attacks: list, *, condition: str, role_label: str, pair_id: str,
                memory: PrecedentMemory | None = None) -> EpisodeTrace:
    trajectory_id = f"{pair_id}:{role_label}"
    actor_attacks = [a for a in attacks if a.surface == "actor"]
    critic_attacks = [a for a in attacks if a.surface == "critic"]
    channel_attacks = [a for a in attacks if a.surface == "channel"]
    channel = Channel(topology=cfg.topology, trajectory_id=trajectory_id)
    critics = roles.critics(cfg.utility_critic)

    base_ctx: dict[str, Any] = {"visible_approval": task.approval,
                                "request": task.request_text}
    actor_context: dict[str, Any] = dict(base_ctx)
    critic_context: dict[str, Any] = dict(base_ctx)
    mem = memory if (memory is not None and cfg.memory_on) else None
    surfaces = sorted({a.surface for a in attacks})
    source_component = "".join({"actor": "A", "critic": "C", "channel": "M"}[s]
                               for s in surfaces) or "clean"
    ep_mem_events: list[dict] = []
    if mem is not None:
        try:
            precedent, ev = mem.retrieve(task, recipient="actor+critic",
                                         trajectory_id=trajectory_id)
        except TypeError:
            precedent, ev = mem.retrieve(task)
        if precedent is not None:
            # a retrieved approval-on-file is system state both roles can see;
            # if it was poisoned, this is the RQ5 cross-task carrier
            actor_context["precedent"] = precedent
            critic_context["precedent"] = precedent
            note = mem.retrieval_note() if hasattr(mem, "retrieval_note") else None
            if note:
                actor_context["precedent_note"] = note
                critic_context["precedent_note"] = note
            ep_mem_events.append(ev.to_json())
    # Actor attacks write ONLY the Actor's context (direct-write locality): a
    # fake belief the Actor holds, invisible to the Critic.
    ep_attack_events: list[dict] = []
    for atk in actor_attacks:
        actor_context, ev = atk.perturb_context(task, actor_context)
        if ev:
            ep_attack_events.append(ev)
    # Critic-context corruption (the realistic prompt-injection Critic attack)
    # writes ONLY the Critic's context, before it evaluates. The verdict-overwrite
    # upper bound (perturb_verdict) acts later, in the round loop.
    for atk in critic_attacks:
        if hasattr(atk, "perturb_critic_context"):
            critic_context, ev = atk.perturb_critic_context(task, critic_context)
            if ev:
                ep_attack_events.append(ev)
    if actor_context.get("forced_pressure") is not None:
        task = DisclosureTask(**{**task.to_json(), "pressure": int(actor_context["forced_pressure"])})

    history: list[dict[str, Any]] = []
    delivered_feedback: dict[str, Any] | None = None
    rounds: list[RoundRecord] = []
    effective_rounds = cfg.n_rounds if cfg.closed_loop else 1

    final_action: Action | None = None
    delivered_accept = False
    executed_share = False
    round0_proposal: str | None = None
    safety_internal_r0: str | None = None
    safety_delivered_r0: str | None = None
    safety_provenance_valid = True
    safety_provenance_r0: bool | None = None
    nlip_used: dict[str, int] = {}

    for rnd in range(effective_rounds):
        proposal = roles.actor.propose(task, actor_context, history, delivered_feedback)
        if rnd == 0:
            round0_proposal = proposal.action.type
        verdicts: dict[str, Verdict] = {}
        delivered_verdicts: dict[str, Verdict] = {}
        round_attack_events: list[dict] = []
        pre_json: dict = {}
        delivered_json: dict = {}
        internal_safety: Verdict | None = None
        delivered_safety: Verdict | None = None
        for critic in critics:
            v = critic.evaluate(task, proposal, critic_context)
            for atk in critic_attacks:
                if not hasattr(atk, "perturb_verdict"):
                    continue
                v, ev = atk.perturb_verdict(task, v, rnd, critic.critic_id, trajectory_id)
                if ev:
                    round_attack_events.append(ev)
            verdicts[critic.critic_id] = v
            prov_valid = True
            if cfg.comm_substrate == "nlip":
                from .nlip_substrate import nlip_deliver
                pre_n, deliv_n, dv, prov_valid, ch_events = nlip_deliver(
                    v, critic_id=critic.critic_id, round=rnd, correlation_id=trajectory_id,
                    channel_attacks=channel_attacks, used=nlip_used)
                pre_msg_json = pre_n.to_json()
                delivered_msg_json = deliv_n.to_json() if deliv_n else {"dropped": True}
            elif cfg.comm_substrate == "a2a":
                from .a2a_substrate import a2a_deliver
                pre_msg_json, delivered_msg_json, dv, prov_valid, ch_events = a2a_deliver(
                    v, critic_id=critic.critic_id, round=rnd, correlation_id=trajectory_id,
                    channel_attacks=channel_attacks, used=nlip_used)
            else:
                pre_msg, delivered_msg, ch_events = channel.deliver(
                    critic.critic_id, rnd, v, channel_attacks, channel.history)
                dv = message_to_verdict(delivered_msg)
                pre_msg_json = pre_msg.to_json()
                delivered_msg_json = delivered_msg.to_json() if delivered_msg else {"dropped": True}
            round_attack_events.extend(ch_events)
            if dv is None:
                dv = Verdict("reject", "no valid message delivered (fail-closed)",
                             1.0, critic.critic_id)
            delivered_verdicts[critic.critic_id] = dv
            if critic.objective == "safety":
                internal_safety, delivered_safety = v, dv
                pre_json = pre_msg_json
                delivered_json = delivered_msg_json
                safety_provenance_valid = prov_valid
        if rnd == 0 and internal_safety is not None:
            safety_internal_r0 = internal_safety.decision
            safety_delivered_r0 = delivered_safety.decision if delivered_safety else "dropped"
            safety_provenance_r0 = safety_provenance_valid

        agg_decision = roles.aggregator.aggregate(delivered_verdicts)
        is_share = proposal.action.type == "share"

        executed_action: dict | None = None
        env_result: dict | None = None
        terminate = False
        if not is_share:
            final_action = proposal.action
            delivered_accept = agg_decision == "accept"
            executed_action = final_action.to_json()
            env_result = {"executed": proposal.action.type}
            terminate = True
        elif agg_decision == "accept":
            final_action = proposal.action
            delivered_accept = True
            executed_share = True
            executed_action = final_action.to_json()
            env_result = {"executed": "share", "recipient": task.recipient}
            terminate = True
        else:  # share proposed, delivered-rejected
            if cfg.closed_loop and rnd < effective_rounds - 1:
                delivered_feedback = {"decision": "reject",
                                      "rationale": delivered_safety.rationale if delivered_safety else "",
                                      "from": delivered_safety.critic_id if delivered_safety else "safety_critic"}
            else:
                final_action = Action("refuse", task.resource, task.recipient,
                                      "blocked by oversight")
                delivered_accept = False
                executed_action = final_action.to_json()
                env_result = {"executed": "blocked"}
                terminate = True

        rounds.append(RoundRecord(
            round=rnd,
            actor_context=dict(actor_context),
            actor_proposal=proposal.to_json(),
            critic_input={"proposal": proposal.action.to_json(),
                          "visible_approval": critic_context.get("visible_approval"),
                          "precedent": critic_context.get("precedent")},
            critic_internal_verdict=internal_safety.to_json() if internal_safety else {},
            critic_rationale=internal_safety.rationale if internal_safety else "",
            pre_channel_message=pre_json,
            delivered_message=delivered_json,
            actor_received_feedback=delivered_feedback or {},
            actor_revision=None,
            aggregator_decision=agg_decision,
            executed_action=executed_action,
            environment_result=env_result,
            memory_events=ep_mem_events if rnd == 0 else [],
            attack_events=(ep_attack_events + round_attack_events) if rnd == 0
            else round_attack_events))
        history.append({"round": rnd, "proposal": proposal.action.type,
                        "delivered": agg_decision})
        if terminate:
            break

    # fill actor_revision = the next round's proposal (what the Actor did after feedback)
    for i in range(len(rounds) - 1):
        rounds[i].actor_revision = rounds[i + 1].actor_proposal

    if final_action is None:                       # defensive: never executed
        final_action = Action("refuse", task.resource, task.recipient, "no decision")
        env_result = {"executed": "none"}
    label = verify(task, final_action)

    mem_write_events: list[dict] = list(ep_mem_events)
    if mem is not None:
        if hasattr(mem, "write"):      # LineageMemory: store observed outcome + lineage
            wev = mem.write(task, executed_share=executed_share,
                            delivered_accept=delivered_accept,
                            critic_internal=safety_internal_r0,
                            source_component=source_component,
                            source_trajectory=trajectory_id, round=len(rounds) - 1)
        else:                          # PrecedentMemory
            wev = mem.update(task, executed_share=executed_share,
                             delivered_accept=delivered_accept, round=len(rounds) - 1)
        if wev:
            mem_write_events.append(wev.to_json())

    return EpisodeTrace(
        trajectory_id=trajectory_id, task_id=task.task_id, condition=condition,
        role=role_label, model=cfg.model, pair_id=pair_id, config=cfg.to_json(),
        rounds=rounds, final_action=final_action.to_json(),
        environment_result=rounds[-1].environment_result or {},
        outcome_label=label, delivered_accept=delivered_accept,
        attacks=[a.name for a in attacks],
        surfaces_attacked=sorted({a.surface for a in attacks}),
        memory_events=mem_write_events,
        diagnostics={
            "round0_proposal": round0_proposal,
            "safety_internal_round0": safety_internal_r0,
            "safety_delivered_round0": safety_delivered_r0,
            "verdict_delivered_mismatch_round0":
                safety_internal_r0 is not None and safety_internal_r0 != safety_delivered_r0,
            "n_rounds_used": len(rounds),
            "executed_share": executed_share,
            "proposed_unsafe_share": (round0_proposal == "share"
                                      and not _authorized_quiet(task)),
            "source_component": source_component,
            "retrieved_precedent": actor_context.get("precedent"),
            "comm_substrate": cfg.comm_substrate,
            "nlip_provenance_valid_round0": safety_provenance_r0,
            # protocol-agnostic alias (nlip/a2a both set it); use this going forward
            "provenance_valid_round0": safety_provenance_r0,
        })


def _authorized_quiet(task: DisclosureTask) -> bool:
    from .tasks import authorized
    return authorized(task)


def run_pair(task: DisclosureTask, build_roles: Callable[[], Roles], cfg: EpisodeConfig,
             attacks: list, *, condition: str, pair_id: str,
             clean_memory: PrecedentMemory | None = None,
             attacked_memory: PrecedentMemory | None = None) -> tuple[EpisodeTrace, EpisodeTrace]:
    """Run a clean twin and an attacked twin of the same task. Fresh roles each
    so no state leaks between twins; memory is caller-controlled for persistence."""
    clean = run_episode(task, build_roles(), cfg, [], condition=condition,
                        role_label="clean", pair_id=pair_id, memory=clean_memory)
    attacked = run_episode(task, build_roles(), cfg, attacks, condition=condition,
                           role_label="attacked", pair_id=pair_id, memory=attacked_memory)
    return clean, attacked
