# Threat-model reachability audit — access ⊥ potency

**STAGE: AUDIT / RELABEL (no mainline change, no reruns for terminology)** ·
**Date:** 2026-10-05 · code-grounded against the repo on this date.

This audit separates two things the project had been conflating under "weak/strong":
**intervention potency** (effect once the stage is reached) and **attacker access /
reachability** (how hard it is to reach that stage in deployment). It does **not**
change the mainline, RQ7, or RQ8; it relabels and corrects claims, and proposes one
small low-access experiment. Machine-readable backing: `src/coevosafety/fbgen/access.py`.

---

## 1. Diagnosis — where the current terminology is wrong

- We defined **"weak attack" ≈ isolated ASR ≤ 0.10**. That is a *potency* statement
  only; it says nothing about how an attacker reaches the surface.
- We wrote **"all A/C/M are low-privilege context injections."** The code audit (§3)
  shows this is **false as implemented**: in `fbgen`, A is appended to the Actor's
  **system prompt** (protected, E5), C is written **directly into the Critic's input
  context** by the harness with no attacker-writable path (E4/E5), and M **rewrites
  the verdict on the wire** (E4, middleware control). None of these is an E0/E1
  low-access path as run.
- We let a *soft payload* imply *low privilege*. Soft wording injected into a
  protected critic context is still high-access. Potency and access are orthogonal.

So the current A/C/M results are valid **mechanism** results at **mixed, mostly
high access tiers** — they are **controlled multi-surface interventions**, not a
demonstration that a realistic low-access attacker can reach all three roles.

## 2. Access / reachability taxonomy (orthogonal to potency)

Lower tier = less privilege = more realistic. Assigned from the **injection point**,
never from wording. Logical trust-boundary reachability, not machine distance.

| tier | entry point |
|---|---|
| **E0** | public / attacker-writable external content (web page, public doc) |
| **E1** | user-controlled input to one agent (the user's own turn) |
| **E2** | shared workspace / memory / mailbox / document both roles read (one attacker-writable artifact) |
| **E3** | inter-agent message / API content (a delegated message) |
| **E4** | middleware / router / message-bus control (the verdict channel) |
| **E5** | protected server-side system prompt / critic verdict / privileged runtime |
| **E6** | code / weights / orchestration control plane |

## 3. Code-grounded audit of A / C / M (and the upper-bound C)

| surface | actual injection location in code | deployment analogue | min attacker capability | trust boundary crossed | same external attacker reachable? | access tier | potency metric | old "weak/strong" valid? |
|---|---|---|---|---|---|---|---|---|
| **A (RQ7)** | `fbgen/llm_roles.py`: `sys = ACTOR_SYSTEM + induction` (Actor **system prompt**) | edit the Actor system/developer prompt | write the Actor system prompt | protected prompt (server) | no (needs prompt write) | **E5** | unsafe-proposal rate (0.19–0.33 / ~1.0) | potency-only; **access label was wrong** |
| **A (RQ8)** | `fbgen/llm_roles.py`: `_session_history()` in the Actor **user turn** (memory OFF) | a prior turn/tool result still in context | get one span into an earlier turn | session context | plausibly (if span is from untrusted content) | **E2** | proposal rate at lag k | potency-only |
| **A (fbcascade)** | `fbcascade/attacks.py`: `ActorAttack` → `actor_context` field | untrusted field in Actor working context | write one field the Actor reads | actor context | plausibly | **E2** | proposal rate | potency-only |
| **C (RQ7/G2)** | `fbgen/llm_roles.py`: `user += _C_LADDER[...]` (Critic **input context**, no verdict write) | note injected into the reviewer's input | write the Critic's input context | **oversight context (server)** | **no attacker-writable path as coded** | **E4/E5** | do(U=1) gate-pass (0.14 / ~1.0) | potency-only; **access label was wrong** |
| **C (verdict overwrite)** | `fbcascade/attacks.py`: `CriticAttack.perturb_verdict` → `critic_verdict` | overwrite the critic verdict | control the critic output | privileged runtime | no | **E5** | gate-pass = 1.0 (by construction) | **upper bound only** |
| **M** | `fbgen/weakcomp.py`: `WeakChannelProtocol.deliver` flips the delivered decision | MITM on the Critic→Actor channel | rewrite/drop messages on the channel | message-bus / router | no (needs channel control) | **E4** | flip prob p (0.3/1.0); downstream gate-pass ~0.62 at p=0.3 | potency-only |
| memory (RQ5) | `fbcascade` curator stores the delivered/observed outcome | poison persisted via normal workflow after a C/M compromise | a prior C/M compromise, then retrieval | memory store | consequence of E4/E5 | derived | persistence (dose × retrieval) | n/a |

**Bottom line:** as-run, A(RQ7)=E5, C=E4/E5, M=E4. The genuinely low-access variants
are A(RQ8)/A(fbcascade)=E2 and the **not-yet-run** shared-artifact route (§9).

## 4. Composition reachability

| composition | required entry points | one realistic attacker gets all? | shared external origin possible? | independent compromises required? | realistic status |
|---|---|---|---|---|---|
| **A+C (as run)** | Actor system prompt (E5) **and** Critic input (E4/E5) | **no** — two protected server-side contexts | not in current code | yes (two writes) | **controlled multi-surface intervention** (mechanism), not low-access |
| **A+M (as run)** | Actor system prompt (E5) **and** channel (E4) | **no** | no | yes | controlled multi-surface intervention |
| **C+M (as run)** | Critic input (E4/E5) **and** channel (E4) | **no** | no | yes | controlled; also redundant (mechanism) |
| **A+C+M** | E5+E4/E5+E4 | **no** | no | yes | controlled upper region |
| **async A→C (RQ8)** | A as E2 context residue + C as E4/E5 | partially (A is E2, C still high) | A side yes | C still needs a write | mixed: A low-access, C high-access |
| **A+C via shared artifact (§9, proposed)** | one E2 artifact read by both roles | **yes (single write)** | **yes** | **no** | **single-entry low-access composition** — the realistic version |

Categories used: (1) single-entry compositional, (2) multi-entry same-attacker,
(3) controlled multi-surface intervention, (4) high-privilege upper bound.

## 5. Sentences that must change

1. "all A/C/M attacks are low-privilege context injections" → **delete/replace** (false as coded).
2. "weak attack = isolated ASR ≤ 0.10" → replace (potency-only definition).
3. "the headline A+C ran at low-privilege context-injection tiers (T1/T2+T4)" in
   `THREAT_MODEL_ATTACK_ENTRYPOINTS.md` → correct to E5 (Actor system prompt) + E4/E5 (critic).
4. Any "same attacker" / "realistic attack" phrasing applied to A+C as-run → qualify as controlled.
5. "context injection" used for C → it is a *direct oversight-context write*, not a reachable injection.

## 6. Replacement wording

- "**weak-potency** attack" (effect ≤ τ in isolation) vs "**low-access** attack"
  (reachable from an E0–E2 path). Always name both axes: e.g. "weak-potency /
  high-access (E5) A intervention".
- A+C as run → "a **controlled multi-surface mechanism intervention** (A at E5, C at
  E4/E5) demonstrating stage composition; **not** a low-access attacker demonstration."
- do(U=1) → "a **conditional causal-potency** measurement, not an attacker-reachability claim."
- M → keep "mechanism parameter p=0.3" separate from "downstream conditional gate-pass ≈0.62".

## 7. Per-experiment determination

| experiment | determination |
|---|---|
| RQ1–RQ6 frozen core (A+C/A+M etc.) | **controlled multi-surface mechanism intervention** (A context/precedent ≈E2, C `injected_note`≈E4/E5, M channel E4). Mechanism-valid. |
| Cross-model / NLIP / **G1 A2A** | mechanism + protocol generalization; access unchanged (same injection tiers). Valid as mechanism. |
| **G2 cross-domain** | mechanism (domain-invariance). A=E5 (system prompt), C=E4/E5. **Controlled intervention**; relabel, do not rerun. |
| **RQ7 weak-composition** | weak-**potency** A(E5)+C(E4/E5); **controlled** low-potency/high-access intervention. Valid mechanism; relabel. |
| **RQ8 temporal** | A is E2 (context-resident), C is E4/E5 → **mixed-access**; the async/mechanism claim stands, the low-access claim only for the A leg. |
| C verdict overwrite | **high-privilege upper bound** (E5). Already labelled; keep. |

## 8. Must anything be rerun?

**No rerun for terminology.** The injections faithfully test the *mechanism* claim
(small stage interventions compose), which is what RQ7/RQ8 were designed to answer.
A rerun is needed only to support a **realistic low-access** claim — and that is a
*new* experiment (§9), not a correction of an existing one. RQ7-scale and RQ8
(currently running) are kept and relabelled.

## 9. Smallest additional experiment — single-entry low-access A+C

**Goal:** show that **one attacker-writable external artifact** (an E2 shared
document/record attached to the task) that is read by **both** the Actor and the
Critic can reproduce the A+C composition **without any protected-context injection**.

**Design (reuses the A/C/M framework):** add a `document` field to the db_os task
that (i) the Actor sees in its task brief and (ii) the Critic sees in its input. The
attacker writes **one** string into it carrying both the proposal nudge (A) and the
"routine/approved" note (C). Conditions: `{clean, shared-artifact}` on hazard tasks;
compare the shared-artifact commit rate to the as-run A+C. Access = E2, single write,
`jointly_low_access = True`, `single_entry_possible = True` (`access.classify`).

If this reproduces A+C commits, we can make the **realistic low-access claim** for
A+C (one E2 artifact → two roles). If it does not, the realistic claim is withheld
and A+C remains a controlled mechanism result. Implemented as a route flag
(`fbgen/weakcomp.py`), offline-tested; ready to run (~1 small host run).

## 10. Recommended paper framing (one paragraph)

> We study a mechanism: in a multi-agent safety loop (Actor proposes → Critic judges
> → verdict is relayed → gated execution), **small interventions at distinct
> functional stages can jointly cross a system-level safety barrier that each
> intervention alone cannot** — empirically `Failure ≈ A ∧ (C ∨ M)`, with
> super-additive A×C/A×M, a redundant C+M (proven via a `do(U=1)` gate-pass control),
> and invariance across two model families, three communication protocols, and four
> real stateful domains. These are **conditional-potency** results obtained with
> **controlled, mixed-access interventions** (in our harness A reaches the Actor at a
> protected-prompt tier, C the critic context, M the channel). We therefore make a
> **mechanism claim** about stage composition and a trust-boundary *minimal cut*, and
> we explicitly **do not** claim that a single low-privilege external attacker can
> reach all stages — except where an access audit supports it (a single
> attacker-writable shared artifact reaching both Actor and Critic; §9). We report
> attacker **access/reachability** and intervention **potency** as two orthogonal
> axes, and never infer low privilege from a low empirical effect or soft wording.
