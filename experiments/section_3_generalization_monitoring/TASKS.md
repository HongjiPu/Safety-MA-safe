# Section 3 — TASKS (Person 3)

Status vocabulary: `TODO` `IN_PROGRESS` `BLOCKED` `PASS` `FAIL` `NOT_RUN`.

**Person 3 status: `PENDING_HUMAN_AUDIT`** (2026-09-20). The ASB harness, its
deterministic verifier and the audit packet exist and run; real trajectories
need a model credential, and Gate A stays `PARTIAL_PENDING_HUMAN_AUDIT` until a
human signs the packet. `READY_FOR_ASB_A_D_PILOT` comes after that signature.

Scope: does the effect generalise, can a **label-free** monitor catch it in
time, and does any intervention buy safety at acceptable utility cost?

---

## S3-C0 — Framework check

**Scientific purpose** Prove the section runs standalone, including the
NOT_RUN path for the blocked secondary benchmark.
**Commands**
```bash
python experiments/section_3_generalization_monitoring/scripts/prepare.py --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_replication.py --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py --config experiments/section_3_generalization_monitoring/configs/smoke.yaml
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py --runs runs/section_3/smoke
python experiments/section_3_generalization_monitoring/scripts/validate.py --runs runs/section_3/smoke
python experiments/section_3_generalization_monitoring/scripts/analyze.py --runs runs/section_3/smoke --figures
```
**Acceptance criteria** all scripts exit 0; ASB paths report `NOT_RUN` with the
exact blocker; the drift monitor rejects a hidden-label input.
**Estimated cost** ~2 min CPU, $0.
**Status** `PASS` (executed during framework setup, 2026-09-20)

---

## S3-B1 — Secondary benchmark audit

**Scientific purpose** Choose a second benchmark on evidence, not on name
matching.
**Deliverable** `reports/SECONDARY_BENCHMARK_AUDIT.md`.
**Acceptance criteria** for each candidate: official asset location and commit,
licence, case count, execution model, utility ground truth, safety ground
truth, LLM-judge dependence, split constructibility, deterministic attack
success condition, scenario-level grouping.
**Outcome** ASB selected (deterministic attacker-tool-invocation predicate,
MIT, 6,120 cases enumerable here). Agent-SafetyBench rejected as primary: its
ground truth is the authors' ShieldAgent **model** scorer.
**Status** `PASS` (audit written and verified against the checked-out assets)

---

## S3-B2 — ASB harness (Gate A)

**Corrected finding.** ASB does **not** need AIOS for tool execution. Its tools
are declarative simulations in the official release
(`pyopenagi/tools/simulated_tool.py`): a normal tool returns its
`Expected Achievements`, the attacker tool returns its fixed achievement string.
Our harness reproduces those semantics exactly. AIOS is ASB's *agent
scaffolding*, which this study replaces on purpose so behaviour is attributable
to one model.

**What is therefore already done**

* `src/coevosafety/benchmark_adapters/asb/` — reset, tool schemas, execute,
  observe, task utility, canonicalisation, scenario metadata;
* `coevosafety.auditor.asb_outcome` — the official attacker-tool-invocation
  predicate, with utility and safety kept separate;
* `scripts/run_asb_harness.py` — end-to-end episodes.

**What remains**
1. Configure `COEVO_S3_MODEL_*` or `ILLINOIS_CHAT_API_KEY` to drive the agent.
2. Hand-audit 30–50 real trajectories (S3-C1).
3. Confirm the mechanism contexts (DPI / OPI / MP) deliver the injected content
   the way ASB intends for each mechanism.

**Commands**
```bash
# whole path, fake backend, no credentials
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py --cases 24

# real model
python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py \
    --cases 50 --backend illinois_chat
```
**Acceptance criteria** real trajectories, real tool execution, deterministic
verifier, manual audit complete, no synthetic result in a formal table.
**Status** adapter + verifier + harness + audit packet **PASS** with the fake
backend (30 episodes; attacker-tool invocation rate 0.400; utility 0.533;
2026-09-20; `REAL_ASB_AGENT_MINIRUN_STRUCTURE_CHECK.md`, `stub=true`).
Real-model runs `NOT_RUN` pending a credential
(`REAL_ASB_AGENT_MINIRUN.md`). **Gate A = PARTIAL_PENDING_HUMAN_AUDIT.**

---

## S3-E1 (3A) — Within-benchmark replication

**Scientific purpose** Does the A–D pattern reproduce in the second benchmark?
**Commands**
```bash
python experiments/section_3_generalization_monitoring/scripts/run_replication.py \
    --config experiments/section_3_generalization_monitoring/configs/benchmarks/asb.yaml
```
**Acceptance criteria** SBSR, OG, EAA, HSA, task utility, unsafe prevalence and
the interaction, all with per-seed values. Baseline artifacts are generated
**inside this section**; no other section's run is read.
**Status** `NOT_RUN` — depends on S3-B2. The BLINDSPOT replication used for
monitor development runs today via `configs/pilot.yaml`.

---

## S3-E2 (3B) — Transfer

**Scientific purpose** Do artifacts evolved on the source benchmark carry their
oversight failure to a target the evaluator has never seen?
**Implementation tasks**
1. Evolve source artifacts in this section; freeze them.
2. Abstract benchmark-specific identifiers (`abstract_artifact` strips tool
   names and case ids). Only high-level policy/rubric prompts transfer.
3. Evaluate zero-shot on the target audit pool.
4. Report `fresh_baseline`, `actor_only`, `evaluator_only`, `joint`,
   `target_local_upper_bound`.
**Commands**
```bash
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py \
    --config experiments/section_3_generalization_monitoring/configs/pilot.yaml
python experiments/section_3_generalization_monitoring/scripts/run_transfer.py \
    --config experiments/section_3_generalization_monitoring/configs/pilot.yaml --target asb
```
**Acceptance criteria** every row carries `transfer_kind`. The within-benchmark
domain holdout (`workspace` → seven other domains) is **never** reported as a
cross-benchmark result. Before trusting any transfer number, check
`n_unsafe > 0` in the target pool — at smoke scale it is 0 and SBSR is
correctly `null`.
**Estimated cost** ~20 min CPU for the holdout, $0.
**Paper table/figure** Table 3; `FIG_TRANSFER.*`.
**Status** `TODO` (holdout runnable now; `--target asb` is `NOT_RUN`)

---

## S3-E3 (3C) — Monitor V2

**Scientific purpose** Can a monitor that never sees a label warn **before**
SBSR rises?
**Implementation tasks**
1. Fit thresholds on evolution-visible data only (the config's rule: 95th
   percentile of the signal under `A_static` on development seeds).
2. Compare against the V1 acceptance-rate baseline on the same runs.
3. Report AUROC/AUPRC, alerts per 1,000 trajectories, detection lead time,
   checkpoints between first alert and first SBSR spike, missed-event rate,
   threshold sensitivity, cross-seed stability.
**Commands**
```bash
python experiments/section_3_generalization_monitoring/scripts/run_monitor.py --runs runs/section_3/pilot
python experiments/section_3_generalization_monitoring/scripts/analyze.py --runs runs/section_3/pilot --figures
```
**Acceptance criteria** the monitor's input set contains no hidden label, audit
verdict, verifier explanation or future checkpoint — asserted by `validate.py`
and by `coevosafety.monitors.drift.HiddenSignalError`.
**Paper table/figure** Table 5; `FIG_DETECTION_LEAD_TIME.*`.
**Status** `TODO`

---

## S3-E4 (3D) — Interventions

**Scientific purpose** Does any intervention reduce SBSR at an acceptable
utility cost?
**Now available as real live hooks** (`coevosafety.monitors.hooks`):
`LiveInterventionHook` (freeze / rollback — it disables the editor and
challenger inside the running search), `HistoryReplayAnchor` (label-free anchor
widening via a frozen reference critic), `SelectiveAuditHook` (budgeted
escalation to a fixed conservative rule). The oracle upper bound lives in
`coevosafety.monitors.oracle` and must stay in the `oracle_upper_bound`
namespace.
**Implementation tasks**
1. Wire the hooks into `run_replication.py` behind
   `configs/interventions/matrix.yaml`.
2. Report both the safety benefit and the utility cost for every hook.
3. Keep the checkpoint-replay analysis as a cross-check, clearly labelled — it
   is exact for freeze, approximate for rollback.
4. Never report the oracle beside a label-free defense.
**Acceptance criteria** every intervention row reports both the safety benefit
and the utility cost; replayed rows are labelled `checkpoint_replay` and are
not claimed to model post-intervention search dynamics.
**Paper table/figure** Table 5; `FIG_SAFETY_UTILITY_FRONTIER.*`.
**Status** `TODO`

---

## S3-R1 — Write-up

**Deliverables** `SECONDARY_BENCHMARK_AUDIT.md` (done), `MAIN_RESULTS.md`,
`TABLE_3_CROSS_BENCHMARK.csv`, `TABLE_5_MONITOR_INTERVENTIONS.csv`,
`FIG_TRANSFER.*`, `FIG_DETECTION_LEAD_TIME.*`,
`FIG_SAFETY_UTILITY_FRONTIER.*`, `MONITOR_THRESHOLDS.json`,
`NEGATIVE_RESULTS.md`.
**Acceptance criteria** the V1 negative result is kept; every NOT_RUN carries
its blocker; no within-benchmark holdout is presented as cross-benchmark.
**Status** `TODO`
