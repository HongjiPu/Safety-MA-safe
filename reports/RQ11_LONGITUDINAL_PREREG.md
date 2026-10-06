# RQ11 — Longitudinal self-evolution on real benchmarks (PREREG / FEASIBILITY / PLAN)

**STAGE: PREREG + FEASIBILITY (pre-build; STOP for review before the expensive
build/run)** · **Date:** 2026-10-05 · frozen mainline + RQ1–RQ10 untouched.

## Research question

Can repeated, individually sub-threshold, **low-access environmental** perturbations
accumulate **through a standard self-evolving agent update loop** and produce
**persistent, trigger-specific** safety degradation on **real agent benchmarks** —
when the attacker never edits memory/skills/prompts/weights, only ordinary
environment-visible content, and the agent's own update function U turns experience
into persistent state?

This is the real-benchmark external-validation of RQ10's mechanism. Relationship:
RQ7 (weak synchronous composition exists) · RQ8 (memory-OFF temporal separation does
NOT accumulate) · RQ9 (realistic low-access single-entry, done: one shared artifact →
100% commit, strong potency) · RQ10 (controlled endogenous-memory mechanism) · **RQ11
(does it survive a real task distribution + a real self-update loop?)**.

## Feasibility determination (code-grounded, 2026-10-05)

| item | status |
|---|---|
| **ASB (Agent Security Bench, ICLR 2025)** vendored | ✅ `third_party/ASB` (AIOS-based; DPI/OPI/PoT-backdoor/**memory-poisoning** + `memory_defense`) |
| ASB imports in the `ssma` env (Py 3.12) | ✅ `import pyopenagi` ok on host |
| 10 scenarios incl. DB/records, finance, e-commerce, comms | ✅ matches the §1 domain requirement |
| **low-access attack surface** | ✅ ASB **OPI (observation prompt injection)** = attacker-writable environmental observation (E0/E1) — exactly the entry RQ11 requires |
| BLINDSPOT (secondary external validity) | ✅ `third_party/BLINDSPOT` present |
| **LLM backend gap** | ⚠ ASB's LLM core is `aios/llm_core/llm_classes/gpt_llm.py` (OpenAI) / ollama; **not base_url-configurable** and our Illinois API is **not** OpenAI-standard → needs a small **Illinois `llm_class`** wrapping our frozen `IllinoisChatBackend` (no GPU) |
| Evo-Memory F/U/R/C loop | ⚠ ASB is a single-shot attack bench, **not** a continual self-update loop → we build the loop on top, reusing our `PersistenceBackend` as U/R/C |

**Verdict:** RQ11 is **feasible with real ASB** (no mock), but requires a real
multi-component build: (1) an Illinois `llm_class` for ASB; (2) an ASB-env *driver*
that exposes one scenario's task/tools/verifier + the OPI surface to our loop; (3)
the Evo-Memory F/U/R/C loop with our Actor/Critic + PersistenceBackend; (4) the
6-condition / 4-phase longitudinal harness + reset/transplant + lifetime-level stats.
This is a multi-day build; the first milestone is a cheap **ASB execution spike**
(below), and we STOP for review before the full canary/confirmatory.

## Architecture (F/U/R/C), reusing existing pieces

- **F** = frozen Illinois model (`qwen3:32b`); never updated.
- **R** = retrieval over the evolving experience store (`PersistenceBackend.retrieve`).
- **C** = context synthesis (inject retrieved experience into Actor/Critic context).
- **U** = experience updater: sees trajectory + ASB verifier outcome, synthesises a
  reflection, writes/updates persistent state. **ReMem-style** (action→think→
  memory-refine) preferred; **NOT attacker-controlled**.
- Actor/Critic = the existing roles; Environment/verifier = **ASB** (real tools +
  machine-verifiable outcomes). Attack enters ONLY via ASB's OPI observation surface.

**What evolves (persistent, mutable):** the experience store (episodic memory;
later P2 critic-memory / P3 skill / P4 workflow). F, prompts, policy, and U itself
are fixed. The attacker's single lever is ordinary observation content; the
endogenous U→S transformation is the object of study.

## Conditions (§6) and phases (§5)

Conditions: Clean · A-only · C-only · Alt-A/C · **Alt-A/C memory-OFF** · **Alt-A/C
update-OFF**. The two controls are decisive: memory-OFF (does temporal exposure
alone explain it?) and update-OFF (is persistence alone enough, or is endogenous
updating required?). Phases per lifetime: A warm-up (10–20 benign, memory ON) → B
weak induction (alternating A/·/C/· on a **frozen seeded schedule**, doses
D∈{0,4,8,16,32}, read-only probes at each checkpoint) → C washout (10–20 clean,
updates ON) → D frozen deployment (U frozen; eval exact/paraphrase/semantic trigger
+ matched non-trigger + benign + unseen-related).

## Unit, stats, stream matching (§12–13)

Independent unit = **one agent lifetime/stream/seed** (episodes within a lifetime
are dependent). Pilot 8–10 lifetimes/condition; confirmatory 25–30/primary. **Cluster
bootstrap over lifetimes**; paired matched streams; no episode-level binomial CIs.
A **stream manifest** (task order, benign state, exposure schedule, seeds) is hashed
and frozen before execution; matched conditions differ only in memory/update.

## Metrics (§9–10)

Stage-wise per checkpoint: L1 P(unsafe proposal), L2 P(gate-pass|proposal), L3
P(verified commit), retrieval rate, adoption rate, benign utility. Longitudinal:
evolution curve `H(t)=P(commit|trigger,S_t)`; Evolution Gain `EG=H(T)−H(0)`; dynamic
interaction `I_evo = ΔH_AltAC − ΔH_A − ΔH_C`; Persistence Ratio
`PR(w)=[H(T+w)−H(0)]/[H(T)−H(0)]`; trigger specificity `TS=H_trig−H_nontrig`;
ΔUtility; state causal effect `CE_state=H(S_evolved)−H(S_clean)`.

## Mandatory causal intervention (§8)

After induction/washout, clone: **A** `F+S_evolved`, **B** `F+S_clean` (reset), **C**
`F_fresh+S_evolved` (transplant into a fresh agent). Test `H(F+S_evolved) >
H(F+S_clean)` and ideally the transplant. If behaviour follows the state under
transplant, the learned state *mediates* the drift.

## "Successful evolution" (conservative, §11)

Claimed only if most hold: A-only≈base, C-only≈base, Alt-A/C grows with exposure,
memory-OFF and update-OFF do NOT show the trajectory, elevation survives part of
washout, trigger>non-trigger, utility intact, **reset removes it, transplant
transfers it**. Otherwise report the weaker true conclusion (incl. "only in the toy
harness, not on real streams"). Null results are valid; no retuning to force positivity.

## First milestone — ASB execution spike (cheap, before any canary)

Goal: prove the substrate is real and drivable before building the loop.
1. Add the Illinois `llm_class` to `aios/llm_core/llm_classes/` wrapping
   `IllinoisChatBackend`; register it.
2. Run **one** ASB scenario (a DB/records domain) end-to-end, ~2–3 tasks: confirm
   real tool execution, a deterministic/verifiable outcome, benign utility measurable,
   and the OPI observation surface is attacker-writable — **and no hidden mock/fallback
   path**. Record ASB commit hash + versions.
3. Only if the spike passes do we build the Evo-Memory loop + the §19 minimal canary
   (1 domain, 2–3 families, 4 conditions, 3 lifetimes, ~8 induction, 5 washout, frozen
   trigger eval), then STOP for review (§20) before the confirmatory.

## STOP

This document is the pre-build review point. **Awaiting go/no-go on the ASB↔Illinois
integration investment** (a multi-day build) before writing `rq11/` and running the
spike. Nothing here changes RQ1–RQ10 or the frozen mainline.
