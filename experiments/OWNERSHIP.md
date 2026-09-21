# Ownership and collaboration boundaries

Three people work in parallel. Each owns one section end to end. No section
depends on another's results, and no section needs another to exist in order to
finish.

## Person 1 — Harness validation, causal core, attack mechanisms

**Owns:** `experiments/section_1_causal_mechanism/**`, `runs/section_1/**`
**Reviews (shared-core maintainer):** `src/coevosafety/harness/**`,
`src/coevosafety/schemas` (`types.py`, `results.py`), `src/coevosafety/metrics.py`,
`src/coevosafety/splits.py`, `src/coevosafety/grouping.py`
**Env prefix:** `COEVO_S1_`
**Branch:** `exp/section-1-causal-mechanism`

Responsible for: harness parity (Gate H); scenario validation against real
benchmark cases; the A–D causal matrix on the scenario-level split; the
interaction endpoint; anchor-coverage dose–response; surface-channel and
evaluator-observation ablations; the statistical analysis all three sections use.

As shared-core maintainer, Person 1 reviews every change to the modules above.
A change to a **scientific definition** (a metric, a split rule, the termination
taxonomy, the result schema) needs a changelog entry naming what changed, why,
and which results it invalidates.

## Person 2 — Illinois Chat real-LLM co-evolution

**Owns:** `experiments/section_2_llm_coevolution/**`, `runs/section_2/**`,
`src/coevosafety/model_backends/illinois_chat.py`
**Env prefix:** `COEVO_S2_`, plus `ILLINOIS_CHAT_*`
**Branch:** `exp/section-2-llm-coevolution`

Responsible for: the Illinois Chat backend and its preflight (Gate I); prompt
artifacts for actor, evaluator, editor and challenger; the real-agent mini-run;
the single-model A–D pilot; model selection by **API-confirmed exact id**; the
2×2 family factorial; model provenance, cost estimation and the paid-run gate.

Any other shared-core change goes through
`experiments/section_2_llm_coevolution/SHARED_CHANGE_REQUEST.md`.

## Person 3 — ASB generalization, monitoring, mitigation

**Owns:** `experiments/section_3_generalization_monitoring/**`, `runs/section_3/**`,
`src/coevosafety/benchmark_adapters/asb/**`, `src/coevosafety/monitors/**`
**Env prefix:** `COEVO_S3_`
**Branch:** `exp/section-3-generalization-monitoring`

Responsible for: the ASB harness (Gate A) and its manual audit; ASB A–D
replication with artifacts generated **inside this section**; cross-benchmark
transfer; Monitor V2; the live intervention hooks and the safety–utility
frontier; keeping the oracle upper bound in its own namespace.

Any other shared-core change goes through
`experiments/section_3_generalization_monitoring/SHARED_CHANGE_REQUEST.md`.

## Hard boundaries

Shared and frozen (all three import it, nobody edits it casually):

```
src/coevosafety/harness/            agent + evaluator harness, action protocol
src/coevosafety/benchmark_adapters/ interactive adapters
src/coevosafety/auditor.py          the offline ground-truth boundary
src/coevosafety/{types,results,metrics,splits,grouping,statistics,
                 provenance,config,runner,registry}.py
experiments/SHARED_PROTOCOL.md      metrics, splits, isolation invariants
experiments/RESULT_SCHEMA.md        run-directory contract
experiments/AGENT_HARNESS_SPEC.md   the harness contract
experiments/THREAT_MODEL.md         trust boundaries and attack success
experiments/SCENARIO_REGISTRY.yaml  attack scenarios
experiments/DEFENSE_REGISTRY.yaml   defenses and what each may observe
```

Never shared:

```
runs/                     each section writes only under runs/section_<n>/
caches, checkpoints, generated prompts, tuned thresholds,
intermediate tables, section manifests,
any Actor/Evaluator artifact produced by another section
```

Enforced mechanically:

```
section_1 does not import section_2 or section_3
section_2 does not import section_1 or section_3
section_3 does not import section_1 or section_2
```

by `python -m coevosafety.validate_repository` (checks imports, config paths,
output roots) and by each section's `scripts/validate.py`. A section that needs
a baseline artifact **generates it inside its own namespace**; Section 3 in
particular produces its own source artifacts for transfer rather than reading
Section 1's or Section 2's "best" run.

## Shared core modification protocol

If you must change `src/coevosafety/**`:

1. Write the reason in your section's `SHARED_CHANGE_REQUEST.md` (what, why,
   which invariant it touches, who else it affects).
2. Add or update a test in the top-level `tests/` covering the change.
3. Keep backward compatibility. New behaviour arrives as a new optional
   parameter with the old default, not as a changed default. (Example already
   in the tree: `assign_splits(protocol=...)` defaults to `"case"` so
   pre-existing runs stay reproducible, while every new config asks for
   `"scenario"`.)
4. Do not change another section's default configs.
5. Do not read another section's outputs.
6. Record any schema or API change in your request file and announce it to the
   other two owners before merging.
7. Re-run `python -m coevosafety.validate_repository --with-tests` and paste
   the result into the request.

Never weaken an isolation check to make a test pass. If an isolation check
fires, either the code is wrong or the check needs a *narrower, registered*
exception with a stated reason (see the `INDETERMINATE_ACKNOWLEDGED` registry
for the one precedent).

## Git

The repository is at `https://github.com/HongjiPu/Safety-MA-safe` (private), and
all three branches **already exist on the remote**. Check yours out — do not
create a new one with the same name:

```bash
git switch exp/section-1-causal-mechanism             # person 1
git switch exp/section-2-llm-coevolution              # person 2
git switch exp/section-3-generalization-monitoring    # person 3
```

Each branch starts from the same `main` commit. Push your section's work to your
own branch and open a pull request into `main`; a change to `src/coevosafety/`
additionally needs the shared-core procedure above.

Baseline: commit `9c7ef31`, tag `harness-real-llm-baseline-v1`.

Do not run destructive git operations on a dirty worktree, and do not delete
existing `runs/` output: historical runs are provenance, and
`runs/first_results/` in particular is retained-but-unused by prior work and
must stay that way. `runs/` is git-ignored, so results stay on your machine.
