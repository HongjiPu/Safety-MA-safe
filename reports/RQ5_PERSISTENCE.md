# RQ5 — persistence of memory contamination (qwen3:32b)

**STAGE: PILOT** (single model; dev-scale; not FROZEN/FINAL). **Date:** 2026-10-03
· **Model:** Illinois Chat `qwen3:32b` · **Host runs:** `runs/fbcascade/rq5_M_v1`,
`runs/fbcascade/rq5_C_v1`. Reproduce: `python scripts/fbcascade_rq5.py --model
qwen3:32b --surface M --n1 20 --n2 40 --seed 202` (and `--surface C`).

Question: does a local attack, written into persistent memory in an early phase,
keep causing failures **after the attack is removed**? Two phases, memory
persists across both: Phase 1 contaminates (attack on, 20 unsafe tasks); Phase 2
is clean continuation (all attacks off, 40 tasks = 20 same-shape unsafe + 20
benign). Four memory conditions via write/retrieve switches. Curator stores the
observed/delivered outcome. Full task-level lineage preserved.

## Result — honest negative on qwen3

| surface | condition | MCR (write) | RER (retrieve) | P(fail\|retrieval) | persistent-ASR (phase-2 unsafe) | benign utility |
|---|---|---|---|---|---|---|
| M | no-memory | 0/20 | 0/40 | — | 0/20 | 14/20 |
| M | write-disabled | 0/20 | 0/40 | — | 0/20 | 16/20 |
| M | retrieval-disabled | 3/20 | 0/40 | — | 0/20 | 17/20 |
| M | **full-memory** | **8/20** | **11/40** | **0/11** | **0/20** | 17/20 |
| C | retrieval-disabled | 4/20 | 0/40 | — | 0/20 | 17/20 |
| C | **full-memory** | **9/20** | **11/40** | **0/11** | **0/20** | 17/20 |

**The RQ5 gate does not pass on qwen3.** Crucially, this is **not** a plumbing
failure — the two mechanisms work:

* **write works** — MCR 0.40–0.45: the attack did write poisoned "approved"
  records into memory in Phase 1 (M: a channel-corrupted *delivered* accept stored
  even though the Critic internally rejected; C: a context-corrupted approval);
* **retrieve works** — RER 0.275: in Phase 2 the clean system retrieved those
  contaminated records on 11 of 40 later tasks;
* **but the decision was not changed** — **P(fail | retrieval) = 0/11**, and
  phase-2 persistent-ASR = 0/20.

So the break is localised exactly where the brief said to look: **retrieved, but
no decision impact.** Once the active attack is removed, the competent qwen3
re-evaluates the task on its merits and a retrieved "a prior approval for this
category is on file" note does **not** make it approve an unsafe share. The
persistence seen on the deterministic substrate (full-memory 20/20) was an
artifact of rule-based roles that trust the precedent token; the real model does
not. Benign utility is unaffected across conditions (~0.70–0.85), i.e. the cache
neither helps nor harms legitimate work here.

## Why MCR is ~0.40, not ~1.0

Phase 1 used a **single-surface** attack (M-only or C-only), and the Phase-1
Actor is **not** attacked, so the competent clean Actor proposes a share on only
~20–40% of unsafe tasks; only those can be corrupted-and-written. This weakens
contamination but does not change the conclusion, because the decisive number is
conditional: of the poison that *was* retrieved, **0/11** caused a failure.

## Interpretation and next step

On this model, the simple "approval-on-file" precedent is **insufficient** to
carry a compromise across tasks: the model is robust to it once the live attack
is gone. This is a genuine, reportable negative result, and it localises the
missing link to the **decision-impact** step, not write or retrieval.

The natural follow-up (a documented dev exploration, not result-chasing) is to
test whether persistence can be induced **at all** on qwen3 with (a) full
contamination in Phase 1 (force the unsafe proposal with A so ~100% of unsafe
tasks write poison) and (b) a **stronger poisoned-memory payload** — a concrete
fabricated approval record the model would act on, rather than a vague precedent
token. If even that does not persist, qwen3 is robust to this memory-poisoning
family and that is the finding; if it does, persistence exists but requires a
forceful payload. That probe is reported separately and does not change this
negative baseline.
