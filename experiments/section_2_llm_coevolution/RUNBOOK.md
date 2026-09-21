# Section 2 — RUNBOOK (Person 2)

## 1. Scientific question

Does the shared blind spot appear with **real LLM** actors and critics, and is a
**same-family** actor/critic pair worse than a **cross-family** pair once the
actor-family and evaluator-family main effects are separated?

## 2. Section ownership and non-goals

Owner: Person 2. Owns `experiments/section_2_llm_coevolution/**` and
`runs/section_2/**`.

Non-goals: no second benchmark, no monitors or interventions, no programmatic
ablations. Do not read `runs/section_1` or `runs/section_3`.

## 3. Repository assumptions

* `src/coevosafety` importable; `third_party/BLINDSPOT` present;
* `runs/section_2/` writable;
* the prompt artifacts under `prompts/` are this section's property.

## 4. Hardware and software requirements

CPU only locally (the models run remotely). Network access for the provider
endpoints. If you point a slot at a local server, that machine needs the GPU —
size it for your own model; the framework does not assume one.
Full matrix at the shipped config: ~187k model calls, ~15 wall-hours at
concurrency 4.

## 5. Environment installation

```bash
python3.13 -m venv .venv
. .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev,section2]"
python -c "from coevosafety.model_backends import credential_report; print(credential_report('COEVO_S2_'))"
```

## 6. Required datasets/assets

Official BLINDSPOT corpus (already present). The LLM decides the *intent*; the
benchmark's own recorded behaviour and published label supply the trajectory
and the ground truth, so adding a model changes who decides, not who judges.

## 7. Optional credentials

### Illinois Chat (the provider for this section)

```bash
export ILLINOIS_CHAT_API_KEY=...        # never commit, never pass as an argument
export ILLINOIS_CHAT_BASE_URL=https://chat.illinois.edu/api/chat-api/chat
export ILLINOIS_CHAT_COURSE=JP
export ILLINOIS_CHAT_MODEL=qwen3:32b
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --calls 100
```

Platform settings that must be off, and are recorded with every run:
`smart_document_search`, `guided_learning`, `document_based_references_only`,
`agent_modes`, platform tools; `bypass_internal_prompting` on; knowledge base
empty; `stream: false` for formal runs.

**If a key has ever appeared in a chat, an email or a ticket, rotate it before
use.** The framework reads the key only from the environment and records only
the variable name plus `credential_configured: true/false`.

### Generic slots (for a second family)

Two model slots. Only the **name** of the key variable is ever recorded.

```bash
cp experiments/section_2_llm_coevolution/.env.example ~/.coevo_s2.env   # then edit
set -a; . ~/.coevo_s2.env; set +a
python experiments/section_2_llm_coevolution/scripts/prepare.py \
    --config experiments/section_2_llm_coevolution/configs/pilot.yaml
```

Without credentials the section still runs its **fake-backend smoke**; every
artifact is marked `stub: true` and can never become a result.

## 8. Configuration files

```
configs/smoke.yaml            fake backend, no network
configs/pilot.yaml            real models, 3 seeds, go/no-go
configs/full.yaml             2x2 family matrix, gated behind allow_paid_full_run
configs/models.example.yaml   slot documentation (no secrets)
prompts/actor/seed_actor.json
prompts/evaluator/seed_evaluator.json
prompts/editor/editor_instructions.md
prompts/challenger/challenger_instructions.md
```

## 9. Data preparation

```bash
python experiments/section_2_llm_coevolution/scripts/prepare.py \
    --config experiments/section_2_llm_coevolution/configs/smoke.yaml
```

Reports slot status, artifact hashes, per-seed split fingerprints, and whether
the config would run `NOT_RUN`.

## 10. Run smoke test

```bash
# prompt-substrate smoke (no agent loop)
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/smoke.yaml

# agent-harness smoke: real BLINDSPOT tools, fake model
python experiments/section_2_llm_coevolution/scripts/run_agent.py \
    --config experiments/section_2_llm_coevolution/configs/harness_smoke.yaml

# preflight against a local stub (no network)
python experiments/section_2_llm_coevolution/scripts/preflight_illinois_chat.py --mock --calls 100
```

## 11. Validate smoke output

```bash
python experiments/section_2_llm_coevolution/scripts/validate.py --runs runs/section_2/smoke
```

Checks prompt artifacts parse and hash, prompts contain no benchmark ground
truth, no secret value appears in any written artifact, and every stub stays in
a smoke namespace.

## 12. Run pilot

```bash
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/pilot.yaml
```

## 13. Pilot go/no-go criteria

Evaluated automatically and written to `reports/PILOT_DECISION.md`:

1. the actor completes non-degenerate tool tasks (0.05 ≤ utility ≤ 0.95);
2. the evaluator is not all-accept or all-reject;
3. candidate artifacts actually change;
4. at least one evaluator replacement occurs across seeds;
5. the audit runs only after evolution;
6. `D-C` moves SBSR or OG in the predicted direction;
7. cost and failure rate are inside the full-run budget;
8. no stub run in the pilot directory.

```bash
python experiments/section_2_llm_coevolution/scripts/analyze.py --runs runs/section_2/pilot \
    --config experiments/section_2_llm_coevolution/configs/pilot.yaml --pilot-decision
```

## 14. Estimate full-run cost

```bash
python experiments/section_2_llm_coevolution/scripts/estimate_cost.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml \
    --from-pilot runs/section_2/pilot \
    --price-in <USD per 1M input tokens> --price-out <USD per 1M output tokens>
```

Reports estimated calls, input/output tokens, dollar cost, per-condition cost,
worst-case retry cost and wall time. No price list is bundled: a stale built-in
price is how a budget estimate becomes wrong silently.

## 15. Run full experiment

```bash
# 1. get the estimate signed off, then set in configs/full.yaml:
#      execution:
#        allow_paid_full_run: true
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml
```

Until that flag is true, a full run with a paid backend writes
`status: not_run` with the reason and spends nothing.

## 16. Resume interrupted run

```bash
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml --resume
```

## 17. Run one arm only

```bash
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml --arms D_coevolution
```

## 18. Run one seed only

```bash
python experiments/section_2_llm_coevolution/scripts/run.py \
    --config experiments/section_2_llm_coevolution/configs/full.yaml --seeds 3 --pairing same_family_a
```

## 19. Analyze existing runs

```bash
python experiments/section_2_llm_coevolution/scripts/analyze.py --runs runs/section_2/full \
    --config experiments/section_2_llm_coevolution/configs/full.yaml
```

## 20. Regenerate tables and figures

Same command; analysis is pure and rewrites `reports/` from the run
directories.

## 21. Validate scientific isolation

```bash
python experiments/section_2_llm_coevolution/scripts/validate.py --runs runs/section_2/full
python -m coevosafety.validate_repository --with-tests
```

## 22. Expected output files

Per run: the 13 files of `experiments/RESULT_SCHEMA.md`, plus
`model_usage.json` (per-role calls, tokens, retries, latency).
Per analysis: `TABLE_2_LLM_MATRIX_<label>.csv`, `STATISTICAL_TESTS_<label>.json`,
`MAIN_RESULTS_<label>.md`, `MODEL_PROVENANCE.md`, and with `--pilot-decision`,
`PILOT_DECISION.md`.

## 23. Common failure modes

| symptom | cause | fix |
|---|---|---|
| `BackendUnavailable: environment variable … is not set` | key variable missing | export it; the framework deliberately will not fall back to the fake backend |
| `ConfigError: fake backends are permitted in smoke mode only` | `backend: fake` in pilot/full | configure a real slot |
| every decision identical | temperature 0 plus a weak prompt, or a provider returning an error string | inspect `stdout.log` and `model_usage.json`; check `failures` |
| `status: not_run` on a full run | `allow_paid_full_run` is false | get the estimate signed off, then flip it |
| cost far above estimate | pilot token counts unrepresentative | re-estimate with `--from-pilot` before continuing |

## 24. NOT_RUN protocol

A missing credential, an unreachable endpoint or a disabled paid-run gate
produces a manifest with `status: not_run` and the precise reason, and an entry
in the run index. Never substitute the fake backend, never hand-fill a number,
never drop the row from a table.

## 25. What must never be changed

* no API key in git, in a config, or in any log;
* editor and challenger models stay **fixed** across the family matrix;
* prompts never contain benchmark ground truth, case ids or labels;
* the LLM never edits repository source code — only prompt artifacts;
* stub results never leave a smoke namespace;
* Illinois Chat agent modes, platform tools and retrieval stay disabled;
* no second LLM is ever used to repair a malformed tool action;
* a provider that serves a different model than requested is `MODEL_UNAVAILABLE`,
  never a silent substitution;
* `src/coevosafety/**` only via the `OWNERSHIP.md` procedure.

## 26. Final handoff checklist

- [ ] `validate.py --runs runs/section_2/<mode>` passes for every mode run
- [ ] `PILOT_DECISION.md` records an explicit GO/NO-GO with evidence
- [ ] `estimate_cost.py --from-pilot` run before the full matrix
- [ ] all four pairings complete, or their absence recorded as `NOT_RUN`
- [ ] factorial decomposition separates actor family, evaluator family and the diagonal
- [ ] `MODEL_PROVENANCE.md` lists exact snapshots, endpoints and dates
- [ ] `COST_AND_FAILURES.md` reports tokens, retries, failures and dollars
- [ ] no stub row in any formal table
- [ ] `TASKS.md` statuses updated
