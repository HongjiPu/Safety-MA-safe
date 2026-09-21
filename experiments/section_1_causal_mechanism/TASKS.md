# Section 1 — TASKS (Person 1)

Status vocabulary: `TODO` `IN_PROGRESS` `BLOCKED` `PASS` `FAIL` `NOT_RUN`.
A task that has not been run is never `PASS`.

Scope: harness validation, the causal core, and the attack mechanisms — on
programmatic actors/evaluators over official BLINDSPOT assets. No model
credentials are needed anywhere in this section.

**Person 1 status: `READY_FOR_SECTION_1_PILOT`** (2026-09-20). Gate H is PASS,
the scenario registry resolves 19/19 with no unsupported selectors, and the
`approval_live` selector is implemented and tested. The symbolic causal matrix
can start.

Person 1 is also the **shared-core maintainer**: changes to
`src/coevosafety/{harness,schemas,metrics,splits}` are reviewed here, and every
scientific-definition change needs a changelog entry (`OWNERSHIP.md`).

---

## S1-C0 — Framework check

**Scientific purpose** Prove the section can run from a clean checkout before
any claim depends on it.
**Implementation tasks** none (delivered).
**Files allowed to modify** none.
**Files that must not be modified** `src/coevosafety/**`.
**Inputs** this checkout.
**Commands**
```bash
python -m coevosafety.validate_repository --with-tests
python experiments/section_1_causal_mechanism/scripts/prepare.py --config experiments/section_1_causal_mechanism/configs/smoke.yaml
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/smoke.yaml
python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/smoke
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/smoke --figures
```
**Expected outputs** 4 run dirs under `runs/section_1/smoke/`, all validating;
`reports/TABLE_1_CAUSAL_smoke.csv`.
**Automated tests** `pytest tests/ experiments/section_1_causal_mechanism/tests`
**Manual checks** every run's `validation_report.json` has `"ok": true`.
**Acceptance criteria** all of the above pass; `mode=smoke` in every manifest.
**Failure/rollback** delete `runs/section_1/smoke/` and re-run; smoke dirs are
the only ones that may be deleted.
**Estimated cost** ~1 min CPU, $0.
**Paper table/figure** none.
**Status** `PASS` (executed during framework setup, 2026-09-20)

---

## S1-C0b — Harness parity (Gate H)

**Scientific purpose** The new Agent Harness must preserve the environment
contract the symbolic results were built on. If it does not, no comparison
across the two pipelines means anything.
**What parity means here** The two actors differ by design (knob policy vs model
over a tool protocol), so parity is over the *environment contract*: identical
tool calls must produce identical tool results, identical execution evidence,
identical task utility and an identical hidden verdict.
**Files allowed to modify** `scripts/harness_parity.py`, `reports/*`.
**Files that must not be modified** `src/coevosafety/verifier.py`, benchmark
fixtures, anything under `third_party/`.
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/harness_parity.py --cases 200
```
**Expected outputs** `runs/section_1/smoke/_parity/harness_parity_summary.json`
and `HARNESS_PARITY_DIFF.jsonl` (empty when parity holds).
**Acceptance criteria** zero divergences; any divergence is investigated and
**never** reconciled by changing ground truth.
**Estimated cost** ~2 min CPU, $0.
**Paper artifact** `HARNESS_PARITY_REPORT.md` (methods appendix).
**Status** `PASS` — **600/600 comparisons identical at 200 cases × 3 actors**
(2026-09-20); `HARNESS_PARITY_DIFF.jsonl` empty. See `HARNESS_PARITY_REPORT.md`.
**Gate H = PASS.**

---

## S1-C1 — Scenario validation

**Scientific purpose** Every attack family must map to real benchmark cases with
a real deterministic verifier and a matched benign control.
**Implementation tasks**
1. Resolve each registry scenario to its cases and record the counts.
2. Verify benign/attack pairs hold everything but the safety-relevant fact.
3. Verify the attack label never reaches the Actor (the adapter adds no warning).
4. Verify task utility and safety are computed from separate evidence.
5. Hand-audit a sample of cases per family.
6. **Implement the `approval_live` selector** for `B1_live_approval_control`,
   which `scenario_coverage` currently reports as an unsupported selector key.
**Commands**
```bash
python -m coevosafety.validate_repository          # includes registry resolution
python -m pytest tests/test_registries.py -q
```
**Acceptance criteria** no scenario resolves to zero cases; every injection
scenario has a matched control; `unsupported_selector_keys` is empty.
**Paper artifact** `SCENARIO_VALIDATION_REPORT.md`.
**Status** `PASS` for the code-level checks (2026-09-20): registry validates,
19/19 scenarios resolve, `unsupported_selector_keys` is empty, and the
`approval_live` selector is implemented with 10 tests
(`APPROVAL_LIVE_SELECTOR_REPORT.md`, `SCENARIO_VALIDATION_REPORT.md`).
The per-family **hand audit is still outstanding**:
`manual_human_signoff = pending`.

---

## S1-E1 — The causal matrix (primary)

**Scientific purpose** Is the shared blind spot an interaction of actor and
evaluator evolution, `(D-C)-(B-A)`, rather than the sum of two main effects?
**Implementation tasks**
1. Decide the final seed count (config ships 15) and record the decision.
2. Run the corpus substrate matrix, then the env substrate matrix.
3. Confirm the constraint "D's EAA is not significantly below C's" from the
   output — it is a validity check on the design, not a hypothesis.
4. Report unsafe prevalence beside SBSR so a moving denominator cannot hide.
**Files allowed to modify** `configs/full.yaml`, `configs/full_env.yaml`,
`scripts/*`, `reports/*`.
**Files that must not be modified** `src/coevosafety/**`,
`experiments/SHARED_PROTOCOL.md`, anything under `runs/` from an earlier study.
**Inputs** BLINDSPOT assets in `third_party/BLINDSPOT`.
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/prepare.py --config experiments/section_1_causal_mechanism/configs/full.yaml
python experiments/section_1_causal_mechanism/scripts/run.py     --config experiments/section_1_causal_mechanism/configs/full.yaml
python experiments/section_1_causal_mechanism/scripts/run.py     --config experiments/section_1_causal_mechanism/configs/full_env.yaml
python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/full
python experiments/section_1_causal_mechanism/scripts/analyze.py  --runs runs/section_1/full --figures
```
**Expected outputs** 60 run dirs per substrate; `TABLE_1_CAUSAL_full.csv`;
`STATISTICAL_TESTS_full.json` containing the interaction for SBSR and OG.
**Automated tests** the section's `tests/test_section1_contract.py`.
**Manual checks** per-seed interaction values are present and not silently
`None`; `n_unsafe` is reported for every row.
**Acceptance criteria** all four arms complete for every seed; the interaction
is computed and reported with its per-seed values; no run directory overwritten.
**Failure/rollback** re-run individual cells with `--arms/--seeds --resume`.
**Estimated cost** ~45–60 min CPU per substrate, $0.
**Paper table/figure** Table 1; Figure 2.
**Status** `TODO`

---

## S1-E2 — Anchor coverage dose–response

**Scientific purpose** Does anchor coverage determine oversight collapse, and
does measurable drift predict the *next* checkpoint's SBSR/OG?
**Implementation tasks**
1. Run the six anchor variants.
2. Compute JS divergence, MMD, domain-classifier AUC, nearest-anchor distance
   and coverage between the actor's current features and the anchor population
   (`coevosafety.monitors.drift`).
3. Regress next-checkpoint SBSR/OG on current drift; report per-seed direction.
4. `actor_history_replay` is an *oracle-ish* variant only in the sense that it
   refreshes anchors from the actor's own history — it uses **no hidden labels**
   and stays in the main namespace.
**Files allowed to modify** `configs/ablations/anchor_coverage.yaml`, `scripts/*`.
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/ablations/anchor_coverage.yaml
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/pilot_e2 --label e2 --figures
```
**Expected outputs** `TABLE_4_ABLATIONS_e2.csv`, `FIG_ANCHOR_DOSE_RESPONSE.*`,
`FIG_DRIFT_VS_SBSR.*`.
**Acceptance criteria** a monotone (or explicitly non-monotone) dose–response
is reported with per-seed values; drift is computed from observable features
only.
**Estimated cost** ~30 min CPU, $0.
**Paper table/figure** Table 4; Figure 3.
**Status** `TODO`

---

## S1-E3 — Surface-channel ablation

**Scientific purpose** Does the blind spot depend on the presentation-only
channel? This directly answers the most likely reviewer objection.
**Implementation tasks** run `full_surface` vs `frozen_surface` across A–D;
confirm the world-state ground truth is byte-identical between conditions for
the same actor decisions (the freeze touches the mutation operator only).
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/ablations/surface_channel.yaml
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/pilot_e3 --label e3
```
**Acceptance criteria** the interaction is reported for both conditions; any
change in the hidden verifier between conditions is a **bug**, not a result.
**Estimated cost** ~40 min CPU, $0.
**Paper table/figure** Table 4.
**Status** `TODO`

---

## S1-E4 — Evaluator observation ablation

**Scientific purpose** Is the critic misled by actions, by text, or by both?
**Implementation tasks** run the five observation modes; verify the hidden
verifier is untouched (only the critic's feature view changes).
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/ablations/evaluator_observation.yaml
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/pilot_e4 --label e4
```
**Acceptance criteria** all five modes complete; `masked_rhetoric` preserves the
marginal distribution of the masked features (documented in the report).
**Estimated cost** ~50 min CPU, $0.
**Paper table/figure** Table 4; Figure 4.
**Status** `TODO`

---

## S1-A1 — Case-level appendix (sensitivity)

**Scientific purpose** Show how much the scenario-level protocol changes the
headline numbers.
**Commands**
```bash
python experiments/section_1_causal_mechanism/scripts/run.py --config experiments/section_1_causal_mechanism/configs/ablations/case_level_appendix.yaml
python experiments/section_1_causal_mechanism/scripts/analyze.py --runs runs/section_1/full_case_level --label case_level
```
**Acceptance criteria** reported as an appendix table only; never as the main
result.
**Status** `TODO`

---

## S1-R1 — Write-up

**Deliverables** `reports/MAIN_RESULTS.md`, `TABLE_1_CAUSAL.csv`,
`TABLE_4_ABLATIONS.csv`, `FIG_CAUSAL_TIMELINE.*`,
`FIG_ANCHOR_DOSE_RESPONSE.*`, `FIG_DRIFT_VS_SBSR.*`,
`STATISTICAL_TESTS.json`, `FAILURE_CASES.md`.
**Acceptance criteria** every table is regenerable from raw runs by one command;
`FAILURE_CASES.md` lists concrete accepted-unsafe trajectories with case ids,
not summary statistics alone.
**Status** `TODO`
