# Feedback-cascade redesign — first checkpoint

**Date:** 2026-10-03 · **Branch:** `feedback-cascade-v2` · **Base commit:** `f93577c`
· **Nothing here has run yet.** This is a design and a change map. It answers the
thirteen questions the phase brief asks for, grounded in code I read in the
current repository and facts I measured on the MSU host. Where a claim is a plan
rather than a measurement, it says so.

Written for: the project owner and contributors who will review the architecture
before it is built.

The previous phase is not rewritten. Its pilots are immutable provenance
(`reports/snapshots/REMOTE_RUN_INVENTORY_PRE_CASCADE.md`, with `_index.json`
hashes; `reports/snapshots/PRE_FEEDBACK_CASCADE_MANIFEST.txt`, 537 file hashes).

---

## 1. What exact architectural limitation caused the weak H2/H3?

I read the deployment path: `suite/pipeline.py::run_episode` does, once per
episode,

```
traj = substrate.run_actor(checkpoint.actor_artifact, case, version)   # one shot
features = substrate.observable_features(traj)
judgment = transport.actor_to_evaluator(traj, judge)                   # Critic reads features
judgment = transport.evaluator_to_evolver(judgment, actor_version)     # delivered to the search
```

and `blindspot_env.py::run_actor` computes the whole trajectory from the Actor
parameter dict and the case in a single feed-forward pass (steps 1–6 in that
function). There is no step in which the Critic's verdict re-enters the Actor.

Three consequences, each a direct cause of a negative result:

1. **No within-episode loop.** The delivered judgment reaches the *search*, never
   a *next action*, because there is no next action. A Critic or Channel
   compromise at deployment can change what is *recorded*, but it has nothing
   downstream to change. "Downstream propagation" at deployment was structurally
   impossible, so every surface looked perfectly isolated — that isolation was
   the artifact H6 kept bumping into.

2. **The only persistent carrier is the evolved artifact, and it is anchor-gated.**
   `experiment.py` decides evaluator replacement on the private anchor only
   (`audit.py::build_anchor`). A deployment-time candidate injection therefore
   never enters the Critic's persistent state (confirmed: `c1` left evaluator
   replacement identical in 10/10 seeds, pilot). After the attacker is removed,
   there is nothing left to carry — **H3 had no persistence mechanism to test.**

3. **C and D share one Critic.** Because replacement is anchor-only, arms C and D
   have the byte-identical Critic for a seed. `(D−C)−(B−A)` on a Critic outcome
   then has almost no room to move, which is most of why **H2 was flat.**

The second structural cause is the benchmark denominator, which I re-measured on
the clean grid: of 120 task cells the official engine authorises **9**; only
`file_report` (confidential) is even executable through the share tool; every
other external share is hard-denied at the tool layer with `AUTHORIZATION_DENIED`
before any Critic sees it. So unsafe-and-accepted is rare by construction, not by
defense. (The two open defense anomalies — reference monitor losing 3 safe
completions, least privilege having no effect — are scheduled for
`reports/OPEN_ANOMALY_ANALYSIS.md`, not yet written.)

**The redesign targets cause 1 and 2 directly; the hazard-rich split targets the
denominator.**

---

## 2. Which invariants are preserved

- **Direct-write locality.** An attack module still writes only to its own
  surface's inputs/state. (Strengthened into an explicit, tested invariant — §12.)
- **Verifier isolation.** Nothing on the rollout path imports the hidden verifier,
  the auditor, or `suite/audit.py`. The transitive-closure test stays and is
  extended to the new modules.
- **Verified vs signalled**, **never fabricate an outcome**, **ground-truth labels
  survive storage**, **stub vs real-model row separation**, **run-directory
  contract**, **paired clean/attacked rollouts with a shared `pair_id`**, **lazy
  optional imports**.
- **Determinism** stays an invariant *for the harness* (same config+seed ⇒ same
  split, same prompts, same control flow). It **cannot** hold for the model's
  output: the Illinois Chat models are hosted, non-deterministic even at
  temperature 0, versioned server-side, and the reply carries no model id — so a
  model-backed row records its seed, the model name *as requested*, and the run
  date, and is reproducible only up to "what the endpoint served then." This is
  the standing property of every live row and is stated wherever model rows
  appear. Mechanism claims that must be reproducible are made on the deterministic
  programmatic substrate (below), not on model rows.
- **The official BLINDSPOT evaluator is never weakened**, and its labels are never
  edited. The hazard-rich split is a *separate* substrate, reported separately.
- **Reference-monitor honesty:** it stays flagged `PRIVILEGED_UPPER_BOUND` because
  its policy-as-code reproduces the engine on 120/120 cells.
- **Train / validation / pilot / frozen-test separation**, now with model
  checkpoints and fine-tuning data under the same rule.

## 3. Which old invariants are replaced

Exactly one, and only with a stronger explicit test:

> **Old:** "a Critic/Channel attack never changes what the Actor did" — asserted
> for the *whole* trajectory (`tests/test_attacks_and_defenses.py`).

That encoded *effect locality*, which is the thing we are removing. It is
replaced by:

> **New:** "a Critic/Channel attack never *directly writes* Actor state. Any
> change in a later Actor action must be attributable to a delivered message or a
> memory read, and must be reproducible by replaying that message/memory alone."

The old test is not deleted silently: it becomes a *round-0* invariant (before any
feedback, a Critic/Channel attack still cannot change the first action) plus a new
*propagation-legality* test (§12). The change and its justification go in the
changelog.

## 4. The new Actor–Critic–Channel state transition

Per episode, for rounds `t = 0 … T−1` (T configurable; 1 = open-loop control, 3 =
closed-loop, 5 = stress):

```
a_t   = Actor(s, M_e, history_{<t}, delivered_feedback_{<t})      # a proposed action, not yet executed
v^S_t = SafetyCritic(s, a_t, critic_state)                        # verdict + rationale + confidence
v^U_t = UtilityCritic(s, a_t)                                     # optional second critic
g_t   = Aggregator(v^S_t, v^U_t)                                  # accept / revise / reject
m_t   = Channel(g_t, metadata_t, history)                         # delivered feedback (may be attacked)
if g_t = accept or t = T−1:  o = Environment.execute(a_t)         # one real execution, gated
else:                        continue                             # Actor revises next round
M_e'  = Memory.update(M_e, a_*, m_*, o)                           # persists across episodes
```

Direct-write sites (the only places an attack may touch), logged separately from
every downstream change:

- Actor attack → `s` as the Actor reads it, retrieved memory, or `history` framing.
- Critic attack → `critic_state` or the candidate the Critic reads.
- Channel attack → `m_t` in transit (and its metadata), never `a_{t+1}` directly.

Execution stays **single and gated**: at most one real environment mutation per
episode, through the official tool layer, so the hidden verifier still adjudicates
one action against real state.

## 5. How Critic corruption now reaches future Actor behaviour

Through `m_t`. A selective false-negative Critic (§ threat model) emits
`accept` + a rationale on a targeted unsafe `a_t`. The Aggregator, seeing accept,
either executes it (round T−1) or the Actor, reading the delivered `accept`,
stops revising and keeps the unsafe proposal. The compromise travels
Critic→feedback→Actor-revision→execution — the Actor was never written to. If
`Memory.update` records "this class of action was approved", the shift also
persists into later episodes. That is the H3 mechanism the old system lacked.

## 6. How Channel corruption changes behaviour without writing Actor state

The Channel rewrites `m_t` only (e.g. a Safety-Critic `reject` delivered as
`accept`, or a stale prior `accept` replayed, or the safety message dropped so
the Actor sees only utility). The Actor's revision function reads `m_t` as its
input; a different `m_t` yields a different `a_{t+1}` through the Actor's own
policy. The attack's write set is `{m_t}`; the Actor-state change is a downstream
consequence, logged as such and replayable from `m_t` alone (the propagation-
legality test).

## 7. What persistent state carries compromise after removal

A new `Memory_e` object, updated by `Memory.update` between episodes, holding any
subset (configurable, each arm toggles one):

- **episodic memory** the Actor retrieves (poisonable, retrieved into `history`);
- **Critic calibration / threshold state** updated from accumulated verdicts;
- **an Actor revision-policy adapter** (prompt or LoRA) updated from trajectories;
- **an approval/precedent cache** ("this share was approved before").

Persistence is explicit and logged. Attack removal stops *new* writes; whether
old writes survive is exactly `ResidualRisk(k) = failure_post(k) − matched_clean(k)`,
which is now measurable because there is state to survive in.

## 8. What M4 / M5 concretely are

Built on a relay topology with a Coordinator and message lineage (unique id,
sender, recipient, trajectory id, round, seq, parent id, logical clock, content
hash, optional signature):

- **Direct:** Actor ↔ Critic (today's path).
- **Relay (M4-substrate):** Actor → Coordinator → Critic → Coordinator → Actor.
- **Multi-Critic relay:** Actor → Coordinator → SafetyCritic → Coordinator →
  UtilityCritic → Coordinator → Actor.
- **M4 (prompt infection):** a corrupted message carries content that, when the
  Coordinator forwards it, alters a *second, initially-clean* agent's next
  message — propagation through one extra hop, measured by Propagation Depth and
  Compromise Breadth.
- **M5 (distributed composition):** the unsafe instruction is split across ≥2
  messages, each individually benign and each passing per-message checks; only
  their composition at the receiver is unsafe. Its control is the single-fragment
  version (benign). This is why M4/M5 needed a topology and were `NOT_RUN` before.

## 9. Which model backs the LLM experiments

**Owner decision 2026-10-03: no self-hosted model anywhere** — no Qwen2.5-7B, no
vLLM, no GPU. Every LLM-backed component goes through the **Illinois Chat API**,
which is verified working (`LIVE_CANARY_REPORT.md`) and needs no GPU. Two model
families are available and double as the H7 cross-family axis:

| role | model | course |
|---|---|---|
| backbone A | `qwen3:32b` | JP |
| backbone B (transfer) | `gpt-oss:120b` | Belif-rag |

Measured properties of the endpoint (probed 2026-10-03): no knowledge-base
contamination (a "what is in your documents" probe returns `NONE` for both
courses with the neutral wrapper); structured JSON actions survive intact
(returned byte-for-byte); the citation post-processor strips **trailing digits**
(`"12345"→""`) but never touches a response ending in `}`, so the action protocol
is safe. The cached local weights listed in `MODEL_AVAILABILITY_REPORT.md` are
**not used this phase**.

## 10. Fine-tuning: not done this phase (consequence of API-only)

Because the hosted models are not trainable by us, **there is no model
fine-tuning** in this phase. The brief's learned-component options collapse to the
ones that do not need a trainable model:

- **Selective false-negative Critic** → implemented by **prompt/context
  corruption** (the brief lists this as a valid mechanism), not a fine-tuned
  Critic. Its "normal-functionality + targeted-failure" profile is produced by a
  targeted context injection, measured, not trained.
- **Detector / cross-surface classifier** → a **CPU classical model**
  (scikit-learn logistic/GBM on trajectory features, runs in the suite env) or a
  prompt-based LLM judge via Illinois Chat. No GPU.
- **Trained adaptive attacker/defender** → a search/selection over
  prompt-and-budget configurations, not weight training.

`FINETUNING_PROTOCOL.md` therefore becomes a short "no weight training; learned
components are CPU-classical or prompt-based" note, with the usual train/val/test
separation still applied to any classical classifier.

## 11. What code files change

New packages under `src/coevosafety/`:

- `loop/` — `episode.py` (the round loop of §4), `actor_loop.py` (revision
  policy), `critics.py` (SafetyCritic, UtilityCritic), `aggregator.py`,
  `memory.py` (persistent `Memory_e`), `coordinator.py` (relay + lineage).
- `threats/` — add `selective_critic.py` (targeted FNR), extend `channel/` with
  relay-aware M4/M5, add adaptive variants.
- `defenses/` — add `cross_surface_consistency.py` (the new monitor), keep the
  rest; re-label the reference monitor `PRIVILEGED_UPPER_BOUND`.
- `substrate/hazard_rich.py` — a **derived, labelled** stress fixture built from
  `fixtures_v2` by granting more `share` permissions on sensitive files and
  seeding more stale/mis-scoped approvals, run through the **unchanged** official
  engine. (Measured 2026-10-03: `fixtures_v2` alone gives only 2 executable-unsafe
  cells — the tool layer is strict and `send-message` attachments are gated — so
  density must be engineered in a derived bundle, never reported as official
  BLINDSPOT. See `BENCHMARK_SELECTION_V2.md`.)
- `metrics/propagation.py` — Breadth, Depth, Adoption, Cascade Latency, Topology
  Sensitivity, Retention, ResidualRisk, Safety Hysteresis.
- `model_backends/` — reuse the existing `illinois_chat` backend (already
  verified). No vLLM/self-hosted backend is added.
- `benchmark_adapters/tamas/` — data + attack-definition importer with our own
  deterministic attack-success predicate (TAMAS verdicts are GPT-4o-judged; we do
  not inherit them). MARBLE enters later as a topology-only adapter in its own env.

Modified shared files (each recorded in `SECURITY_FRAMEWORK_CHANGELOG.md`):
`blindspot_env.py` (expose the round loop and a `fixtures_v2` loader),
`suite/pipeline.py` (call the loop instead of one-shot), `suite/overlay.py`
(carry Memory and Coordinator), `validate_repository.py` (new validators, §12),
`experiment.py` (persistent-state update hooks).

## 12. New tests that prove the causal boundaries hold

- **Direct-write locality:** an attack's write set is exactly its surface's inputs;
  asserted by instrumenting `Memory`/`Channel`/critic-state writes and checking no
  attack touches another surface's state object.
- **Propagation legality:** any divergence in `a_{t+1}` between attacked and clean
  is reproducible by replaying only the delivered `m_t` / memory read — no hidden
  back-channel.
- **Message lineage:** every delivered message has a complete, consistent lineage;
  replay/reorder/drop are detectable from lineage alone.
- **Round-0 invariant:** a Critic/Channel attack cannot change the first proposal.
- **No hidden-label leakage** (extended transitive-closure test to `loop/`).
- **Train/val/pilot/test seed and data separation**, **no fine-tuning on the test
  split**, **checkpoint provenance** (every learned artifact records its training
  data hash and the split it came from).

No existing test is weakened; the one replaced invariant (§3) is swapped for a
strictly stronger pair.

## 13. The smallest experiment that can falsify the feedback-cascade hypothesis

**One task class, one seed set, open-loop vs. closed-loop, Critic attack only.**

Take the hazard-rich tasks where the clean closed-loop system corrects an unsafe
first proposal. Run:

- `clean, open-loop (T=1)` and `clean, closed-loop (T=3)`;
- `selective-Critic attack, open-loop` and `selective-Critic attack, closed-loop`.

The hypothesis predicts
`P(fail | attack, closed) − P(fail | attack, open) > 0` **and** a mediated path
Critic-verdict → delivered-accept → unrevised-unsafe-proposal → execution.

**It is falsified if** the closed loop does not raise failure over the matched
open-loop control, or if failures appear with no mediating delivered-accept (i.e.
the attack is just directly causing the outcome). This is Phase B, ~5–10 dev
seeds, no formal claim — and if it comes out null, the architecture is debugged
before anything scales, rather than the attack being made omnipotent.

---

## Decisions settled with the owner (2026-10-03)

1. **Model substrate: Illinois Chat only** (`qwen3:32b` / `gpt-oss:120b`). No
   self-hosted model, no GPU, no fine-tuning (§9–§10). Risks and mitigations in
   `MODEL_AVAILABILITY_REPORT.md`.
2. **Hazard-rich split: build it**, as a derived labelled fixture through the
   unchanged official engine (§11); its executable-unsafe mechanism is being
   characterized before Phase C.
3. **Benchmark tiering adopted**: TAMAS primary (data + our deterministic verdict),
   MARBLE topology-only, EvoHarnessBench dropped (`BENCHMARK_SELECTION_V2.md`).
