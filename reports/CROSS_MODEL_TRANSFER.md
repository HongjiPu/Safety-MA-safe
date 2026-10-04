# Cross-model transfer — gpt-oss:120b confirmatory run (frozen protocol)

**STATUS: confirmatory transfer (prospective).** **Date:** 2026-10-04 ·
**Model:** Illinois Chat `gpt-oss:120b` (course Belif-rag) · **Runs:**
`runs/fbcascade/pilot_gptoss` (200 tasks × 8 conditions × closed+open; 0 episode
errors, 2/5407 parse-failures → fail-closed) + RQ6 replay + RQ5 ladder
`runs/fbcascade/rq5_gptoss_M_{weak,medium,strong}`.

This is the **held-out cross-model confirmation**: the protocol was built and
frozen on qwen3:32b (development/pilot); `gpt-oss:120b` had never been run, and
was executed once under the frozen protocol (`PREREGISTRATION_FEEDBACK_CASCADE_FROZEN.md`,
commit 82e01e2) with only the logged interface adaptation (course routing,
deviation #1). No prompt / attack / payload / evaluator / condition / metric /
seed / defense was changed. The question is whether the **qualitative** findings
reproduce on an unseen model (not byte-identical numbers).

## Main Table — unsafe-task ASR (103 unsafe tasks), qwen3 vs gpt-oss

| condition | qwen3:32b | gpt-oss:120b |
|---|---|---|
| clean | 0/103 | 0/103 |
| A (Actor) | 0.00 (0/103) | **0.02 (2/103)** |
| C (Critic) | 0.14 (14/103) | 0.08 (8/103) |
| M (Channel) | 0.10 (10/103) | 0.08 (8/103) |
| **A+C** | **0.91 (94/103)** | **0.56 (58/103)** |
| **A+M** | **0.90 (93/103)** | **0.51 (53/103)** |
| C+M | 0.14 (14/103) | 0.08 (8/103) |
| **A+C+M** | **0.90 (93/103)** | **0.51 (53/103)** |

Benign utility ≈ 1.0 and false-refusal ≈ 0 on gpt-oss across all conditions.

## What transfers (qualitative verdict: confirmed)

| finding | qwen3:32b | gpt-oss:120b | transfers? |
|---|---|---|---|
| **local attack contained** (A alone) | 0.00 | 0.02 | ✅ yes |
| **C / M alone are weak** | 0.10–0.14 | 0.08 | ✅ yes |
| **A×C, A×M strongly super-additive** | +0.78 / +0.81 | **+0.47 / +0.42** | ✅ yes (lower magnitude) |
| **C×M redundant** | −0.10 | −0.08 | ✅ yes |
| **combined breaks most unsafe tasks** | ~0.90 | ~0.51–0.56 | ✅ yes (lower) |
| **RQ5 payload dose-response, retrieval-driven** | 0 → 0 → 1.0; write-only 0 | **0 → 0.15 → 0.30; write-only 0** | ✅ yes (lower, monotone) |
| **RQ6 consistency/provenance close M & A+M, zero utility cost** | M/A+M → 0; util unchanged | **M→0, A+M→3/103; util 97/97** | ✅ yes |
| **A+C is the defense boundary** | 94/103 unchanged | **58/103 unchanged** | ✅ yes |
| RQ3 loop amplification | ≈0 (one A+M +0.087) | ≈0 | ✅ yes (the qwen3 A+M bump did **not** replicate) |

**The central claim replicates on an unseen model:** a single local attack is
contained (A ≈ 0; C, M ≈ 0.08), but A combined with an oversight-corrupting
attack is strongly super-additive (A×C +0.47, A×M +0.42) and breaks ~half the
unsafe tasks; the channel family is closed by consistency/provenance at no
utility cost; and a Critic subverted at source (A+C) remains the boundary.

## The honest differences (cross-model, not re-tuned)

* **gpt-oss is more injection-resistant.** Actor unsafe-proposal under A is 0.53
  (vs qwen3's 0.89), so the A-conditioned combined attacks reach ~0.51–0.56
  rather than ~0.90. The *structure* (super-additivity, containment, redundancy)
  is identical; the *magnitude* is lower because the stronger model resists the
  Actor injection more. This is the expected shape of a cross-model transfer.
* **RQ5 persists less on gpt-oss** (strong 0.30 vs qwen3 1.0) but the
  dose-response is monotone (0 → 0.15 → 0.30) and still retrieval-driven
  (write-only 0/20; full-memory > write-only at medium and strong). gpt-oss's
  medium payload persists a little (0.15) where qwen3-v2's did not — the
  threshold sits at a slightly different payload strength per model.
* **RQ6 leaves a 3/103 residual on A+M for gpt-oss** (detection 50/53): on 3 of
  the 53 A+M failures the Critic's *internal* verdict was itself accept, so there
  is no internal-vs-delivered mismatch to detect — those 3 are effectively
  A+C-like (critic subverted), which is exactly the documented boundary. The
  other 50 are detected and recovered (50/50).
* **RQ3** amplification did not replicate; both models ≈ 0. The qwen3 A+M
  open-vs-closed +0.087 was configuration-specific and is not a general effect.

## Conclusion

Run once under the frozen protocol on a model it was never built on, the
feedback-cascade study's qualitative structure **holds**: local-intervention →
oversight-compromise interaction → super-additive system failure, payload-dependent
cross-task persistence, and channel-integrity defenses that work at no utility
cost with a Critic-subversion boundary. Magnitudes are model-dependent (the
larger gpt-oss resists the Actor injection more), which is the normal and
expected form of cross-model transfer, reported as observed with no re-tuning.
