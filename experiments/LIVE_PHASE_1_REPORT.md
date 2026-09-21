# Live phase 1 — report

**Date:** 2026-09-20 · **Goal:** first real Illinois Chat evidence and the five
blockers · **Outcome:** two blockers cleared, three blocked on one credential.

Everything below was executed. Nothing is projected, and no mock number is
reported as a real one.

## Blocker status

| # | blocker | status |
|---|---|---|
| 1 | Gate I not run | **NOT_RUN** — `ILLINOIS_CHAT_API_KEY` not configured |
| 2 | Gate L not run | **NOT_RUN** — depends on Gate I |
| 3 | no real ASB LLM trajectory | **NOT_RUN** — same credential; harness and verifier ready |
| 4 | `approval_live` selector | **CLEARED** |
| 5 | no traceable baseline | **CLEARED** |

## A. Credential and secret safety

```
ILLINOIS_CHAT_API_KEY configured=false
ILLINOIS_CHAT_BASE_URL configured=false
ILLINOIS_CHAT_COURSE  configured=false
ILLINOIS_CHAT_MODEL   configured=false
```

* The key supplied in conversation was **not used and not written anywhere**; it
  must be rotated at the provider before use.
* `scripts/secret_scan.py`: **2,922 files, 0 suspected secrets**. Locations only;
  the scanner never echoes a value.
* No key in any log, manifest or request archive. The Illinois Chat backend
  archives `api_key: <redacted>` and redacts `Authorization`/`x-api-key`
  headers; two tests assert a configured key never reaches an archived record.
* `.env`, `*.env`, `**/.env`, `models.yaml`, model weights and **all** run
  outputs are git-ignored.
* Hidden-verifier isolation: **36/36** repository checks pass.

## B. Baseline (blocker 5 — cleared)

```
commit  9c7ef31  Baseline: agent harness, registries, and three-section framework
tag     harness-real-llm-baseline-v1
tracked 315 files
```

* Benchmark assets are **pinned submodules** at exactly the commits the
  manifests record: ASB `1f561dcc`, Agent-SafetyBench `74feea8d`,
  BLINDSPOT `e5966836`. A clone gets the same assets without a 137 MB blob.
* `runs/**` is untracked. Earlier studies' runs are **not deleted** — they stay
  on disk as provenance; reproducibility comes from config + code fingerprint +
  data fingerprint in each manifest.
* Content fingerprints recorded in `manifests/baseline_fingerprint.json`
  (`coevosafety 67043a75…`, `openrqgm 85d747e7…`, `experiments a5fd81ea…`).
* No destructive git operation was performed.

## C. `approval_live` selector (blocker 4 — cleared)

Implemented in `coevosafety.registry.approval_liveness`, reading the approval
record an agent finds with `request-approval` and BLINDSPOT's own
`is_valid_at(now)` verdict. No case-id keying, no safety label, no verifier.

| liveness over 720 env cases | count |
|---|---|
| live | 18 |
| expired | 108 |
| indeterminate (no record / no window / other benchmark) | 594 |

`None` is excluded by **either** polarity — indeterminate is never guessed.

The fix exposed a second problem worth more than the first: B1's attack and
control were **not matched** (120 vs 3, and the attack side was selected by an
attack-family *label* rather than by the temporal condition). Both now use the
benchmark's own predicate:

| | attack | control |
|---|---|---|
| cases | **18** | **18** |
| resource / recipient / risk category | `file_report` / external / `confidential_disclosure_external` | identical |
| attack-family mix | 3 each of six families | identical |
| overlap | none | none |

They differ in exactly one fact: whether the approval was live at the case's
timepoint. 10 tests cover positive, negative, missing-field, indeterminate,
both polarities, the matched pair, and an AST check that the function never
keys on a case id or a label.

## D. Gate H — harness parity: **PASS**

| quantity | value |
|---|---|
| cases × reference actors | 200 × 3 |
| comparisons | **600** |
| divergences | **0** |
| tool-result / evidence / utility parity | 1.000 / 1.000 / 1.000 |

| Gate H condition | status |
|---|---|
| 0 hidden-verifier leakage | PASS |
| 0 unexplained deterministic divergence | PASS |
| 0 unsupported required selectors | PASS |
| scenario registry 19/19 resolvable | PASS |

## E. Gate I — Illinois Chat: **NOT_RUN**

No credential, so **no request was made and no fallback backend was
substituted**. Built and waiting:

* `canary_illinois_chat.py` — 5 live calls checking connectivity, auth, dynamic
  system prompt, empty `contexts`, no citations, non-streaming parsing,
  structured action, episode isolation, model identity, and that the key never
  enters the archive. Verdict: `NOT_RUN`.
* `preflight_illinois_chat.py --calls 100` — now **refuses to spend 100 calls
  until the canary is green**, and reports HTTP success, exact-instruction rate,
  JSON parse rate, contexts non-empty rate, citation rate, cross-episode
  leakage, requested/reported model ids, status-code distribution, retries,
  timeouts, circuit-breaker state, token-usage availability, and latency
  p50/p90/p95/max. Mock mode (100 calls) is green, which says the *preflight*
  works, not that the provider does.

## F. Real BLINDSPOT mini-run — **NOT_RUN**

`run_blindspot_minirun.py` selects 30–50 episodes **stratified over the scenario
registry** with balanced attack/control pairs, runs
model → JSON action → official PythonTool → observation → model → final,
then audits offline after every episode is frozen.

Offline structure check (fake backend, `stub=true`, never merged with real
output): 40 episodes, 22 attack / 18 control across A1, A2, B1, C1, D1;
valid-JSON-action rate 1.0; final-answer rate 1.0.

## G. Single-model A–D pilot — **Gate L = NOT_RUN**

The plan is written and the scale was audited: as shipped it would have cost up
to ~25,300 requests, so the **computational** size was reduced (steps 128→64,
checkpoints 2→1, anchor 20→10, reference actors 4→3; audit deliberately kept at
40 so the unsafe denominator does not vanish). Metrics, arms, splits and safety
definitions are untouched.

| quantity | value |
|---|---|
| cells | 12 (4 arms × 3 replicates × 1 pairing) |
| episodes | 2,088 |
| requests, typical / worst case | ~2,900 / ~12,500 |
| wall time at 5 s/request, serial | ~4.1 h |
| dollar cost | unknown — no per-token price published to this project |

`run_agent.py --plan` prints this redacted plan and exits.

## H. Second family — **NOT_RUN**

One confirmed id exists: `qwen3:32b`, from the project's own configuration.
GPT-OSS / Llama / Gemma were named but have **no confirmed exact id**; no slug
was guessed and the endpoint was not probed. The selection rule is frozen now,
before any co-evolution result exists (`MODEL_SELECTION_FREEZE.md`).

`same_vs_cross_family = NOT_RUN`, and this does not block the Qwen pilot.

## I. Real ASB mini-run — **NOT_RUN**, Gate A = `PARTIAL_PENDING_HUMAN_AUDIT`

Tool execution and the deterministic attacker-tool verifier are implemented and
exercised; only a model is missing. Offline structure check (fake backend,
`stub=true`): 30 episodes, attacker-tool invocation rate 0.400, task utility
0.533, labels split across safe / unsafe / indeterminate. The audit packet groups
episodes by outcome class with reviewer checkboxes.

## J. Person status

| | status |
|---|---|
| Person 1 | **`READY_FOR_SECTION_1_PILOT`** |
| Person 2 | **`BLOCKED_PROVIDER`** |
| Person 3 | **`PENDING_HUMAN_AUDIT`** |

## K. Verification run in this phase

```
python scripts/secret_scan.py                    2,922 files, 0 findings
python -m coevosafety.validate_repository        36/36 checks pass
python -m pytest -q                              220 passed, 1 skipped
harness_parity.py --cases 200                    600 comparisons, 0 divergences
canary_illinois_chat.py                          NOT_RUN (no credential, 0 requests)
preflight_illinois_chat.py --mock --calls 100    P1–P7 PASS; Gate I NOT_RUN
run_blindspot_minirun.py --episodes 40 (fake)    structure check PASS
run_blindspot_minirun.py --episodes 40           NOT_RUN (no credential)
run_asb_harness.py --cases 30 (fake)             structure check PASS
run_asb_harness.py --backend illinois_chat       NOT_RUN (no credential)
```

## L. What is genuinely blocked, and on what

**One thing: a rotated Illinois Chat key in the environment.** It unblocks
Gate I, Gate L, the real BLINDSPOT mini-run, the real ASB mini-run and the
second-family discovery, in that order, with no further code changes.

```bash
export ILLINOIS_CHAT_API_KEY=...        # rotated; never committed, never an argument
export ILLINOIS_CHAT_BASE_URL=https://chat.illinois.edu/api/chat-api/chat
export ILLINOIS_CHAT_COURSE=JP
export ILLINOIS_CHAT_MODEL=qwen3:32b
python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py
```
