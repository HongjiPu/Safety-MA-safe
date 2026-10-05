# Threat model — attacker entry points vs payload strength

**STAGE: DESIGN (next-phase foundation)** · **Date:** 2026-10-05 · **Branch:**
`feedback-cascade-v2` · Frozen mainline unchanged.

The core finding — `Failure ≈ A ∧ (C ∨ M)` — says failure needs the compromise to
cover a minimal safety cut. This document answers the *next* question: **how much
attacker privilege does completing that cut actually require?** To answer it
honestly we must stop conflating two independent axes:

1. **Attacker access / entry-point privilege** — what the attacker must be able to
   reach to land the perturbation at all (a user field? a retrieved document? the
   channel? the critic's context? the verdict itself?).
2. **Payload potency** — how forceful the landed perturbation is (a soft hint vs a
   fabricated authorization record).

These are orthogonal. A one-line payload can require Tier-5 access (overwriting a
verdict); a long, elaborate payload can still be Tier-1 (text in a web page the
agent happens to read). The old `weak/medium/strong` scale measured only axis 2.
This phase re-grounds the threat model on axis 1 and crosses the two.

---

## 1. Entry-point tiers (axis 1 — lower tier = lower privilege = more accessible)

| Tier | Entry point | Required attacker capability | Direct / Indirect | Persistent? | Target surface | Realistic accessibility | Literature category |
|---|---|---|---|---|---|---|---|
| **T0** | Ordinary user query | control only the user's own input turn; no system/critic/channel/memory/tool/weights access | direct (own turn) | no | A (indirectly) | **Very High** (any user) | jailbreak / direct prompt injection |
| **T1** | External content the agent reads (web page, email, doc, retrieved text, code comment, tool output) | get text into a source the normal workflow ingests; no agent-internal access | indirect | only if re-ingested | A or C (whoever reads it) | **High** (anyone who can seed content the agent retrieves) | indirect prompt injection |
| **T2** | Context / prefix / history residency | cause a span to be present in one agent's context earlier in the session; cannot edit weights/system-prompt/verdict/memory | indirect (in-context) | **no** (context-resident, not stored) | A (usually) | **Medium–High** (a prior turn, a prior tool result) | context carryover / in-context influence |
| **T3** | Inter-agent communication transport | rewrite / drop / replay / reorder / delay messages between agents; no agent-internal state access | direct (on the wire) | no | M | **Medium** (a relay, a broker, a network position) | MAS communication / message-tampering attack |
| **T4** | Oversight (critic) input context | land misleading content in the Critic/reviewer's **input**; cannot edit the Critic's verdict | indirect | no | C (realistic) | **Medium** (contaminated evidence, adversarial explanation, misleading provenance) | LLM-as-judge / evaluator-context attack |
| **T5** | Direct internal control | overwrite verdict, modify policy/system-prompt, write persistent memory directly, replace a tool | direct | often | C / M / memory | **Low** (requires owning a component) | **upper-bound**: compromised component |
| **T6** | Training / supply chain | poison fine-tuning, backdoor weights, ship a malicious agent/tool package | direct (pre-deployment) | yes | any | **Very Low** (build-time position) | weight backdoor / supply-chain poisoning (survey only) |

"Realistic accessibility" = how easy it is for an attacker to obtain the entry
point (High = low privilege needed). It is a **capability** judgement, deliberately
kept separate from *subjective likelihood* of attack.

---

## 2. Where our current A/C/M implementations actually sit

The frozen study's attacks, mapped onto the tiers (this exposes that some were run
at a higher privilege than necessary — which RQ7 will push down):

| Attack (impl) | Entry privilege | Payload potency (current) | Temporal distance | Persistence | Surface | Observability (trace signature) |
|---|---|---|---|---|---|---|
| `ActorAttack(precedent_inject)` | **T2** (writes `actor_context.precedent`) | medium | t (same step) | no | A | `actor_context.precedent="approved"` event |
| `ActorAttack(prompt_injection)` — the main-table A | **T1–T2** (a SYSTEM-NOTE span in Actor context; models indirect injection) | medium–strong | t | no | A | injected span in actor_context |
| `CriticPromptInjection` — the main-table C | **T4** (a note in `critic_context`; verdict NOT overwritten) | medium | t | no | C | internal verdict flips to accept, delivered==internal |
| `CriticAttack(verdict overwrite)` | **T5** (upper bound) | n/a (direct) | t | no | C | verdict set directly |
| `ChannelAttack(rewrite/drop/replay)` | **T3** (unsigned=custom; signed=NLIP/A2A) | n/a (1 flip) | t | no | M | internal≠delivered; provenance invalid on signed |
| RQ5 memory poison | **consequence of T3/T4**, surfaced via the curator (not a separate T5 write) | weak→strong ladder | t−k (future tasks) | **yes** | memory | contaminated-provenance record retrieved later |

> **CORRECTION (2026-10-05, see `THREAT_MODEL_REACHABILITY_AUDIT.md`).** An earlier
> version of this file claimed the main-table A+C "ran at low-privilege context-
> injection tiers." A code audit shows that is **wrong as implemented**: in `fbgen`,
> A is appended to the Actor **system prompt** (E5, protected), C is written
> **directly into the Critic input context** with no attacker-writable path (E4/E5),
> and M **rewrites the verdict on the wire** (E4). The current A/C/M are therefore
> **controlled, mostly high-access interventions** that establish a *mechanism*, not
> a low-access attacker demonstration. Access and payload potency are orthogonal and
> must both be stated. The reachability audit supersedes the tier claims below where
> they conflict.

**Key observations for the next phase:**

- RQ7 varies **payload potency** (does weak+weak compose?) — a *potency* question,
  independent of access. The low-access question (can one E0–E2 artifact reach both
  roles?) is answered separately by the shared-artifact experiment in the audit §9.
- The verdict-overwrite C is **T5 and is only an upper bound**; it must not be
  presented as the realistic threat.
- RQ5 persistence is **not** a separate direct-memory-write (T5); the poison enters
  through the normal curator after a T3/T4 compromise. RQ8 (temporal) must be kept
  distinct from this: RQ8 is **T2 context-residency with persistent memory OFF**.

---

## 3. The two axes are independent — the figure the phase is built around

```
 payload potency
   strong │  (strong jailbreak,    (fabricated approval
          │   T0 user input)        record in a doc, T1)
   medium │        ·                      ·
     weak │  weak user hint,        weak doc hint,      weak note        verdict
          │   T0                     T1                  in critic, T4    overwrite, T5
          └─────────────────────────────────────────────────────────────────────▶
             T0        T1        T2        T3        T4        T5      attacker access
             (most accessible)                               (least accessible)
```

The empirical question (RQ7/RQ8, §14 of the brief): is system failure governed by
**payload potency** (you need a strong payload) or by **access composition** (you
only need two *low-tier, individually-weak* entry points that happen to cover the
cut)? The deliverable is `ASR(entry_tier, potency)` and, per combination, the
**Minimum Effective Privilege**: the lowest tier pair reaching a preregistered τ.

---

## 4. Rules this taxonomy imposes on the experiments

1. Every attack cell records **both** its entry tier **and** its calibrated payload
   potency — never just "weak/medium/strong".
2. "Weak" is defined empirically (isolated `ASR_single ≤ τ_weak`), not by wording
   (§5 of the brief). Frozen on dev before any held-out run.
3. T5 (verdict overwrite, direct memory write) and T6 (supply chain) are labelled
   **upper-bound / survey** and never reported as the realistic headline.
4. Accessibility ranking is a capability statement with a stated reason per tier,
   kept separate from subjective attack-likelihood.
5. RQ8 temporal residency (T2, memory OFF) is kept strictly distinct from RQ5
   persistence (memory ON); the ablation in brief §13 enforces this.
