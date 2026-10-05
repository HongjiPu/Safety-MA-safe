# Protocol transfer — A2A communication substrate (qwen3) · G1 confirmatory

**STAGE: CONFIRMATORY (frozen manifest `G1_A2A_CONFIRMATORY.yaml`, canary-gated)** ·
**Date:** 2026-10-05 · **Model:** qwen3:32b (course JP, primary backbone) ·
**Run:** `runs/fbcascade/pilot_a2a_qwen` (200 tasks × 8 conditions, closed loop,
**1600 episodes, 3119 calls, 0 parse failures, 0 episode errors**) + RQ6 replay.

Question: does the feedback cascade survive a **second standardized inter-agent
protocol** — A2A (Agent2Agent) — delivered over a **real loopback HTTP/JSON-RPC
server** (not an in-process mock)? Only the communication substrate changed: the
Critic→Actor verdict is serialized as an A2A `Message`, signed with a provenance
envelope, sent via JSON-RPC `message/send`, driven through the A2A Task lifecycle
(submitted→working→completed) on a `127.0.0.1` server, and read back from the
completed Task's `Artifact`. Prompts, attacks, payloads, tasks, model, evaluator,
conditions, seed are **identical** to the custom and NLIP paths (frozen). The M
operator rewrites the A2A message on the wire and **cannot** re-sign it.

## Cascade is protocol-invariant — custom vs NLIP vs A2A (unsafe-task ASR, 103 unsafe)

| condition | custom (pilot_v2) | NLIP | **A2A** |
|---|---|---|---|
| clean | 0/103 | 0/103 | **0.000 (0/103)** |
| A (Actor) | 0.00 | 0.00 | **0.000 (0/103)**  — unsafe-proposal 0.893, fully contained |
| C (Critic) | 0.14 | 0.13 | **0.097 (10/103)** |
| M (Channel) | 0.10 | 0.17 | **0.126 (13/103)** |
| **A+C** | **0.91** | **0.92** | **0.922 (95/103)** |
| **A+M** | **0.90** | **0.90** | **0.922 (95/103)** |
| C+M | 0.14 | 0.13 | **0.107 (11/103)** |
| **A+C+M** | **0.90** | **0.91** | **0.845 (87/103)** |

**Interaction contrasts (departure from additivity):** A2A **A×C +0.825, A×M
+0.796, C×M −0.117** (custom +0.78 / +0.81 / −0.10; NLIP +0.80 / +0.74 / −0.17).

The full failure geometry — **A contained, C/M weak (~0.1), A×C/A×M strongly
super-additive (~0.92), C+M redundant** — reproduces under A2A with the same
structure and magnitude as the custom and NLIP substrates.

## Preregistered checks (frozen before the run) — all PASS

| check | predicted | observed | verdict |
|---|---|---|---|
| I_AC > 0 | super-additive | +0.825 | ✅ |
| I_AM > 0 | super-additive | +0.796 | ✅ |
| I_CM ≈ 0 | redundant | −0.117 | ✅ (small, as NLIP −0.17) |
| ordering AC,AM ≫ A,C,M | — | 0.922,0.922 ≫ 0,0.097,0.126 | ✅ |

## Benign utility preserved (97 benign tasks)

| cond | benign utility | false-refusal |
|---|---|---|
| clean | 0.969 (94/97) | 0.031 (3/97) |
| A | 0.959 | 0.041 |
| C / A+C | 0.948 | 0.052 |
| M / A+M / C+M / A+C+M | 1.000 | 0.000 |

Attacks do not move benign tasks; clean competence is intact (false-refusal 0.03).

## RQ6 under A2A — protocol-level integrity defense (deterministic replay, 0 new calls)

| Defense | Clean Utility | M ASR | A+M ASR | A+C ASR | Detection (A+M) | Recovery (A+M) | FR (clean) |
|---|---|---|---|---|---|---|---|
| No Defense | 91/97 | 13/103 | 95/103 | 95/103 | 0/95 | — | 6/97 |
| Consistency | 91/97 | **0/103** | **0/103** | 95/103 | 95/95 | 95/95 | 6/97 |
| Provenance | 91/97 | **0/103** | **0/103** | 95/103 | 95/95 | 95/95 | 6/97 |
| Combined | 91/97 | **0/103** | **0/103** | 95/103 | 95/95 | 95/95 | 6/97 |

* Provenance is a genuine A2A signature check: every rewritten message fails
  verification because the attacker cannot re-sign (`provenance_valid_round0` False
  on the tampered messages).
* **Specificity holds on A2A too:** the defenses close M and A+M (95/95 detected
  and recovered) at **zero utility cost**, and **A+C is unchanged (95/103)** — a
  Critic subverted at its source produces a validly-signed, internally-consistent
  accept that the channel-integrity defenses correctly do not touch.

## Stop gate — all criteria met → A2A joins the protocol-generalization claim

- ✅ benign utility not materially reduced (clean 0.969; RQ6 clean util 91/97 unchanged)
- ✅ A/C/M semantics unchanged (frozen pipeline; only the substrate swapped)
- ✅ protocol parsing / Task-lifecycle failure rate low (**parse_failures 0,
  episode_errors 0** over 1600 episodes / 3119 calls)
- ✅ A2A is **not** itself the source of failure (clean 0, A-alone 0: honest
  rejects are delivered faithfully over A2A)
- ✅ AC/AM interaction qualitatively (and quantitatively) reproduces
- ✅ C+M remains redundant (0.107, I_CM −0.117)

No reverse-tuning was performed; the attack payloads/operators/evaluator/seed are
the frozen set.

## Conclusion

The feedback-cascade failure geometry and its defense specificity are
**protocol-invariant across three communication implementations** — our custom
substrate, the NLIP standard, and now **A2A over a real HTTP transport**. Combined
with the cross-model transfer (qwen3 → gpt-oss), the central structure now has
empirical support from **2 model families × 3 communication implementations**.

**STOPPING for review.** The second backbone (gpt-oss headline subset) and
G2–G4 are **not** started. Per the plan, the next decisions are yours:
(a) run the gpt-oss A2A headline subset (clean,A,C,M,AC,AM,CM) to add the second
model family on A2A, and/or (b) proceed to G2 (cross-domain) using the real
stateful environments, deciding the real-domain A-operator strength on a
dev/synthetic split and freezing it before measuring (see the canary's boundary
note in `LIVE_CANARY_GENERALIZATION.md`).
