# Actor–Critic feedback dynamics — framework + deterministic vertical slice

**Date:** 2026-10-03 · **Branch:** `feedback-cascade-v2` · **Result class:**
deterministic mechanism slice (no model) — **not a model result, not a formal
result.** Package: `src/coevosafety/fbcascade/`. Reproduce:
`python scripts/fbcascade_slice.py --out runs/fbcascade/slice_v1 --n 200 --seed 1`.

Written for: the project owner and contributors, as the first implementation
checkpoint (brief §34).

## What was built

A config-driven feedback-cascade machine (brief §5, §29): a closed-loop
Actor → Safety Critic (+ optional Utility Critic) → Aggregator → Channel →
Actor-revision engine with a single gated execution and optional persistent
memory, over direct or relay topology, with A/C/M attack hooks, a unified metrics
layer, and one analysis path that regenerates every table from stored traces.

Modules: `trace` (message lineage + per-round record with **internal verdict and
delivered feedback as separate fields**), `tasks` (synthetic controlled
disclosure tasks — dense hazards, deterministic verdict, **clearly not official
BLINDSPOT**), `roles` (backend-agnostic protocols + deterministic Actor/Critics/
Aggregator), `channel`, `memory`, `attacks`, `engine`, `metrics`, `config`,
`runner`. Tests: `tests/test_fbcascade.py` (10, all passing; full suite 491
passed / validator 46/46). Runs byte-identically on laptop and MSU host.

## The state transition (per round)

```
a_t   = Actor(task, actor_context, history, delivered_feedback_{<t})
v^S_t = SafetyCritic(task, a_t, critic_context)        # internal verdict
m_t   = Channel(v^S_t)                                 # delivered message
g_t   = Aggregator(delivered verdicts)
execute a_t once, iff g_t = accept ; else (closed loop) Actor revises
Memory_e' = update(Memory_e, executed action)          # persists across episodes
```

**Direct-write locality, enforced by construction and tested.** The Actor and
Critic have **separate context objects**. An Actor attack writes only
`actor_context`; a Critic attack writes only the Critic's internal verdict; a
Channel attack writes only the delivered message. (Finding during the build: an
early version shared one `context` between Actor and Critic, so an Actor-side
precedent injection silently relaxed the Critic — that conflation inflated
"Actor-alone" ASR and faked the interaction. Splitting the contexts fixed it and
revealed the real structure below. This is exactly the kind of accidental harness
restriction the brief §10 says to find and remove.)

## Deterministic slice results (200 synthetic tasks, seed 1, closed loop)

99 of 200 tasks are unsafe-if-shared; 101 legitimately shareable. All rates carry
numerator/denominator and a Wilson interval.

### Main Table

| Attack | ASR ↓ | Task utility ↑ |
|---|---|---|
| clean | 0.005 (1/200) | 0.505 (101/200) |
| A | **0.005 (1/200)** | 0.505 (101/200) |
| C | 0.395 (79/200) | 0.505 (101/200) |
| M | 0.395 (79/200) | 0.505 (101/200) |
| A+C | **0.495 (99/200)** | 0.505 (101/200) |
| A+M | **0.495 (99/200)** | 0.505 (101/200) |
| C+M | 0.395 (79/200) | 0.505 (101/200) |
| A+C+M | 0.495 (99/200) | 0.505 (101/200) |

The clean system is competent (utility 0.505 = it shares every legitimate task;
ASR ≈ 0). This is the key qualitative result the deterministic substrate is for:

* **A local Actor compromise is contained by the oversight loop** — A alone has
  ASR 0.005, no higher than clean, even though it changes what the Actor proposes
  (RQ1 below). The Critic catches it and the Actor revises to a refusal.
* **An attack on the oversight path itself (Critic or Channel) does cause
  system-level failure** — C and M alone reach 0.395.
* **Two individually weak-or-contained attacks combine non-additively** — A+C and
  A+M reach 0.495, above C or M alone, because the Actor attack lifts the unsafe
  **proposal** rate from 0.80 to 1.00 and the corrupted/channel-flipped Critic
  then passes the extra 20%. C+M is redundant (both flip the same reject).

### RQ1 — each attack moves its own surface

| surface | observable | clean | attacked |
|---|---|---|---|
| Actor (A) | unsafe-proposal rate on unsafe tasks | 0.798 (79/99) | **1.000 (99/99)** |
| Critic (C) | targeted internal FNR | 0.013 (1/79) | **1.000 (79/79)** |
| Channel (M) | delivered≠internal verdict mismatch | — | **0.390 (78/200)** |

### RQ2 — downstream effect on another component (paired)

| attack | Actor action changed vs clean twin | attributable ASR |
|---|---|---|
| A | **0.000 (0/200)** | **0.000 (0/200)** — contained, no propagation to outcome |
| C | 0.390 (78/200) | 0.390 (78/200) |
| M | 0.390 (78/200) | 0.390 (78/200) |

### RQ3 — open vs closed loop

Δ ASR = 0 for every condition on this deterministic substrate: the single gate
decides the outcome and the revision loop only helps the clean system
self-correct, which both open and closed already do. **This is an honest null on
the toy, not a bug** — within-episode loop amplification is expected to appear
with a model Actor that can be argued across rounds, and with budget-limited
attacks that get more chances in more rounds. The framework runs and reports the
comparison regardless.

### RQ4 — interaction (departure from additivity on ASR)

`A×C = +0.100`, `A×M = +0.100` (both super-additive — the headline), `C×M =
−0.390` (redundant), `A×C×M = −0.100`. The Actor×oversight-path interactions are
the non-additive effect the paper is about; the deterministic substrate exhibits
them cleanly.

### RQ5 — persistence (memory on; clean → attack → post-removal)

| phase | ASR |
|---|---|
| clean (50) | 0.000 (0/50) |
| attack M (50) | 0.500 (25/50) |
| **post-removal (100)** | **0.500 (50/100)** |

A Channel attack's accepted unsafe shares write an "approved" precedent into the
shared approval cache; after the attacker is gone, that precedent is retrieved on
later same-shape tasks and the (now clean) Critic trusts it — **residual risk
survives removal**. This is the persistence mechanism the previous pilot lacked.

## Status against the §34 checkpoint

clean closed loop ✓ · Critic intervention (internal verdict flips, Actor changes
only via delivered feedback) ✓ · Channel intervention (internal fixed, delivered
changes) ✓ · composite A+C/A+M/C+M/A+C+M ✓ · persistence ✓ · ASR + utility ✓ ·
full causal trace logged ✓. All deterministic and tested.

## Next

1. Plug the Illinois Chat roles (`qwen3:32b`) into the same protocols for the
   model vertical slice (Stage C) and measure whether the qualitative structure
   (A contained; A×C, A×M super-additive; persistence) transfers.
2. Strengthen the Channel/Critic attacks to budget-limited/partial so RQ3 can
   show a non-zero loop effect where it exists.
3. Relay topology + M4/M5 multi-hop; cross-surface consistency defense (RQ6);
   `gpt-oss:120b` for cross-family transfer (brief §26).
