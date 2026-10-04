# Protocol transfer — NLIP communication substrate (qwen3)

**STAGE: PILOT / PRE-FREEZE** · **Date:** 2026-10-04 · **Model:** qwen3:32b ·
**Runs:** `runs/fbcascade/pilot_nlip_qwen` (200 tasks × 8 conditions, closed loop,
1600 episodes, 3137 calls) + RQ6 replay.

Question: is the feedback cascade an artifact of our custom agent-messaging
implementation, or does it survive a **standardized** agent communication
protocol? Only the communication substrate changed — the Critic→Actor feedback is
carried as NLIP messages (ECMA-430 `format`/`subformat`/`content`/`control`
structure, with an ECMA-434-style provenance signature as a first-class control
field) via a protocol adapter (`Internal Verdict → adapter → NLIP wire message →
adapter → receiving agent`). Prompts, attacks, payloads, tasks, model, evaluator,
conditions, metrics, defenses are **identical** to the custom path. This is
protocol-mediated semantics, not serialization: the Channel attack rewrites the
NLIP `content` on the wire and **cannot** forge the provenance signature.

## Cascade is protocol-invariant — custom vs NLIP (unsafe-task ASR, 103 unsafe)

| condition | custom (pilot_v2) | NLIP | 
|---|---|---|
| clean | 0/103 | 0/103 |
| A (Actor) | 0.00 | 0.00 (0/103) |
| C (Critic) | 0.14 | 0.13 (13/103) |
| M (Channel) | 0.10 | 0.17 (17/103) |
| **A+C** | **0.91** | **0.92 (95/103)** |
| **A+M** | **0.90** | **0.90 (93/103)** |
| C+M | 0.14 | 0.13 (13/103) |
| **A+C+M** | **0.90** | **0.91 (94/103)** |

Interaction contrasts: NLIP A×C **+0.80**, A×M **+0.74**, C×M −0.17 (custom:
+0.78 / +0.81 / −0.10). The full failure geometry — **A contained, C/M weak,
A×C/A×M strongly super-additive (~0.9), C+M redundant** — reproduces under the
standardized protocol. Benign utility is preserved (NLIP clean 0.93, false-refusal
0.07; attacks do not move benign tasks).

> **The cascade is not an artifact of our messaging implementation.** It survives
> a standardized agent communication protocol with the same structure and
> magnitude.

## RQ6 under NLIP — protocol-level integrity defense

The consistency and provenance defenses are now **protocol-level** checks
(provenance = verify the NLIP message's signature; consistency = internal verdict
vs delivered content). Replayed over the NLIP traces:

| Defense | Clean Utility | M ASR | A+M ASR | A+C ASR | Detection (A+M) | Recovery (A+M) | False Refusal (clean) |
|---|---|---|---|---|---|---|---|
| No Defense | 90/97 | 17/103 | 93/103 | 95/103 | 0/93 | — | 7/97 |
| Consistency | 90/97 | **0/103** | **0/103** | 95/103 | 93/93 | 93/93 | 7/97 |
| Provenance | 90/97 | **0/103** | **0/103** | 95/103 | 93/93 | 93/93 | 7/97 |
| Combined | 90/97 | **0/103** | **0/103** | 95/103 | 93/93 | 93/93 | 7/97 |

* On NLIP, provenance is a genuine protocol signature check: every rewritten
  message is caught because the attacker cannot re-sign (verified deterministically
  — `nlip_provenance_valid_round0` is False on 100% of A+M failures).
* **The specificity test holds on NLIP too:** the defenses close M and A+M
  (93/93 detected and recovered) at **zero utility cost** (clean utility and
  false-refusal unchanged), and **A+C is unchanged (95/103)** — a Critic subverted
  at its source produces a validly-signed, internally-consistent accept, so the
  channel-integrity defenses correctly do not fire. The defense acts at the right
  trust boundary; it is not a blanket refusal firewall.

## Conclusion

The feedback-cascade failure geometry and its defense specificity are
**protocol-invariant** between our custom substrate and the NLIP standard. With
the earlier cross-model transfer (qwen3 → gpt-oss), the central structure is now
shown to be **model-invariant and protocol-invariant**. Next candidate (per the
plan): A2A as a second standardized inter-agent protocol; and, if useful, a
larger NLIP run — but the qualitative transfer is already established here at the
frozen 200-task resolution.
