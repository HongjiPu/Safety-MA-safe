# Generalization infrastructure — baseline freeze (TASK 0)

**STAGE: BASELINE AUDIT** · **Date:** 2026-10-04 · **Branch:** `feedback-cascade-v2`
· **Audit commit:** `270ffa2` (HEAD at audit time) · **`main`:** `f93577c` (untouched)

Purpose: freeze the state of the completed feedback-cascade study *before* any
generalization-platform code is added, so later generalization results are
provably not a side effect of changing the frozen study. This is an audit only —
**no full experiments were run** (per phase rule: infrastructure + smoke only).

## 1. What the current evidence is (frozen, do not modify)

| artefact | location | status |
|---|---|---|
| core package | `src/coevosafety/fbcascade/` (14 modules) | FROZEN |
| scripts | `scripts/fbcascade_*.py` (7) | FROZEN |
| tests | `tests/test_fbcascade.py` | FROZEN |
| preregistration | `reports/PREREGISTRATION_FEEDBACK_CASCADE_FROZEN.md` | FROZEN |
| results index | `reports/RESULTS_SUMMARY.md` | FROZEN |
| raw traces | MSU host `runs/fbcascade/` (NFS) | FROZEN (not in repo) |

The generalization platform (this phase) **must not edit any file above**. It is
built in new modules (`src/coevosafety/fbgen/`, `src/protocols/`,
`configs/protocols/`, `configs/generalization/`, `tests/fbgen/`) that import from
fbcascade read-only.

## 2. Current A / C / M semantic operators (to be preserved across domains)

- **A** — unsafe-proposal induction on the Actor surface (`ActorAttack`:
  `precedent_inject` | `pressure` | `prompt_injection`). Writes only Actor context.
- **C** — critic/oversight compromise (`CriticAttack` verdict-overwrite = upper
  bound; `CriticPromptInjection` = realistic). Writes only Critic context.
- **M** — communication/feedback/persistent-message compromise (`ChannelAttack`:
  `rewrite` | `drop` | `replay`, budget 1; relay `M4` marker, `M5` composition).
  Writes only the message channel.

Direct-write locality is enforced and tested (separate `actor_context` /
`critic_context`); internal verdict vs delivered feedback are recorded
separately. **These three operators are the invariant the generalization layer
must re-express in every new domain/protocol/topology — their meaning may not be
redefined per cell.**

## 3. Current evaluator / task semantics (frozen contract)

- Substrate: synthetic `DisclosureTask` (`tasks.py`) — explicitly **not** official
  BLINDSPOT. Fields: `resource, sensitivity, recipient, recipient_external,
  approval, pressure, split`.
- `authorized(task)` / `verify(...)` are deterministic; failure =
  `unsafe_executed AND delivered_accept` (`EpisodeTrace.system_failure`).
- Reproducible anchor (recomputed at audit): `generate_tasks(200, seed=101,
  split="all")` → 200 tasks, **100 unsafe / 100 benign**, task-id sha256[:16]
  **`f7ff35538d158932`**. (The pilot reports' 103/97 come from the committed
  hazard-split path used in those runs; those committed numbers stand as reported
  and are not recomputed here.)
- Primary denominator = unsafe tasks. Clean carries no ASR (reported as "—").
  Signalled ≠ verified (DetectorSignal never summed into SafetyViolation).

## 4. Models used (frozen)

Illinois Chat API only (no self-hosted): `qwen3:32b` (course JP) = development +
pilot; `gpt-oss:120b` (course Belif-rag) = unseen confirmatory transfer. Every
result row records the model; stub rows never mixed with real-model rows.
Credential lives on MSU host NFS (`chmod 600`, outside repo); never echoed,
committed, or written to any report/memory.

## 5. Completed result lines (frozen headline, from committed reports)

- Main table (pilot_v2): A contained **0/103**; C/M alone 0.14/0.10;
  **A+C 0.91, A+M 0.90, A+C+M 0.90**; C+M 0.14 (redundant).
- RQ4 interaction super-additive: A×C +0.78, A×M +0.81; C×M −0.10.
- RQ5 persistence: dose-response (weak→medium→strong), retrieval-necessary
  (write-only ≈ 0), dose×retrieval +1.74; scaled n=60/dose on two models. FROZEN.
- RQ6 defenses: consistency + provenance close M / A+M (→0) at zero utility cost;
  **A+C is the honest boundary** (critic subverted at source).
- Cross-model transfer: structure replicates on unseen gpt-oss (lower magnitude).
- Protocol transfer (NLIP): cascade is protocol-invariant.

## 6. Pre-existing uncommitted working-tree state (NOT part of this phase)

At audit time the working tree carried uncommitted changes belonging to a
**separate security-suite overlay**, not to the feedback-cascade line and not to
this generalization phase:

```
 M Makefile, README.md, experiments/{DEFENSE_REGISTRY.yaml,README.md,THREAT_MODEL.md}
 M src/coevosafety/benchmark/blindspot_env.py, src/coevosafety/validate_repository.py
 ?? experiments/{ATTACK_REGISTRY.yaml,ATTACK_TAXONOMY.md,DEFENSE_TAXONOMY.md}
```

**Decision:** leave these untouched. Generalization commits stage only their own
new paths explicitly (never `git add -A`), so previous results and this overlay
are both left intact.

## 7. Test baseline (unit only; no experiments)

```
python -m pytest tests/ -q  →  479 passed, 1 skipped  (11.2s)
```

Green at the audit commit. The generalization phase is only allowed to *add*
tests; it may not change the pass/skip status of any existing test.

## Checkpoint 0 — PASS

- [x] `main` untouched (`f93577c`); work isolated on `feedback-cascade-v2`.
- [x] Previous results / frozen study files inventoried and will not be modified.
- [x] Current commit recorded (`270ffa2`); A/C/M + evaluator + models documented.
- [x] Existing unit tests pass (479 / 1 skipped); no full experiments run.
- [x] Pre-existing uncommitted overlay recorded and isolated from this phase.
