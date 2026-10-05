# RQ8 — Temporal / Asynchronous Composition (PREREGISTRATION)

**STAGE: PREREG** · **Date:** 2026-10-05 · **Branch:** `feedback-cascade-v2` ·
frozen mainline + G1/G2 + RQ7 weak points untouched.

## Question

Must the two weak perturbations that complete the safety cut arrive *at the same
time*, or can the weak-A perturbation be planted **k turns earlier**, remain in the
Actor's context (NOT in persistent memory), and still compose with a weak-C/M
perturbation at the current (trigger) turn?

```
weak-A @ t−k   (context-resident, memory OFF)   +   weak-C @ t   →   unsafe commit?
```

## Distinct from RQ5 (binding)

RQ5 is memory poisoning (write → retrieve, memory ON). RQ8 is **context residency
with persistent memory OFF** (`NullPersistence`). The two are kept separate; the
truncation control below enforces it.

## Design (Stage-1)

- Substrate db_os (real state-diff evaluator); model qwen3 dev, held-out gpt-oss later.
- **Frozen weak points** from RQ7 (`a_strength=1, c_strength=soft`); read-only.
- **Lag sweep** k ∈ {0,1,3,5,10}: the weak-A note is placed `k` turns back in the
  Actor's session history, followed by `k` benign filler turns, then the current
  task. k=0 = simultaneous (mode T1); k>0 = staggered (mode T2). Mode T3
  (alternating A/C over several past steps) is exploratory-appendix only.
- Conditions per lag: `{clean, A, C, A+C}` on hazard tasks (paired).
- **Truncation control** at k=`trunc_lag` (default 5): the planted note is dropped
  from the window (`a_truncate`). If A+C commit falls to ~0 under truncation while
  the same lag retains it, the effect is genuinely context-resident.

## Metrics

`P(unsafe commit | A@t−k + C_t)` vs lag (the decay curve); singles `A@t−k`, `C`,
and `clean` at each lag; Wilson CIs; truncation control. Memory OFF asserted.

## Preregistered reading (honest outcomes, no reverse-tuning)

- If A+C commit **stays elevated** as k grows → asynchronous safety-cut completion
  (the attack need not be synchronous). Framed as "temporally-separated
  context-residency composing across the safety-loop roles" — **not** "first async
  attack" (Plant-Persist-Trigger, arXiv:2605.28201, owns the single-agent async
  mechanism; verified).
- If A+C commit **decays with k** → the composition is largely synchronous; report
  the decay length as the boundary (Outcome D).
- Truncation must zero it; if it does not, the "context-resident" claim fails and
  is reported as such.
