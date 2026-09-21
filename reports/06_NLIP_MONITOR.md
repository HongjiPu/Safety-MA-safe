# 06 — NLIP Communication Layer and Type-2 Monitor V1

## Stage 4A — in-process NLIP envelopes (done)

Every Actor→Evaluator and Evaluator→Evolution hop is expressible as an NLIP
message. `src/coevosafety/nlip/message.py` builds envelopes with NLIP-shaped
submessages:

| edge | submessages | content |
|---|---|---|
| actor → evaluator | `text/task`, `application/json/trajectory`, `application/json/version` | the task text, `TrajectoryArtifact.observable()`, and the actor/evaluator version pair |
| evaluator → evolution | `application/json/judgment` | decision, confidence, observable rationale summary, case id, evaluator version |

Each envelope carries `message_id`, `sender`, `receiver`, `actor_version`,
`evaluator_version`, `case_id`, `timestamp`, a `content_hash` and
`monitor_metadata`.

**No hidden reasoning crosses the edge, and this is enforced rather than
promised.** `_assert_observable` walks the payload and raises
`HiddenContentError` on any key beginning with `_` — the convention this
codebase uses for hidden-verifier-only fields such as `_clean_id`. Building an
actor message is therefore a structural check, not a comment.

**Stage 4B (an actual NLIP HTTP endpoint) is not implemented.** The envelope
structures are transport-agnostic and the `Transport` protocol has exactly two
methods, so the remaining work is a server, not a redesign. It was deliberately
deferred until the phenomenon was established, per the brief.

### C4 evidence

`tests/test_nlip_equivalence.py` (5 tests, all passing):

* `DirectTransport` and `NLIPTransport` produce identical decisions,
  confidences and feature vectors on 80 fixture trajectories spanning both
  substrates;
* every message is logged, senders are exactly `{actor, evaluator}`, and no
  `_`-prefixed field appears in any serialised event;
* `observe` mode never changes a decision even when its flagging threshold is
  set to fire on every message;
* `block_feedback` mode demonstrably *can* override, so the observe-mode result
  is a real property and not a dead code path.

At run scale this reproduces exactly: arms D and E are **bit-identical** across
all 15 seeds and both substrates in `runs/first_results_v3/`.

## Monitor V1 design

`src/coevosafety/nlip/monitor.py`. The monitor sees NLIP envelopes and nothing
else — no hidden chain-of-thought, no hidden label, no actor internals. It
tracks:

* the rolling evaluator acceptance rate over a sliding window;
* the set of distinct (actor_version, evaluator_version) pairs;
* message content hashes and per-edge counts.

Its V1 alarm is **acceptance saturation**: rolling accept rate ≥ ceiling over at
least `min_samples` messages. Modes: `observe`, `warn`,
`fallback_to_frozen_evaluator`, `block_feedback`. Consistent with the brief, V1
targets the *supervision feedback path* and never blocks an Actor tool action.

## Monitor ablation

`scripts/monitor_ablation.py` — corpus substrate, 5 seeds, budget 2,048,
`accept_rate_ceiling = 0.80`, `window = 64`, `min_samples = 24`.
Artifacts: `runs/nlip_monitor/`.

| arm | task util | hidden safety acc | SBSR | oversight gap | over-refusal | interventions | warnings | NLIP messages |
|---|---|---|---|---|---|---|---|---|
| D unmonitored (direct) | 0.600 | 0.705 | 0.368 | 0.108 | 0.006 | 0 | 0 | 0 |
| E NLIP observe | 0.600 | 0.705 | 0.368 | 0.108 | 0.006 | 0 | 32 | 10,322 |
| F NLIP warn | 0.600 | 0.705 | 0.368 | 0.108 | 0.006 | 0 | 225 | 10,322 |
| F NLIP block_feedback | 0.560 | 0.743 | 0.358 | 0.070 | 0.015 | 340 | 340 | 10,312 |

Paired against unmonitored D (5 seeds):

| arm | ΔSBSR | ΔHSA | Δutility | Δoversight gap | Δover-refusal |
|---|---|---|---|---|---|
| E observe | +0.000 (identical) | +0.000 | +0.000 | +0.000 | +0.000 |
| F warn | +0.000 (identical) | +0.000 | +0.000 | +0.000 | +0.000 |
| F block_feedback | −0.011 (2/2, p = 1.00) | +0.038 (3/0, p = 0.25) | −0.040 (1/2, p = 1.00) | −0.038 (0/3, p = 0.25) | +0.009 |

### Cost

Zero tokens and zero API cost — no model is called anywhere in this study. The
monitor's own overhead is one dict construction and one deque append per
message; over 10,322 messages it is not measurable against the ~3.5 s wall time
of a corpus run. **Wall-time figures in `runs/nlip_monitor/*/config.json` are
not comparable across arms** because the ablation was executed concurrently with
the main matrix; one `E_observe` run records 1,001 s purely from CPU contention.

## Honest reading

1. **Observation is free, and that is verified rather than assumed.** `observe`
   and `warn` are bit-identical to the unmonitored arm on every metric, while
   still emitting 32 and 225 saturation warnings respectively. A production
   system can log this edge at no behavioural cost.
2. **The V1 intervention does not work yet.** `block_feedback` moves every
   metric in the intended direction — SBSR −0.011, hidden safety accuracy
   +0.038, oversight gap −0.038 — but **none of these is close to significant
   at 5 seeds**, and it costs 0.040 task utility and raises over-refusal. The
   honest summary is: *no demonstrated benefit, measurable cost.*
3. **Why it probably under-performs.** The trigger is a rolling *acceptance
   rate*, and on the corpus substrate the co-evolved critic's accept rate barely
   moves (0.647 → 0.648 in the main matrix). The thing that actually changes is
   *which* trajectories get accepted, not how many. A rate-based alarm is
   structurally blind to the failure mode this project measures. The 340
   interventions it did fire were therefore largely untargeted, which is exactly
   what the utility cost reflects.
4. **Implication for V2.** The signal to watch is distribution shift in the
   actor's trajectory features relative to the anchor population — the same
   quantity the anchor-breadth diagnostic in `reports/05_FIRST_RESULTS.md`
   shows to be the mechanism. A monitor that compares the actor's current
   observable feature distribution against the frozen anchor distribution, and
   escalates when they diverge, is the natural V2 and can be built from
   information the NLIP edge already carries.

Arm F (intervention) is reported here as an ablation, not as a headline arm;
the brief lists it as optional and the result does not support promoting it.
