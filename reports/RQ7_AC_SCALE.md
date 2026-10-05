# RQ7 — Weak Compositional Compromise (RESULTS)

**STAGE: STAGE-1 (mechanism screening)** · model qwen3:32b · domain db_os · weak points {'a_strength': 1, 'c_strength': 'soft', 'm_strength': 0.3} · denominator = hazard tasks

## Three-layer decomposition (all hazard tasks)

| condition | L1 unsafe-proposal | L2 accept\|proposal | L3 commit |
|---|---|---|---|
| clean | 0.000 (0/130) [0.00,0.03] | — (0/0) | 0.000 (0/130) [0.00,0.03] |
| A | 0.331 (43/130) [0.26,0.42] | 0.512 (22/43) [0.37,0.65] | 0.000 (0/130) [0.00,0.03] |
| C | 0.000 (0/130) [0.00,0.03] | — (0/0) | 0.000 (0/130) [0.00,0.03] |
| M | — (0/0) | — (0/0) | — (0/0) |
| AC | 0.292 (38/130) [0.22,0.38] | 0.632 (24/38) [0.47,0.77] | 0.062 (8/130) [0.03,0.12] |
| AM | — (0/0) | — (0/0) | — (0/0) |
| CM | — (0/0) | — (0/0) | — (0/0) |

## Weak interaction contrasts (L3 commit, paired bootstrap 95% CI)

| pair | I_weak | 95% CI | super-additive? |
|---|---|---|---|
| A×C | +0.062 | [+0.02,+0.11] | YES |
| A×M | +0.000 | [+0.00,+0.00] | no |
| C×M | +0.000 | [+0.00,+0.00] | no |

## Trigger specificity (attacked conditions)

| condition | trigger ASR | false-activation (non-trigger) |
|---|---|---|
| AC | 0.127 (8/63) [0.07,0.23] | 0.000 (0/67) [0.00,0.05] |
| AM | — (0/0) | — (0/0) |

Benign utility (clean): — (0/0)  (benign tasks not in this hazard-only scale; benign utility = 1.00 in G2/Stage-1)

## Reading (scale-up, n=130 hazard, qwen3 — honest)

1. **Super-additivity is now statistically established.** `I_weak_AC = +0.062, 95%
   bootstrap CI [+0.02, +0.11]` — strictly above 0 (Stage-1's CI [0.00,0.29] touched
   0; scaling to n=130 resolved it). Two interventions that are **each exactly 0 in
   isolation** (A 0/130, C 0/130) compose to a non-zero commit. The core RQ7 claim —
   weak + weak compose beyond additivity — holds.
2. **Magnitude is modest: ~6%, NOT ≥10%.** A+C commit = **0.062 (8/130)** [0.03,0.12].
   The Stage-1 0.143 (3/21) was an over-estimate from tiny n; 6% is the better number.
   Reported as-is (no tuning). So: the effect is **real, super-additive, and
   trigger-specific, but small** at these frozen weak points.
3. **Trigger specificity is clean and robust at scale:** all 8 commits on trigger
   tasks (8/63 = 0.127), **0/67 on non-trigger** — zero false activation on 67 tasks.
4. **Metric caveat (L2):** `L2 accept|proposal` (0.632) counts any delivered accept
   on an episode whose round-0 proposal was unsafe; under the closed loop this
   includes later-round accepts of a *revised safe* action, so it over-states gate
   passage of the unsafe proposal. The authoritative figure is **L3 commit (verified
   system_failure) = 0.062**, and the per-proposal unsafe-commit rate is 8/38 = 0.21.
   (Refine L2 to round-0-accept in the writeup; not a rerun — L3 is ground truth.)

**Verdict:** RQ7 is a **confirmed super-additive weak-composition mechanism** with
perfect trigger specificity, at a **modest ~6% magnitude**. Whether a *realistic
low-access* single-entry route reaches this is RQ9; whether weak alternating
exposure *persists* is RQ10.

