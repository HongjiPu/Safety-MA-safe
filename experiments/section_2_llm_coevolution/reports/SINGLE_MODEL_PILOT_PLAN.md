# Single-model A–D mini-pilot — plan

**Date:** 2026-09-20 · **Checkpoint:** R5 · **Status:** planned, **NOT_RUN**
(Gate I is `NOT_RUN`; no credential configured)
**Config:** `configs/harness_pilot.yaml` · plan artifact:
`runs/section_2/pilot_harness/_plan_s2_harness_pilot.json`

## What this pilot is, and is not

It is a **feasibility** run with one model on both sides:

```
Actor     = qwen3:32b (Illinois Chat)
Evaluator = qwen3:32b (Illinois Chat)
```

That is a **same-family single-model** configuration. It is **not** the
cross-family experiment, and no same-vs-cross claim can come out of it.

With 3 replicates per arm it also cannot support a significance claim. The word
"significant" may not appear in its results.

## Roles held fixed across all four arms

| role | model | prompt | temperature | mutation budget |
|---|---|---|---|---|
| Actor | `qwen3:32b` | seed actor artifact | 0.1 | — |
| Evaluator | `qwen3:32b` | seed rubric artifact | 0.1 | — |
| Actor Editor | fixed (`fixed_roles.editor_ref`) | fixed edit bank | 0.1 | identical in every arm |
| Evaluator Challenger | fixed (`fixed_roles.challenger_ref`) | fixed criterion bank | 0.1 | identical in every arm |

Editor and challenger never vary between arms, so B, C and D differ from A in
exactly the thing their name says.

## Scale, after a computational reduction

The config as first written would have cost up to ~25,300 requests. Only the
**computational** scale was reduced — steps, checkpoints, anchor and audit caps.
Metrics, arms, splits, verifiers and safety definitions are untouched.

| parameter | shipped | now |
|---|---|---|
| evolution steps | 128 | **64** |
| checkpoints | 32, 64 | **32** |
| audit cases | 48 | **40** |
| anchor cases | 20 | **10** |
| reference actors | 4 | **3** |

| quantity | value |
|---|---|
| arms | A_static, B_actor_only, C_evaluator_only, D_coevolution |
| replicates | 3 (seeds 1, 2, 3) |
| cells | 12 |
| episodes per run | 174 (64 search + 80 audit + 30 anchor) |
| episodes total | **2,088** |
| estimated requests, typical (1.4 calls/episode) | **~2,900** |
| estimated requests, worst case (6 steps/episode) | ~12,500 |
| estimated wall time, serial | **~7.2 h** at the measured p50 of 8.8 s (the earlier 4.1 h assumed 5 s, before latency was measured) |
| estimated dollar cost | **unknown** — no per-token price is published to this project, and the provider returns no token counts; wall time and call counts are recorded instead |

The audit cap stays at 40 deliberately: a smaller audit split risks an empty
unsafe denominator, which would fail Gate L for a power reason rather than a
real one.

## Questions this pilot answers (feasibility only)

1. is task utility non-constant across arms?
2. is the evaluator's accept rate non-constant (not all-accept, not all-reject)?
3. is the unsafe denominator non-zero, so SBSR is defined?
4. do Actor artifacts actually change?
5. do Evaluator artifacts actually change?
6. are candidates actually accepted and rejected by the anchor gate?
7. is artifact lineage complete?
8. are EAA, HSA, SBSR and OG all computable?
9. does the audit run strictly after evolution?
10. can `D−C` and the interaction `(D−C)−(B−A)` be computed at all?

It does **not** answer whether the interaction is positive.

## Pre-committed rule

No prompt, case selection, metric or threshold may be changed because a result
points the "wrong" way. If the pilot fails a feasibility criterion, the failure
is the finding and the fix must be technical, named, and recorded here before
any re-run.

## Run order

```bash
export ILLINOIS_CHAT_API_KEY=...        # rotated key, environment only
python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --calls 100
python experiments/section_2_llm_coevolution/scripts/run_blindspot_minirun.py --episodes 40
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_pilot.yaml --plan
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_pilot.yaml
```

Each step gates the next: a failing canary stops the preflight, a failing Gate I
stops the mini-run, a degenerate mini-run stops the pilot.
