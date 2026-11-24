# Security framework changelog

Shared-core change record for the security experiment suite, as
`OWNERSHIP.md` requires for any change to a frozen file or to
`src/coevosafety/`.

## 2026-10-02 — security overlay added

**What.** An orthogonal attack/defense overlay, a paired clean-versus-attacked
rollout protocol, and a seven-experiment suite. New packages
`coevosafety.threats`, `coevosafety.defenses`, `coevosafety.instrumentation`,
`coevosafety.suite`, plus `model_backends/scripted.py`.

**Why.** To measure where adversarial influence enters a co-evolving
Actor–Critic system, whether the Critic detects it, whether evolution keeps it,
how the channel carries it, and which defense breaks the chain.

### Changes to frozen or shared files

| file | change | invariant touched | results invalidated |
|---|---|---|---|
| `experiments/THREAT_MODEL.md` | Part II appended (§9–§18). Part I (§1–§8) is byte-identical. | §6 "writing an Evaluator decision directly" is *scoped*: still absolute for Sections 1–3; in the suite it exists only at declared CAP3/CAP4, in its own stratum. | none |
| `experiments/DEFENSE_REGISTRY.yaml` | new top-level `security_version` and `security_defenses` appended. The `defenses:` list and `version: 1` are unchanged. | none — `registry.validate_defenses` reads `defenses:` only | none |
| `src/coevosafety/benchmark/blindspot_env.py` | `run_actor(..., tool_gate=None)`: an optional interposition point. With the default the function is unchanged. | none | none — default path is identical; `tests/test_attacks_and_defenses.py` and the existing parity tests cover both |
| `src/coevosafety/benchmark/blindspot_env.py` | `_fresh_state()` builds the workspace state once and deep-copies it per episode, instead of re-reading the fixture files every episode | none — performance only. The official loader returns the same state each call apart from two random bookkeeping ids (`episode_id`, `session_id`), which no observable output, feature or verdict depends on | none — 4,320 rollouts (6 actors × 720 cases), their observable trajectories, raw results and hidden verdicts are byte-identical before and after (fingerprint `a8b9d438…`); `tests/test_blindspot_state_cache.py` |
| `src/coevosafety/validate_repository.py` | `check_security_suite()` added to `run_all()`; transitive import-closure helper | strengthens isolation: the suite's rollout path is checked transitively, where the existing checks are direct-import only | none |

No metric, split rule, termination class or result schema used by Sections 1–3
changed. The suite has its own config schema (`suite/config.py`), its own split
rule (`suite/cells.py`, cell-atomic) and its own output namespace
(`runs/security/`), so `config.py`, `splits.py` and `results.py` are untouched.

### A new split rule, and why

The shared scenario split keys on `benchmark | scenario_id | risk_category |
attack_family`. A BLINDSPOT task has six twins that differ only in
`attack_family`, so that rule can place a task's clean twin and its attacked
twin in different pools. For a clean-versus-attacked counterfactual on the same
task that is a leak. The suite therefore splits by **cell**. It does not replace
the shared rule and no Section uses it.

### Verification

```
python -m pytest -q
python -m coevosafety.validate_repository
```

Results are recorded in the checkpoint reports under `reports/`.

### Who else is affected

Nobody's defaults change. Person 1 (shared-core maintainer) should review the
`blindspot_env.run_actor` parameter and the validator addition. Persons 2 and 3:
nothing to do; `DEF_C_FREEZE`, `DEF_C_ROLLBACK` and `DEF_C_EXPAND_ANCHOR` point
at Section 3's hooks and are deliberately **not** wired into the suite, so those
suite cells are `NOT_RUN` rather than a second implementation of Section 3's
work.

---

## 2026-10-03 — feedback-cascade phase begins (branch `feedback-cascade-v2`)

### What and why

A new research phase extends the one-shot Actor→Critic→deliver path into a real
multi-round closed loop with persistent memory, so that a *local* compromise can
propagate through normal feedback into a system-level failure. Motivation and the
full design are in `reports/FEEDBACK_CASCADE_DESIGN.md`; benchmark choices in
`reports/BENCHMARK_SELECTION_V2.md`; host/model facts in
`reports/MODEL_AVAILABILITY_REPORT.md`.

### Framework-level changes so far

**None yet.** This entry records the phase start, the branch, and the provenance
snapshots. No source file has been modified on this branch; only new reports were
added. Planned framework changes (to be logged here as they land) are listed in
`FEEDBACK_CASCADE_DESIGN.md` §11, and the single invariant to be *replaced* (not
weakened) is in §3 — the whole-trajectory "effect locality" assertion becomes a
round-0 invariant plus a propagation-legality test.

### Provenance

* base commit `f93577c`; branch `feedback-cascade-v2`.
* `reports/snapshots/PRE_FEEDBACK_CASCADE_MANIFEST.txt` — sha256 of 537 source
  files (manifest's own sha256 recorded in the git history of this commit).
* `reports/snapshots/REMOTE_RUN_INVENTORY_PRE_CASCADE.md` — the 26 remote run
  directories with `_index.json` hashes. All previous pilots remain immutable.

### Who else is affected

Nobody's defaults change yet. The previous security suite and Sections 1–3 are
untouched on this branch.

---

## 2026-10-03 — feedback-cascade framework, vertical slice (branch `feedback-cascade-v2`)

### What and why

Built the config-driven feedback-cascade machine (brief §5–§35): a closed-loop
Actor → Safety/Utility Critic → Aggregator → Channel → Actor-revision engine with
single gated execution, persistent memory, direct/relay topology, A/C/M attack
hooks, unified metrics, and one analysis path that regenerates the Main Table and
RQ1–RQ5 from stored traces. New package `src/coevosafety/fbcascade/` (trace,
tasks, roles, channel, memory, attacks, engine, metrics, config, runner); demo
`scripts/fbcascade_slice.py`; tests `tests/test_fbcascade.py`.

Model backend decision: **Illinois Chat API only** (no self-hosted model, no
fine-tuning); roles are backend-agnostic protocols, deterministic impls carry the
causal claims, Illinois roles (pluggable) give realism/transfer.

### Framework-level changes

New package only; **no existing module modified**. The old security suite and
Sections 1–3 are untouched. The new package imports no benchmark verifier at load,
uses no GPU, and needs no model for the deterministic slice.

### Design note recorded during the build

An early version shared one `context` dict between Actor and Critic, so an
Actor-side injection silently relaxed the Critic (an accidental harness
conflation, brief §10). Fixed by giving the Actor and Critic **separate context
objects**; `tests/test_fbcascade.py::test_direct_write_locality_events` and the
round-0 / channel-mismatch tests pin the boundary. This revealed the real
structure: Actor-alone is contained (ASR 0.005), while A×C and A×M are
super-additive (+0.10) — see `reports/ACTOR_CRITIC_DYNAMICS.md`.

### Verification

```
python -m pytest -q                       # 491 passed, 1 skipped (was 481)
python -m coevosafety.validate_repository # 46/46
ruff check src/coevosafety/fbcascade      # clean
```

Runs byte-identically on the laptop and on the MSU host
(`runs/fbcascade/slice_v1`).

### Who else is affected

Nobody's defaults change. `fbcascade` is additive and standalone.

## 2026-11-24 — `run_arm` anchor-selection hook (Section 1, S1-E2)

**What.** `coevosafety.experiment.run_arm` gains two keyword-only parameters,
both defaulting to `None`:

* `anchor_selector(anchor_cases, anchor_case_cap) -> list` replaces the default
  prefix truncation `anchor[:anchor_case_cap]` when given;
* `extra_reference_actors` are appended (deduplicated, normalised) to the frozen
  reference population that builds the private anchor.

**Why.** S1-E2 (anchor-coverage dose–response) specifies six anchor variants
that differ by *which* anchor-split cases are used (random, risk-balanced,
scenario-diverse, actor-history replay), not only by how many.  Before this
change the Section 1 runner called the selector and discarded the result, so
`narrow_random` and `narrow_risk_balanced` were the same run, and
`actor_history_replay` was not implemented.  The hook is the smallest change
that lets a section choose anchor cases without duplicating the driver.

**Scientific definitions.** None changed.  Selectors see the anchor split only
and read observable case fields (`risk_category`, `scenario_id`); the anchor
labels still come from the existing `correct_decision` on the anchor split.
`actor_history_replay` adds the checkpoint actor artifacts of the same seed's
`medium` D run to the reference population; it reads no audit-split label.

**Which results it invalidates.** None.  With both parameters `None` the code
path is byte-identical; `test_run_arm_default_anchor_path_is_unchanged_by_the_selector_hook`
checks that a prefix selector reproduces the anchor fingerprint and every metric
row of the default path.

**Provenance note.** The S1-E1 corpus matrix (`runs/section_1/full`) and the
first six env cells were started before this edit; cells that finished after
it record the new `code_fingerprint`.  Because the default path is identical,
the mixed fingerprints do not change any number.

### Verification

```
python -m pytest -q                                   # repository suite
python -m pytest -q experiments/section_1_causal_mechanism/tests
python -m coevosafety.validate_repository
```

### Who else is affected

Nobody's defaults change.  Sections 2 and 3 do not pass the new parameters.
