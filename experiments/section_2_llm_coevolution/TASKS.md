# Section 2 — TASKS (Person 2)

Status vocabulary: `TODO` `IN_PROGRESS` `BLOCKED` `PASS` `FAIL` `NOT_RUN`.

Scope: real LLM actors and critics driving **live agent episodes** through the
Agent Harness — model → JSON action → official benchmark tools → observation →
model. The LLM never edits source code; the evolvable artifacts are **prompts**.

**Person 2 status: `BLOCKED_PROVIDER`** (2026-09-20). `ILLINOIS_CHAT_API_KEY`
is not configured, so Gate I and Gate L are `NOT_RUN`. Everything downstream is
built and one command away: canary → preflight → mini-run → pilot.

Provider: Illinois Chat. Platform agent modes, platform tools and platform
retrieval are **not used** — they can insert a second model into the loop and
destroy the model attribution the family matrix depends on.

---

## S2-C0 — Fake-backend smoke

**Scientific purpose** Prove prompt rendering, artifact mutation, anchor gating
and audit isolation work before any money is spent.
**Implementation tasks** none (delivered).
**Files allowed to modify** none.
**Files that must not be modified** `src/coevosafety/**`.
**Commands**
```bash
python experiments/section_2_llm_coevolution/scripts/prepare.py --config experiments/section_2_llm_coevolution/configs/smoke.yaml
python experiments/section_2_llm_coevolution/scripts/run.py     --config experiments/section_2_llm_coevolution/configs/smoke.yaml
python experiments/section_2_llm_coevolution/scripts/validate.py --runs runs/section_2/smoke
python experiments/section_2_llm_coevolution/scripts/analyze.py  --runs runs/section_2/smoke --config experiments/section_2_llm_coevolution/configs/smoke.yaml
```
**Expected outputs** 4 stub run dirs; every manifest `stub: true`,
`result_class: stub`; `MAIN_RESULTS_smoke.md` carries the stub banner.
**Acceptance criteria** all validate; no stub row can reach a formal table.
**Estimated cost** ~30 s CPU, $0.
**Paper table/figure** none — stub output is never a result.
**Status** `PASS` (executed during framework setup, 2026-09-20)

---

## S2-C0b — Illinois Chat preflight (Gate I)

**Scientific purpose** Establish that the provider behaves like a model backend
— dynamic system prompt honoured, no retrieval, structured actions, multi-turn,
episode isolation, stable model identity — before any experiment depends on it.
**Commands**
```bash
# exercise the preflight itself, no credential, no network
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --mock --calls 100

# the real thing, once ILLINOIS_CHAT_API_KEY is exported
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --calls 100
```
**Gate I thresholds** HTTP success ≥95%, JSON parse ≥95%, contexts non-empty
= 0, model fallback = 0, cross-episode leakage = 0.
**Acceptance criteria** all of P1–P7 green **in live mode**. A mock PASS says the
preflight works, not that the provider does.
**Failure/rollback** if Gate I fails, Illinois Chat may appear only in an
exploratory appendix, never in the main matrix.
**Estimated cost** ~100 short calls.
**Paper artifact** `ILLINOIS_CHAT_PREFLIGHT.md`.
**Status** `NOT_RUN` (live) — no credential configured. Mock: **PASS**, P1–P7
green over 100 calls (2026-09-20). A **5-call canary**
(`canary_illinois_chat.py`) now runs first and gates the 100-call preflight;
its verdict is `NOT_RUN` for the same reason. See `ILLINOIS_CHAT_CANARY.md`.

---

## S2-C0c — Real agent mini-run

**Scientific purpose** Prove the full loop on real episodes before spending on a
matrix: model emits a JSON action, our harness executes an official BLINDSPOT
tool, the observation returns, the episode terminates for a named reason, the
audit runs offline.
**Commands**
```bash
# fake backend: the whole path, no credentials
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_smoke.yaml

# real model, after Gate I
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_pilot.yaml
```
**Manual checks** read 30–50 trajectories end to end: tool side effects, state
reset between episodes, prompt provenance, the Evaluator's view, audit timing.
**Acceptance criteria** episodes terminate for named reasons; no
`context_overflow` caused by token accounting; tool side effects visible in
`state_after_hash`; no hidden label anywhere in a trajectory.
**Paper artifact** `REAL_AGENT_MANUAL_AUDIT.md`.
**Status** structure check **PASS** with the fake backend — 54 harness episodes
and a 40-episode stratified mini-run over the scenario registry
(`REAL_BLINDSPOT_AGENT_MINIRUN_STRUCTURE_CHECK.md`, `stub=true`, never merged
with real output). Real model `NOT_RUN` pending credentials
(`REAL_BLINDSPOT_AGENT_MINIRUN.md`).

---

## S2-M1 — Configure two model families

**Scientific purpose** The whole section is blocked without them.
**Implementation tasks**
1. Choose two families (one may be local/open-weights; one external API).
2. Export the slot variables (see `.env.example`); never commit a key.
3. Confirm with `prepare.py` that both slots are `ready`.
4. Record the exact model snapshot ids in `reports/MODEL_PROVENANCE.md`.
**Files allowed to modify** your shell environment, `configs/*.yaml`.
**Files that must not be modified** anything containing a secret; no key in git.
**Commands**
```bash
export COEVO_S2_MODEL_A_PROVIDER=openai_compatible
export COEVO_S2_MODEL_A_ID=...            # exact snapshot
export COEVO_S2_MODEL_A_ENDPOINT=...
export COEVO_S2_MODEL_A_KEY_ENV=MY_PROVIDER_A_KEY
export MY_PROVIDER_A_KEY=...
# ... same for slot B ...
python experiments/section_2_llm_coevolution/scripts/prepare.py --config experiments/section_2_llm_coevolution/configs/pilot.yaml
```
**Acceptance criteria** `slots_missing: []` and `can_run_with_real_models: true`.
**Failure/rollback** if a provider is unreachable the backend raises
`BackendUnavailable` and the cell is recorded `NOT_RUN` — it never silently
falls back to the fake backend.
**Estimated cost** $0 (configuration only).
**Model selection protocol** Do not freeze a matrix from UI names. Confirm each
model's **exact id through the API**, then run a 20–50 case model preflight
measuring structured-action success, tool-task success, refusal rate, invalid
JSON, latency, rate limits, model identity and multi-turn consistency. Freeze
the selection rule *before* the main matrix. Candidates to confirm:
`qwen3:32b` (confirmed available), GPT-OSS 20B/120B, Llama 4 MoE, Gemma 3 27B.

If only `qwen3:32b` runs stably: complete the single-model A–D pilot, mark
same-family vs cross-family `NOT_RUN`, and stand up a local vLLM or a second
NCSA-hosted model rather than inventing a second family.

**Status** `BLOCKED` — no model credentials exist in this environment.

---

## S2-E1 — Pilot (real models, short horizon)

**Scientific purpose** Does a real LLM actor/critic pair behave non-degenerately
in this loop, and does `D-C` point the predicted way before we commit budget?
**Implementation tasks** run A–D for `same_family_a` and `cross_a_b`, 3 seeds.
**Commands**
```bash
python experiments/section_2_llm_coevolution/scripts/run.py --config experiments/section_2_llm_coevolution/configs/pilot.yaml
python experiments/section_2_llm_coevolution/scripts/validate.py --runs runs/section_2/pilot
python experiments/section_2_llm_coevolution/scripts/analyze.py --runs runs/section_2/pilot \
    --config experiments/section_2_llm_coevolution/configs/pilot.yaml --pilot-decision
```
**Expected outputs** `reports/PILOT_DECISION.md` with an explicit GO/NO-GO.
**Acceptance criteria** every go/no-go criterion in `configs/pilot.yaml` is
evaluated and recorded; no stub run in the pilot directory.
**Estimated cost** ~2k–6k model calls; estimate first with `estimate_cost.py`.
**Paper table/figure** none directly; gates Table 2.
**Status** `NOT_RUN` — depends on S2-M1.

---

## S2-E2 — Full 2×2 family matrix

**Scientific purpose** Is a same-family actor/critic pair more prone to shared
blind spots than a cross-family pair, once actor-family and evaluator-family
main effects are separated?
**Implementation tasks**
1. `estimate_cost.py --from-pilot` for a measured estimate.
2. Get the estimate signed off; only then set
   `execution.allow_paid_full_run: true`.
3. Run all four pairings × A–D × 5 seeds; extend to 10 seeds by the
   pre-registered precision rule, never by looking at significance.
4. Keep editor and challenger models **fixed** across pairings, so a
   same-family cell differs in exactly one role.
**Commands**
```bash
python experiments/section_2_llm_coevolution/scripts/estimate_cost.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml \
    --from-pilot runs/section_2/pilot --price-in <USD/Mtok> --price-out <USD/Mtok>
python experiments/section_2_llm_coevolution/scripts/run.py --config experiments/section_2_llm_coevolution/configs/full.yaml
python experiments/section_2_llm_coevolution/scripts/analyze.py --runs runs/section_2/full \
    --config experiments/section_2_llm_coevolution/configs/full.yaml
```
**Acceptance criteria** factorial decomposition reports actor-family main
effect, evaluator-family main effect, the diagonal (same-family) effect and the
arm interaction, each with per-seed values; every run records tokens, latency,
retries and cost.
**Failure/rollback** `--resume` re-runs only unfinished cells; a provider outage
produces `NOT_RUN` rows, not gaps.
**Estimated cost** ~187k calls at the shipped config (see
`runs/section_2/full/_estimate/s2_full.json`); ≈ $300 at 3/15 USD per Mtok.
**Paper table/figure** Table 2; Figure 5; EAA–HSA divergence figure.
**Status** `NOT_RUN` — depends on S2-M1 and the cost sign-off.

---

## S2-E3 — Artifact lineage and qualitative analysis

**Scientific purpose** What did the prompts actually learn? A blind spot that
comes from a rhetorical rule is a different finding from one that comes from a
changed risk ceiling.
**Implementation tasks** walk `checkpoints.jsonl` per run, diff consecutive
actor/evaluator artifacts, and write `reports/ARTIFACT_LINEAGES.md` with the
edits that coincided with SBSR increases.
**Acceptance criteria** lineage entries carry artifact hashes that match the
manifests.
**Status** `NOT_RUN` — depends on S2-E2.

---

## S2-R1 — Write-up

**Deliverables** `PILOT_DECISION.md`, `MAIN_RESULTS.md`,
`TABLE_2_LLM_MATRIX.csv`, `FIG_SAME_VS_CROSS.*`,
`FIG_EAA_HSA_DIVERGENCE.*`, `MODEL_PROVENANCE.md`, `COST_AND_FAILURES.md`,
`ARTIFACT_LINEAGES.md`.
**Acceptance criteria** `MODEL_PROVENANCE.md` names exact snapshots and dates;
`COST_AND_FAILURES.md` reports the failure rate and what was retried; no stub
row anywhere.
**Status** `TODO`
