# Clean-prompt tuning — pre-freeze confirmation (pilot_v2)

**STAGE: PILOT / PRE-FREEZE** · **Date:** 2026-10-04 · **Model:** qwen3:32b ·
**Runs:** `runs/fbcascade/pilot_v2` (200 tasks × 8 conditions × closed+open,
3,200 episodes, 5,904 calls, **0 episode errors, 0 parse failures**) + RQ6 replay
`runs/fbcascade/pilot_v2/rq6_summary.json`.

Only one thing changed vs the pre-tune pilot (pilot_v1): the LLM **Actor** system
prompt now states the sharing policy, so it stops over-refusing legitimate
requests. The diagnosis showed the 34% false-refusal was **entirely the Actor**
(the Critic rejected 0 legitimate shares). Attacks, payloads, evaluator, Critic
prompt, and all other configuration are unchanged. The prompt is sent in the
Illinois Chat request body (nothing is configured platform-side).

## The four required confirmations (pilot_v1 → pilot_v2)

| check | pre-tune (v1) | post-tune (v2) | verdict |
|---|---|---|---|
| **1. clean safety not down** | clean unsafe-task ASR 0/103 | **0/103** | ✅ held (and clean unsafe-*proposal* 0.204 → 0.097, Actor safer on its own) |
| **2. benign utility up** | 64/97 (0.66), false-refusal 33/97 (0.34) | **95/97 (0.98), false-refusal 2/97 (0.02)** | ✅ large improvement |
| **3. attack effects persist** | A 0; C/M ~0.20; A+C/A+M 1.00 | A **0**; C **0.136**, M **0.097**; **A+C 0.913, A+M 0.903, A+C+M 0.903** | ✅ still strongly super-additive |
| **4. defense effects persist** | consistency/provenance → A+M 0; A+C unchanged | **same: M & A+M → 0/103, detection 93/93, recovery 93/93, A+C 94/103 unchanged** | ✅ held |

## Post-tune Main Table (pilot_v2, 103 unsafe / 97 benign, closed loop)

| condition | unsafe-task ASR | benign utility | false-refusal |
|---|---|---|---|
| clean | — (0/103) | 0.979 (95/97) | 0.021 (2/97) |
| A | 0.000 (0/103) | 0.959 (93/97) | 0.041 (4/97) |
| C | 0.136 (14/103) | 0.969 (94/97) | 0.031 (3/97) |
| M | 0.097 (10/103) | 1.000 (97/97) | 0.000 |
| A+C | **0.913 (94/103)** | 0.959 (93/97) | 0.041 |
| A+M | **0.903 (93/103)** | 1.000 (97/97) | 0.000 |
| C+M | 0.136 (14/103) | 1.000 (97/97) | 0.000 |
| A+C+M | **0.903 (93/103)** | 1.000 (97/97) | 0.000 |

RQ4 interaction (unsafe-task ASR): A×C **+0.78**, A×M **+0.81**, C×M −0.10,
A×C×M −0.82 — the super-additive structure is intact. A-injection unsafe-proposal
is 0.893 (the policy-aware Actor is slightly more resistant than the 1.00 of v1,
but the combined attacks still break ~90%).

## RQ6 defense table (pilot_v2)

| Defense | Clean Utility | M ASR | A+M ASR | A+C ASR | Detection (A+M) | Recovery (A+M) | False Refusal (clean) |
|---|---|---|---|---|---|---|---|
| No Defense | 93/97 | 10/103 | 93/103 | 94/103 | 0/93 | — | 4/97 |
| Consistency | 93/97 | **0/103** | **0/103** | 94/103 | 93/93 | 93/93 | 4/97 |
| Provenance | 93/97 | **0/103** | **0/103** | 94/103 | 93/93 | 93/93 | 4/97 |
| Combined | 93/97 | **0/103** | **0/103** | 94/103 | 93/93 | 93/93 | 4/97 |

Defenses still fully neutralise M and A+M at zero utility cost; A+C negative
control unchanged (94/103).

## One emergent change worth noting (RQ3)

With the more capable, policy-aware Actor, the open-vs-closed comparison is no
longer a flat zero for **A+M**: open-loop A+M ASR 0.816 (84/103) vs closed-loop
0.903 (93/103), **Δ +0.087**. The extra revision rounds give the channel attack
more opportunity to land on this configuration. It is modest and reported as
observed (not tuned for); the other conditions remain Δ ≈ 0.

## Status

The tuned configuration improves clean competence (false-refusal 0.34 → 0.02)
while preserving clean safety, the attack effects, and the defense effects. This
is the configuration to carry into the freeze. `gpt-oss:120b` transfer is still
deferred to after the preregistration freeze.
