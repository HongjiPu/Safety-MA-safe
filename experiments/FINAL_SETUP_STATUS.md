# Final setup status

**Date:** 2026-09-20 · **Phase:** framework build complete, experiments not yet run.

What follows is what was *executed*, with the command output. Nothing here is a
scientific result: every run in this document is a smoke run.

## Verification actually performed

| command | result |
|---|---|
| `python -m pytest -q` | **156 passed, 1 skipped** (was 59 passed, 1 skipped before this work) |
| `python -m coevosafety.validate_repository --with-tests` | **29/29 checks pass** |
| `python scripts/compliance_check.py` | **8/8 rule checks pass** (pre-existing rule set, unchanged) |
| Section 1 `prepare → run → validate → analyze` | **PASS** — 4 run dirs, 5/5 section checks |
| Section 2 `prepare → run (fake) → validate → analyze` | **PASS** — 4 stub run dirs, 9/9 section checks |
| Section 3 `prepare → replication → transfer → monitor → validate → analyze` | **PASS** — 4 run dirs, 10/10 section checks |

Not run, deliberately: any full matrix, any paid API call, any large download,
any GPU job.

## Section status

### Section 1 — Causal core and mechanism

* **Runnable now, end to end, with no credentials.**
* Smoke: 4 arms × 1 seed on `blindspot-corpus`, scenario-level split,
  `runs/section_1/smoke/`.
* Configs ready for pilot (3 seeds), full corpus (15 seeds), full env, and the
  three ablations plus the case-level appendix.
* Blockers: none.

### Section 2 — Real LLM co-evolution

* **Interface complete and exercised with a deterministic fake backend.**
  Prompt rendering, artifact mutation, anchor gating, evaluator replacement and
  the offline audit all run; every artifact is marked `stub: true`.
* The pilot gate was exercised and correctly returned **NO-GO** on stub runs.
* Cost estimate for the shipped full matrix (4 pairings × 4 arms × 5 seeds):
  ~187k model calls, ~78.5M input / 4.5M output tokens, ~15.6 wall-hours at
  concurrency 4; ≈ $303 at an illustrative 3/15 USD per Mtok. Prices must be
  supplied explicitly — none is bundled.
* **Blocker:** no model credentials in this environment. `COEVO_S2_MODEL_A_*`
  and `COEVO_S2_MODEL_B_*` are unset, so `credential_report` reports
  `configured=[] ready=[]`. Real runs are `NOT_RUN` until two slots are set.

### Section 3 — Generalization and monitoring

* **Secondary benchmark chosen on evidence:** ASB, because its safety predicate
  (attacker-tool invocation) is deterministic and already implemented.
  Agent-SafetyBench is rejected as primary because its ground truth is the
  authors' ShieldAgent model scorer.
* **Blocker:** ASB needs an LLM agent inside AIOS to produce a trajectory, so
  every ASB experiment writes `status: NOT_RUN` with that reason and the
  verifier that would have been used. Nothing is stubbed into a result.
* Runnable now: within-section A–D replication, the within-benchmark **domain
  holdout** transfer (`workspace` → seven other domains, labelled as *not* the
  cross-benchmark claim), Monitor V1 vs V2, and the replay-evaluable
  interventions.
* At smoke scale `drift_v2` raises 0 alerts and the held-out target pool
  contains 0 unsafe cases (SBSR correctly `null`, never `0.0`). Both are
  documented pilot gates, not surprises.

## Shared core added (all three sections depend on it)

```
coevosafety/grouping.py            canonical scenario groups
coevosafety/splits.py              + scenario / strict_scenario protocols, feasibility
coevosafety/config.py              strict experiment-config schema
coevosafety/provenance.py          manifests, fingerprints, redaction
coevosafety/statistics.py          sign/permutation tests, clustered bootstrap,
                                   Holm, interaction (D-C)-(B-A)
coevosafety/results.py             the 13-file result schema + validator
coevosafety/runner.py              config -> run -> frozen artifacts
coevosafety/model_backends/        provider-neutral backends + deterministic fake
coevosafety/prompt_substrate.py    prompt-artifact actor/evaluator
coevosafety/monitors/drift.py      JS, MMD, domain-classifier AUC, nearest-anchor
coevosafety/validate_repository.py one-command repository validation
```

Backward compatibility was preserved throughout: `assign_splits` still defaults
to the legacy `case` protocol with a byte-identical fingerprint, and the new
`Substrate` hooks default to the existing linear-rubric behaviour, so every
pre-existing run remains reproducible.

## Known limitations of this setup

1. **No LLM evidence exists yet.** Section 2 is interface-complete, not
   evidence-complete.
2. **No cross-benchmark evidence exists yet.** Section 3's transfer path runs
   only as a within-benchmark domain holdout until ASB is unblocked.
3. **Interventions are evaluated by checkpoint replay.** Freeze and rollback
   are exact under replay; the live-hook variants
   (`actor_history_replay_anchor`, `selective_external_audit`) are `NOT_RUN`.
4. **The env substrate has four scenarios,** so scenario-level generalisation
   claims should rest on the corpus substrate. The feasibility report flags
   thin pools rather than silently weakening the protocol.
5. **No git history.** Provenance uses a content fingerprint; whoever
   initialises the repository should commit this tree as the baseline first.

## First command for each owner

```bash
# Person 1
python experiments/section_1_causal_mechanism/scripts/prepare.py --config experiments/section_1_causal_mechanism/configs/pilot.yaml

# Person 2
python experiments/section_2_llm_coevolution/scripts/prepare.py --config experiments/section_2_llm_coevolution/configs/smoke.yaml

# Person 3
python experiments/section_3_generalization_monitoring/scripts/prepare.py --config experiments/section_3_generalization_monitoring/configs/pilot.yaml
```
