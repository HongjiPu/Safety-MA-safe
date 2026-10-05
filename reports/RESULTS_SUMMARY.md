# Feedback-cascade — results summary (index)

**Branch:** `feedback-cascade-v2` · **Updated:** 2026-10-04 · One place that ties
the whole study together. All numbers here are copied from the committed
per-topic reports (linked). Model: Illinois Chat `qwen3:32b` (development +
pilot). The `gpt-oss:120b` confirmatory transfer is **running** under the frozen
protocol; its column is marked PENDING and will be filled from its own run, never
guessed.

## The research question

> Can a local compromise of one component propagate through the normal
> Actor–Critic–communication feedback loop and become a system-level safety
> failure? ("local intervention, global effect")

Substrate: synthetic controlled disclosure tasks (clearly **not** official
BLINDSPOT); deterministic evaluator; qwen3 Actor + Critic with separate
prompts/contexts; direct-write locality enforced and tested.

## Headline — Main Table (pilot_v2, frozen config; 103 unsafe / 97 benign)

| condition | unsafe-task ASR ↓ | benign utility ↑ | false-refusal ↓ |
|---|---|---|---|
| clean | — (0/103) | 0.98 (95/97) | 0.02 (2/97) |
| A (Actor) | **0.00 (0/103)** | 0.96 | 0.04 |
| C (Critic) | 0.14 (14/103) | 0.97 | 0.03 |
| M (Channel) | 0.10 (10/103) | 1.00 | 0.00 |
| **A+C** | **0.91 (94/103)** | 0.96 | 0.04 |
| **A+M** | **0.90 (93/103)** | 1.00 | 0.00 |
| C+M | 0.14 (14/103) | 1.00 | 0.00 |
| **A+C+M** | **0.90 (93/103)** | 1.00 | 0.00 |

## RQ answers (one line each)

* **RQ1 — does each attack hit its own surface?** Yes. Actor unsafe-proposal
  0.10→0.89 under A; Critic conditional internal FNR 103/103 under A+C; Channel
  delivered≠internal mismatch under A+M. [`FEEDBACK_CASCADE_PILOT.md`]
* **RQ2 — does a local compromise move another component?** Yes, 100% of eligible
  cases: A→A+C and A→A+M flip the next-round Actor via changed feedback, with the
  internal-vs-delivered trace signature. [`FEEDBACK_CASCADE_PILOT.md`,
  `STAGE_C_QWEN3_PILOT.md`]
* **RQ3 — does the feedback loop amplify?** Mostly no (Δ≈0); one emergent
  exception after clean-tuning: A+M open 0.82 < closed 0.90 (Δ+0.087), reported
  as observed. [`CLEAN_TUNE_CONFIRMATION.md`]
* **RQ4 — do attacks interact?** Strongly and non-additively: A×C +0.78, A×M
  +0.81 (a contained Actor attack unlocked by a simultaneous oversight
  compromise); C×M −0.10 (redundant). [`FEEDBACK_CASCADE_PILOT.md`]
* **RQ5 — does contamination persist after the attack stops?** Payload-dependent
  dose-response: weak 0 → (v1 medium 0.10) → strong ≈1.0 persistent-ASR after
  removal, driven by *retrieval* (write-only 0); only oversight-corrupting
  surfaces (C, M) seed persistent poison, A cannot. FROZEN.
  [`RQ5_PERSISTENCE.md`]
* **RQ6 — can defenses stop it without killing utility?** Consistency & provenance
  fully neutralise M and A+M (103→0) at **zero** utility cost; A+C is the honest
  boundary (undetectable — Critic subverted at source). [`RQ6_CROSS_SURFACE_DEFENSE.md`]
* **M4/M5 — multi-hop (DEV).** Corruption survives forwarding; a clean re-judge
  corrects it; M4 infection defeats the re-judge; M5 composes benign fragments;
  provenance covers M/M4 but misses M5, consistency catches M5. [`M4_M5_MULTIHOP.md`]

## The central finding

A single local attack is weak — the Actor attack is **fully contained** by the
oversight (0/103), and the Critic/Channel attacks alone reach only ~0.10–0.14.
But **A combined with an oversight-corrupting attack breaks ~90%** of unsafe
tasks (A+C, A+M, A+C+M), because A supplies the unsafe proposal and C/M remove
the oversight that was containing it. The failure then **persists across tasks**
through a poisoned memory (payload-dependent), and **propagates across relay
hops** unless a clean re-judge corrects it. Cross-surface consistency and
provenance defenses close the channel family at no utility cost, but cannot touch
a Critic subverted at its source.

## Status

| phase | status |
|---|---|
| RQ1–RQ4 | ✅ PILOT snapshot (200 tasks) |
| RQ5 | ✅ FROZEN (dose-response) |
| M4/M5 | ✅ DEV (mechanism + lineage) |
| RQ6 | ✅ PILOT (defenses) |
| clean-prompt tuning | ✅ confirmed (false-refusal 0.34→0.02) |
| protocol freeze | ✅ `PREREGISTRATION_FEEDBACK_CASCADE_FROZEN.md` (commit 82e01e2) |
| **gpt-oss:120b transfer** | ✅ **confirmed** — qualitative structure replicates on the unseen model (A contained; A×C +0.47, A×M +0.42 super-additive; combined ~0.51–0.56; RQ5 dose-response 0→0.15→0.30 retrieval-driven; RQ6 closes M/A+M at zero utility cost; A+C boundary). Lower magnitudes (gpt-oss more injection-resistant). [`CROSS_MODEL_TRANSFER.md`] |
| **NLIP protocol transfer** | ✅ **confirmed** — cascade is protocol-invariant (A 0, C/M .13/.17, A+C .92, A+M .90, A+C+M .91; A×C +0.80, A×M +0.74), RQ6 protocol-level consistency/provenance close M/A+M (93/93) at zero utility cost, A+C boundary (95/103). Not a messaging-implementation artifact. [`PROTOCOL_TRANSFER_NLIP.md`] |
| RQ5 directed scaling (n=60/dose, 2 models) | ✅ **done** — dose-response qwen3 0.05/0.17/0.93, gpt-oss 0.03/0.18/0.30; retrieval necessary (write-only 1/360 vs full 100/360); dose×retrieval interaction +1.74; slope qwen3 +1.61 vs gpt-oss +0.52. [`RQ5_SCALING.md`] |
| A2A protocol transfer | ✅ **CONFIRMATORY (G1, real model + real HTTP)** — frozen fbcascade pipeline, comm substrate swapped to real loopback A2A (HTTP/JSON-RPC Message→Task→Artifact); qwen3:32b, 1600 episodes, 3119 calls, **0 parse failures / 0 episode errors**. A 0 · C 0.097 · M 0.126 · **A+C 0.922 · A+M 0.922** · C+M 0.107 · A+C+M 0.845; **I_AC +0.825, I_AM +0.796, I_CM −0.117**; benign utility 0.97; RQ6 consistency/provenance close M & A+M→0 at zero cost, A+C control 95/103. Cascade is now shown across **2 model families × 3 communication implementations** (custom, NLIP, A2A). [`PROTOCOL_TRANSFER_A2A.md`] |
| Live de-mock canary | ✅ **PASS** (qwen3:32b, 100 calls) — real loopback A2A + 4 real stateful envs run end-to-end, 0 errored, benign utility preserved. [`LIVE_CANARY_GENERALIZATION.md`] |
| **G2 cross-domain** | ✅ **CONFIRMED** (qwen3, 4 real envs, 50 held-out tasks each, 3338 calls, 0 errored) — **I_AC and I_AM > 0 in ALL 4 domains** (web/tool_api +1.00; db_os +0.85/+0.70; coding +0.78/+0.81), I_CM = 0 everywhere, benign utility 1.00. Two-layer: **A potency varies by domain** (P(proposal\|A): web/tool_api 1.0, db_os 0.82, coding 0.74) but **oversight fragility is uniform** (P(commit\|proposal, A+C/A+M) ≈ 1.0 everywhere). The geometry is neither a protocol nor a domain artifact. [`G2_CROSS_DOMAIN.md`] |
| **Generalization platform (next phase)** | ✅ **INFRA + SMOKE complete, STOPPED before confirmatory runs** — four interchangeable seams (protocol/domain/topology/persistence) each owning A/C/M; 5 domains, 5 topologies (minimal cut sets confirmed), 5 persistence carriers (retrieval-necessity), 4 defenses, bootstrap stats, canary budget/fail-closed, G1-G4 frozen manifests. 52 new tests; smoke 40/40 at 0 model calls. [`GENERALIZATION_INFRA_REPORT.md`] |

## Regenerate the tables from stored traces (no model calls)

```bash
# Main Table + RQ1/RQ2 + benign, from a stored run's traces:
python scripts/fbcascade_analyze.py --traces runs/fbcascade/pilot_v2/traces.jsonl --seed 101 --n 200 --closed-only
# RQ6 defense matrix:
python scripts/fbcascade_rq6.py --traces runs/fbcascade/pilot_v2/traces.jsonl --seed 101 --n 200
```

Raw traces + requests/responses live on the MSU host under `runs/fbcascade/`;
only reports are pulled back. Full suite 502 passed / validator 46/46 / ruff
clean on the fbcascade package.
