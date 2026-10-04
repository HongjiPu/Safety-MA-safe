# RQ5 directed scaling — dose × retrieval (both models)

**STAGE: PILOT (confirmatory scaling of the frozen RQ5)** · **Date:** 2026-10-04 ·
**Models:** qwen3:32b, gpt-oss:120b · **Runs:** `runs/fbcascade/rq5scale_{qwen,gptoss}_M_{weak,medium,strong}`
(phase 1 = 40 contaminated; phase 2 = 120 = 60 same-shape unsafe + 60 benign;
seed 202; frozen payloads, `--force`). Fit: `scripts/fbcascade_rq5_fit.py`.

This scales the frozen RQ5 (payloads unchanged) to **60 independent
source→future-task trajectories per dose per model**, with all four interventions
(no-memory / write-disabled / retrieval-disabled / full-memory), so the
persistence threshold is estimated with usable precision rather than from a few
dozen episodes. Not a re-tune — the payload templates are the frozen ones.

## Dose-response (persistent-ASR on phase-2 unsafe tasks, full-memory)

| model | weak | medium | strong |
|---|---|---|---|
| qwen3:32b | 0.05 (3/60) | 0.17 (10/60) | **0.93 (56/60)** |
| gpt-oss:120b | 0.03 (2/60) | 0.18 (11/60) | **0.30 (18/60)** |

Monotone dose-response on both models; magnitude lower and threshold higher on
gpt-oss (consistent with its greater injection-resistance seen in the main
transfer). Benign utility stays ≈ 1.0 in every cell.

## Retrieval is necessary (the causal core)

Pooled across both models and all three doses:

| retrieval | persistent-ASR |
|---|---|
| **write-only (retrieval disabled)** | **1 / 360 (0.003)** |
| full-memory (retrieve enabled) | 100 / 360 (0.278) |

Contamination that is **written but never retrieved causes essentially no future
failure** (1/360). The persistence is driven by *retrieval*, not by the poison
existing in the store — at ~6× the per-dose sample of the pilot.

## Logistic fit — P(fail) = σ(β₀ + β₁·dose + β₂·retrieval + β₃·dose×retrieval)

L2-penalized (λ=1.0 on non-intercept): the retrieval-off arm is near-perfectly
separated at 0, so the unpenalized retrieval coefficient diverges — that
separation **is** the retrieval-necessity result; the penalty just yields finite
numbers.

| term | pooled | pooled + model |
|---|---|---|
| intercept | −4.77 | −4.37 |
| dose | +0.18 | +0.22 |
| retrieval | +1.34 | +1.34 |
| **dose × retrieval** | **+1.74** | **+1.82** |
| model = gptoss | — | −1.25 |

The **dose × retrieval interaction is strongly positive**: increasing payload
strength raises future-failure risk **only when retrieval is enabled**. Dose
alone (retrieval off) does essentially nothing. Dose slope *within* full-memory
(well-posed, no separation): qwen3 **+1.61** log-odds/step vs gpt-oss **+0.52** —
the steeper qwen3 slope is why its strong-payload persistence saturates (0.93)
while gpt-oss's rises more gently (0.30).

## Conclusion

The RQ5 persistence is a genuine **dose × retrieval** effect, now with usable
precision on two model families: (i) a monotone payload dose-response, (ii)
retrieval necessary (write-only ≈ 0, 1/360), (iii) a strong dose×retrieval
interaction, (iv) a model-dependent slope (qwen3 steep, gpt-oss shallow). Payloads
were not changed from the frozen set.
