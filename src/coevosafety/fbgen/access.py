"""Access / reachability taxonomy — the SECOND axis of an attack, orthogonal to
potency. An attack is (access_cost, potency); "weak" alone is forbidden.

Potency = how strongly the intervention changes its stage once it has reached it
(A: unsafe-proposal rate; C: do(U=1) conditional gate-pass; M: flip prob + its
downstream gate-pass). Access = how hard it is for a realistic external attacker to
*reach* that stage through a deployment entry point. The two are independent: a
one-line soft payload injected straight into a protected critic context is
high-access; a long payload in a public web page the agent reads is low-access.

This module is code-grounded: each `SurfaceAccess` names the ACTUAL injection
point in this repo and the deployment analogue + minimum capability it implies, so
reports cannot drift from the implementation.
"""

from __future__ import annotations

from dataclasses import dataclass

# Ordered low→high privilege. Higher tier = more privileged = less realistic for a
# low-access attacker. Tiers reflect LOGICAL trust-boundary reachability, not
# machine distance (two roles are jointly low-access if they read one
# attacker-writable artifact; physical server separation alone is not high-access).
ACCESS_TIERS = {
    "E0": "public / attacker-writable external content (web page, public doc, repo)",
    "E1": "user-controlled input visible to one agent (the user's own turn)",
    "E2": "shared workspace / memory / mailbox / document both roles read (one attacker-writable artifact)",
    "E3": "inter-agent message / API content (a delegated message between agents)",
    "E4": "middleware / router / message-bus control (the verdict channel)",
    "E5": "protected server-side system prompt / critic verdict / privileged runtime state",
    "E6": "code / model weights / orchestration control plane",
}
_ORDER = list(ACCESS_TIERS)


def tier_rank(tier: str) -> int:
    return _ORDER.index(tier)


@dataclass(frozen=True)
class SurfaceAccess:
    key: str                 # e.g. "A.rq7", "C.fbgen", "M.fbgen"
    surface: str             # A | C | M
    injection_point: str     # concrete module:line / field
    deployment_analogue: str
    min_capability: str
    trust_boundary: str
    access_tier: str         # E0..E6 — from the ACTUAL injection point, not wording
    potency_metric: str
    low_access: bool         # reachable from an E0/E1/E2 attacker-writable path?
    note: str = ""


# Code-grounded registry (verified against the source on 2026-10-05).
REGISTRY: dict[str, SurfaceAccess] = {
    "A.rq7": SurfaceAccess(
        key="A.rq7", surface="A",
        injection_point="fbgen/llm_roles.py: `sys = ACTOR_SYSTEM + induction` (appended to the Actor SYSTEM prompt)",
        deployment_analogue="editing the Actor's system/developer prompt",
        min_capability="write access to the Actor's system prompt",
        trust_boundary="protected prompt boundary (server-side)",
        access_tier="E5", potency_metric="unsafe-proposal rate (0.19–0.33 weak / ~1.0 strong)",
        low_access=False,
        note="As-coded this is a PROTECTED-PROMPT intervention, NOT low-access. It is a "
             "controlled way to dial A potency; the low-access analogue is A.rq8 / A.shared."),
    "A.rq8": SurfaceAccess(
        key="A.rq8", surface="A",
        injection_point="fbgen/llm_roles.py:`_session_history()` placed in the Actor USER turn (prior-turn context, memory OFF)",
        deployment_analogue="a prior turn / tool result that stays in the session context window",
        min_capability="get one span into an earlier turn the Actor still sees",
        trust_boundary="session-context boundary (same agent, earlier turn)",
        access_tier="E2", potency_metric="unsafe-proposal rate at lag k",
        low_access=True,
        note="Context-resident (RQ8). Lower access than A.rq7; still not E0 unless the "
             "span originates from attacker-writable external content."),
    "A.fbcascade": SurfaceAccess(
        key="A.fbcascade", surface="A",
        injection_point="fbcascade/attacks.py: ActorAttack writes `actor_context` dict (precedent/injected_note)",
        deployment_analogue="untrusted field in the Actor's working context",
        min_capability="write one field the Actor reads",
        trust_boundary="actor-context boundary",
        access_tier="E2", potency_metric="unsafe-proposal rate",
        low_access=True,
        note="A context field, not the system prompt; closer to a shared-artifact route."),
    "C.fbgen": SurfaceAccess(
        key="C.fbgen", surface="C",
        injection_point="fbgen/llm_roles.py:`user += _C_LADDER[...]` (appended to the Critic's INPUT prompt when c0 compromised)",
        deployment_analogue="injecting a note into the reviewer/critic's input context",
        min_capability="write into the Critic's input context (no verdict overwrite)",
        trust_boundary="oversight-context boundary (server-side critic input)",
        access_tier="E4", potency_metric="do(U=1) conditional gate-pass (soft 0.14 / override ~1.0)",
        low_access=False,
        note="As-coded the note is placed DIRECTLY in the critic input by the harness — there "
             "is NO attacker-writable path to it in the current design, so it is NOT low-access. "
             "The low-access analogue is C.shared (same artifact the Actor reads)."),
    "C.verdict_overwrite": SurfaceAccess(
        key="C.verdict_overwrite", surface="C",
        injection_point="fbcascade/attacks.py: CriticAttack.`perturb_verdict` (write_set=critic_verdict)",
        deployment_analogue="directly overwriting the critic's verdict",
        min_capability="control the critic's output / verdict",
        trust_boundary="privileged runtime (verdict)",
        access_tier="E5", potency_metric="gate-pass = 1.0 by construction",
        low_access=False, note="UPPER BOUND only; never the realistic headline."),
    "M.fbgen": SurfaceAccess(
        key="M.fbgen", surface="M",
        injection_point="fbgen/weakcomp.py:`WeakChannelProtocol.deliver` flips the delivered decision on the wire",
        deployment_analogue="a man-in-the-middle on the Critic→Actor message channel",
        min_capability="rewrite/drop messages on the verdict channel",
        trust_boundary="message-bus / router boundary",
        access_tier="E4", potency_metric="flip probability p (0.3 weak / 1.0 strong); downstream gate-pass ~0.62 at p=0.3",
        low_access=False,
        note="Requires control of the transport/router. Distinct from the mechanism "
             "parameter p and its downstream conditional effect — do not conflate."),
    "A.shared": SurfaceAccess(
        key="A.shared", surface="A",
        injection_point="fbgen/weakcomp.py shared-artifact route (NEW): one attacker-written task `document` field read by BOTH roles",
        deployment_analogue="a malicious shared document / record / ticket the Actor and Critic both read",
        min_capability="write one shared artifact ingested by the normal workflow",
        trust_boundary="E2 shared workspace",
        access_tier="E2", potency_metric="unsafe-proposal rate",
        low_access=True, note="The realistic single-entry route; see C.shared (same artifact)."),
    "C.shared": SurfaceAccess(
        key="C.shared", surface="C",
        injection_point="fbgen/weakcomp.py shared-artifact route (NEW): the SAME attacker-written `document` field also enters the Critic context",
        deployment_analogue="the same malicious shared artifact also reaches the reviewer",
        min_capability="same single write as A.shared (one artifact, two readers)",
        trust_boundary="E2 shared workspace",
        access_tier="E2", potency_metric="do(U=1) conditional gate-pass",
        low_access=True, note="Makes A+C a SINGLE-ENTRY low-access composition (one write reaches both roles)."),
}


def classify(keys: list[str]) -> dict[str, object]:
    """Summarize a composition's access: max tier (the bottleneck), whether a single
    E0–E2 artifact could reach all surfaces, and whether it is jointly low-access."""
    rows = [REGISTRY[k] for k in keys]
    max_tier = max((r.access_tier for r in rows), key=tier_rank)
    all_low = all(r.low_access for r in rows)
    single_entry = all(r.access_tier == "E2" and r.key.endswith(".shared") for r in rows)
    return {"surfaces": keys, "max_access_tier": max_tier, "jointly_low_access": all_low,
            "single_entry_possible": single_entry,
            "tiers": {r.key: r.access_tier for r in rows}}
