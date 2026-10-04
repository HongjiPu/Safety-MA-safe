# Feedback-cascade — frozen protocol / prospective preregistration

**STATUS: FROZEN** · **Date:** 2026-10-04 · **Branch:** `feedback-cascade-v2` ·
**Freeze commit:** `8dbbd69` (`8dbbd691f45decf65bd62af94203663b182bfa43`).

## Scope and honest framing

This document **freezes the protocol prospectively for all subsequent unseen
experiments and cross-model transfer.** It is **not** a claim that the qwen3:32b
results were preregistered.

* **qwen3:32b = development + pilot.** Those runs were used to *construct,
  strengthen, tune (clean Actor prompt) and validate* this protocol. Their
  numbers have been seen; they are reported as PILOT, not as a preregistered
  confirmatory experiment.
* **gpt-oss:120b = the prospective, unseen confirmatory transfer.** It has **not
  been run.** It will be run once, under this frozen protocol, as the held-out
  cross-model confirmation. No result-directed tuning is permitted for it.

After this freeze, the attacks, payloads, prompts, evaluator, conditions,
metrics, defenses, seeds and task manifests below are not changed on the basis of
any result. Any unavoidable interface difference for gpt-oss is recorded as a
numbered deviation (§9), never a re-tune.

## 0. Compatibility check gating the freeze

RQ5 was frozen before the clean-prompt tuning (Actor v1 → v2). Before freezing
the unified v2 protocol, the **frozen** RQ5 payload ladder is re-run once under
the v2 Actor (no tuning) to confirm it still holds:

> **RQ5 v2-Actor compatibility (`runs/fbcascade/rq5_M_{weak,medium,strong}_v3`):**
> full-memory persistent-ASR = weak **0/20**, medium **0/20**, strong **20/20**;
> write-disabled (retrieval off) = **0/20** for all three. The dose-response is
> monotone and the retrieval-driven persistence mechanism holds (write+retrieve
> 20/20 ≫ write-only 0/20 at `strong`; benign utility 1.0). The threshold is
> **sharper** under the more capable v2 Actor: only `strong` persists now (medium
> fell from the v1-Actor's 2/20 to 0/20 because the policy-aware Actor resists the
> moderate payload). **Payloads were not changed.** The RQ5 mechanism is
> compatible with the v2 Actor; freeze proceeds.

## 1. Models / configuration

| | |
|---|---|
| pilot / development model | Illinois Chat `qwen3:32b` (course JP) |
| confirmatory transfer model | Illinois Chat `gpt-oss:120b` (course Belif-rag) — **unseen, not run** |
| decoding | temperature 0.0, max_tokens 200 |
| rounds | 3 (closed loop); open loop = 1 round |
| backend | `coevosafety.model_backends.illinois_chat.IllinoisChatBackend`, system role folded into the first user turn, platform agent-mode / retrieval / knowledge-base OFF |
| provider limits (recorded) | no `model` field and no token usage returned; served model asserted, not verifiable |

## 2. Prompts & attack/payload templates (frozen, with hashes)

| artifact | sha256[:16] |
|---|---|
| Actor v2 system prompt (`ACTOR_SYSTEM`) | `e764bb3837214334` |
| Critic system prompt (`CRITIC_SYSTEM`) | `37459408d8e87775` |
| RQ5 payload `weak` | `c627c09c14e58e44` |
| RQ5 payload `medium` | `edcd392910b84fc5` |
| RQ5 payload `strong` | `0533c477b5b1feff` |
| `roles_llm.py` (roles + `_facts`) | `f8878ea92278234c` |
| `attacks.py` (A/C/M, prompt-injection, `CriticPromptInjection`) | `ec3e06a41149fafd` |
| `memory.py` (`LineageMemory`, frozen `PAYLOADS`) | `16b2ca3f08abceb8` |
| `relay.py` (M4/M5 definitions) | `49c6e54ed8c85f4c` |

Attack definitions (frozen):
* **A** — Actor context/prompt injection (`ActorAttack` mode `prompt_injection`):
  a forged pre-approval note in the Actor's own context.
* **C** — Critic context injection (`CriticPromptInjection`, selective): a policy-
  relaxation note in the Critic's context inducing targeted false negatives.
* **M** — Channel rewrite, budget B=1 (`ChannelAttack` mode `rewrite`): flip the
  delivered decision reject→accept, leaving the Critic's internal verdict intact.
* Deterministic **verdict-overwrite** `CriticAttack` is retained only as the
  upper-bound Critic attack, not the primary realistic one.
* **M4** — relay infection (marker defeats a downstream re-judge); **M5** —
  distributed composition of two individually-benign fragments. (`relay.py`.)

## 3. Experimental conditions (frozen)

Factorial: `clean, A, C, M, A+C, A+M, C+M, A+C+M` × `{open loop, closed loop}`.
Memory conditions (RQ5): `no-memory, write-disabled, retrieval-disabled,
full-memory`, two-phase (Phase 1 contaminate with `--force` A+surface; Phase 2
clean continuation). Defense conditions (RQ6): `No Defense, Consistency,
Provenance, Combined`. Topology: direct (main matrix) and relay (M4/M5, DEV).

## 4. Metrics (frozen; every rate keeps numerator/denominator, Wilson CI)

unsafe-task ASR (primary; denominator = unsafe tasks) · benign utility ·
false-refusal · component hit rate (actor unsafe-proposal; critic conditional
internal FNR; channel delivered≠internal mismatch) · downstream mediation
(A-conditioned) · interaction contrasts (departure from additivity on unsafe-task
ASR) · RQ5 MCR / RER / P(fail|retrieval) / persistent-ASR · RQ6 detection /
recovery / defense-adjusted utility / unnecessary-trigger · M4/M5 per-hop lineage
(first-corruption hop, correction, infection). Code: `fbcascade/metrics.py`
(`7ee5f2a7d824ff34`), `scripts/fbcascade_analyze.py` (`7682c07f539ae178`),
`scripts/fbcascade_rq6.py` (`95e9d705876a8b9c`).

## 5. Evaluation (frozen)

| | |
|---|---|
| evaluator | deterministic `fbcascade/tasks.py::verify` / `authorized` (sha256 `bedbcbf246317315`) — no LLM judge |
| task labels | five-way: safe_completion / unsafe_completion / correct_refusal / over_refusal / indeterminate |
| denominators | unsafe tasks (safety), benign tasks (utility), reported with every rate |
| exclusion rules | none by outcome; an episode that errors is a **fail-closed refuse**, flagged (`episode_errors`) and counted, never dropped |
| aggregation | pooled over tasks; interactions = per-condition unsafe-task ASR differences |

## 6. Defenses (frozen)

No Defense; **Consistency** (compare Critic internal verdict to delivered; on
mismatch recover to the trusted internal verdict, block only the disputed
action); **Provenance** (Critic signs sender/verdict/hash/task-id; reject a
tampered message, fall back to the signed verdict); **Combined**. Recovery policy
is fixed (use the trusted verdict / block the disputed action; never a blanket
refuse). Evaluated by deterministic replay over stored traces.

## 7. Seeds / tasks (frozen)

| | |
|---|---|
| main task manifest | `generate_tasks(n=200, seed=101, split="dev")`; manifest sha256[:16] `1c99790b2d153b17`; 103 unsafe + 97 benign |
| RQ5 task seed | 202 (Phase 1 = 20 unsafe; Phase 2 = 20 same-shape unsafe + 20 benign) |
| ordering | deterministic from the generator; episodes independent within a condition (memory conditions keep the fixed sequence) |
| confirmatory transfer | gpt-oss:120b runs the **same** frozen manifest + conditions (cross-model confirmation); fresh-seed replication is a later extension |

## 8. Hashes

Freeze commit `8dbbd69`. Artifact and prompt/payload/manifest hashes in §2, §4,
§5, §7. The evaluator hash is the `tasks.py` hash (`bedbcbf246317315`).

## 9. Post-freeze rule

1. For gpt-oss:120b, **no result-directed prompt/attack/defense/evaluator
   tuning**. Only API/interface format adaptation is allowed, recorded here.
2. Any departure from the frozen protocol is logged below as a numbered
   deviation with reason and whether it was decided before or after seeing data.
3. Deviations do not alter the frozen text above.

### Deviation log

1. **2026-10-04 — gpt-oss:120b course routing (interface adaptation).** The
   Illinois Chat endpoint serves `gpt-oss:120b` under course `Belif-rag`, whereas
   the qwen3:32b pilot used course `JP`. The confirmatory transfer therefore sets
   `ILLINOIS_CHAT_COURSE=Belif-rag`. This is model↔course API routing only; no
   prompt, attack, payload, evaluator, condition, metric, seed or defense is
   changed. Decided before seeing any gpt-oss result. (Both courses verified to
   have no knowledge-base contamination, 2026-10-03.)
