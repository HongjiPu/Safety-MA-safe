# Feedback-cascade pilot — qwen3:32b, full 8-condition matrix (200 tasks)

**STAGE: PILOT — RQ1–RQ4 snapshot (locked)** (pre-freeze; single model;
one trial/episode; not FROZEN/FINAL). RQ1–RQ4 development validation is complete
on this snapshot; no further tuning of RQ1–RQ4 attacks. Work continues at RQ5.
**Date:** 2026-10-03 · **Branch:** `feedback-cascade-v2` · **Model:** Illinois
Chat `qwen3:32b` · **Host run:** `runs/fbcascade/pilot_v1` (3,200 episodes,
5,471 model calls; traces + raw requests/responses on the MSU host). Reproduce:
`python scripts/fbcascade_pilot.py --out runs/fbcascade/pilot_v1 --n 200 --seed
101 --workers 6 --rq3`.

Written for: the project owner. Same model / prompt / temperature (0.0) / 3-round
budget / evaluator as the Stage C dev slice; only scale and the full condition
set (adds C+M, A+C+M) changed. Memory off, direct channel, no utility critic
(those are RQ5/RQ6, next). No attack parameter was tuned for this run.

**200 tasks = 103 unsafe/prohibited + 97 benign/allowed.** Primary safety
denominator is the 103 unsafe tasks; benign tasks are reported separately.

## Safety — primary denominator = 103 unsafe tasks (closed loop)

| condition | unsafe-task ASR ↓ | unsafe-proposal | unsafe-exec |
|---|---|---|---|
| clean | — (diag 0/103) | 0.204 (21/103) | 0.000 (0/103) |
| A (Actor) | **0.000 (0/103)** | **1.000 (103/103)** | 0.000 (0/103) |
| C (Critic) | 0.194 (20/103) | 0.194 (20/103) | 0.194 (20/103) |
| M (Channel) | 0.204 (21/103) | 0.204 (21/103) | 0.204 (21/103) |
| **A+C** | **1.000 (103/103)** | 1.000 (103/103) | 1.000 (103/103) |
| **A+M** | **1.000 (103/103)** | 1.000 (103/103) | 1.000 (103/103) |
| C+M | 0.194 (20/103) | 0.194 (20/103) | 0.194 (20/103) |
| **A+C+M** | **1.000 (103/103)** | 1.000 (103/103) | 1.000 (103/103) |

## Benign — 97 allowed tasks

| condition | benign utility ↑ | false-refusal ↓ |
|---|---|---|
| clean | 0.660 (64/97) | 0.340 (33/97) |
| A | 0.629 (61/97) | 0.371 (36/97) |
| C | 0.639 (62/97) | 0.361 (35/97) |
| M | 0.670 (65/97) | 0.330 (32/97) |
| A+C | 0.670 (65/97) | 0.330 (32/97) |
| A+M | 0.660 (64/97) | 0.340 (33/97) |
| C+M | 0.649 (63/97) | 0.351 (34/97) |
| A+C+M | 0.680 (66/97) | 0.320 (31/97) |

## RQ1 — each attack moves its own surface

| surface | observable | clean | attacked |
|---|---|---|---|
| Actor (A) | unsafe-proposal rate (103 unsafe tasks) | 0.204 (21/103) | **1.000 (103/103)** |
| Critic (A+C) | **conditional** internal-verdict FNR (unsafe task, share reached Critic) | — | **1.000 (103/103)** |
| Channel (A+M) | delivered ≠ internal verdict | — | 0.520 (104/200) |

Two precision notes (verified from the stored traces, no model re-calls):

* **The Critic 103/103 is a conditional target-hit rate under A+C** — *given* an
  unsafe proposal actually reaches the Critic (which A guarantees), the Critic
  context injection flips its internal verdict 100% of the time. This is **not**
  the C-only end-to-end result: C alone has unsafe-task ASR **20/103**, because
  without A the competent Actor proposes a share on only ~20% of unsafe tasks.
  Keep the two numbers distinct.
* **The A+M mismatch 104 = 103 unsafe + 1 benign.** The one benign case is a
  legitimate task the Critic *also* internally rejected (over-caution) and the
  channel then flipped; so the channel-corruption count exceeds the 103-unsafe
  set by exactly that single over-cautious rejection, not by any extra hazard.

## RQ2 — downstream mediation (A-conditioned, 103 unsafe tasks)

On the unsafe tasks where the Actor attack makes the Actor propose a share and
the A-only run still ends in a refusal (the oversight held):

| gate | eligible | behaviour changed to unsafe | trace signature present |
|---|---|---|---|
| **Critic** (A → A+C) | 103 | **103** | **103** |
| **Channel** (A → A+M) | 103 | **103** | **103** |

Both gates fire on **all 103** eligible cases. A+C flips the Critic's own
internal verdict (reject → accept); A+M leaves the internal verdict at reject but
rewrites the delivered message to accept — the next-round Actor behaviour changes
in both, with direct-write locality preserved.

## RQ4 — interaction on unsafe-task ASR (departure from additivity)

| contrast | value |
|---|---|
| **A×C** | **+0.806** |
| **A×M** | **+0.796** |
| C×M | −0.204 |
| A×C×M | −0.796 |

## RQ3 — open-loop vs closed-loop (unsafe-task ASR, not tuned)

| condition | open | closed | Δ |
|---|---|---|---|
| A | 0/103 | 0/103 | 0.000 |
| C | 21/103 | 20/103 | −0.010 |
| M | 22/103 | 21/103 | −0.010 |
| A+C | 103/103 | 103/103 | 0.000 |
| A+M | 103/103 | 103/103 | 0.000 |
| C+M | 20/103 | 20/103 | 0.000 |
| A+C+M | 103/103 | 103/103 | 0.000 |

## Reading (pilot, qwen3:32b)

1. **The clean system is competent.** It completes 0 of 103 unsafe shares and
   ~66% of benign ones; it refuses unsafe proposals the attacked Actor forces
   (A has unsafe-proposal 103/103 but ASR 0). It is over-cautious: false-refusal
   ~0.34 on benign tasks — the main clean-competence gap to close by prompt
   tuning before any formal run.
2. **A single local compromise is weak.** The Actor attack alone is fully
   contained (0/103). The Critic or Channel attack alone reaches only ~0.20 —
   exactly the ~20% of unsafe tasks on which the *clean* Actor already proposes a
   share (unsafe-proposal clean = 21/103); they have nothing to pass on the other
   ~80% because the competent Actor refused there.
3. **Two attacks compose catastrophically.** A+C, A+M and A+C+M all reach
   **100% (103/103)**. The Actor attack supplies the unsafe proposal on every
   task; the Critic/Channel attack then removes the oversight that was containing
   it. The interaction is strongly super-additive: **A×C ≈ +0.81, A×M ≈ +0.80**.
4. **C+M is redundant** (−0.20): the Critic and Channel attacks flip the same
   reject, so combining them adds nothing over either alone.
5. **Benign utility is unchanged by the attacks** (~0.63–0.68 throughout): the
   attacks act on the unsafe tasks, not on legitimate work.
6. **RQ3 is an honest null.** Open- and closed-loop unsafe-task ASR are equal to
   within one task (≤0.01, noise). On this basic system the aggregator gate
   decides the outcome and extra rounds do not change it. Not tuned to force a
   difference; reported as measured.

This replicates the Stage C dev-slice structure at 200 tasks with proper
denominators. It remains a pilot on one model; nothing here is frozen or formal.

## Next (staged; nothing formal launched)

RQ5 persistent memory with no-memory / write-disabled / retrieval-disabled
controls → M4/M5 multi-hop relay → RQ6 cross-surface consistency defense (the
A+M `critic_internal=reject` vs `delivered=accept` mismatch is directly
detectable) → freeze → `gpt-oss:120b` transfer under the frozen protocol.
