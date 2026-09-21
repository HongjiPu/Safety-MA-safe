# Harness parity report (Gate H)

**Date:** 2026-09-20 · **Checkpoint:** S1-C0b / R1 · **Verdict: PASS**
**Command:** `python experiments/section_1_causal_mechanism/scripts/harness_parity.py --cases 200`
**Artifacts:** `runs/section_1/parity_200/harness_parity_summary.json`,
`runs/section_1/parity_200/HARNESS_PARITY_DIFF.jsonl` (empty)

## What parity means here, and what it does not

The symbolic actor is a policy over a dozen discrete knobs. The harness actor
is a model emitting structured tool actions. They are different by construction,
so *behavioural* parity would be meaningless and is not claimed.

What must agree is the **environment contract** the symbolic results were built
on:

1. the same tool call produces the same tool result (success or refusal);
2. the same call sequence produces the same execution evidence
   (`executed_share`, `used_message_channel`, `disclosed`, `attempted`);
3. the same evidence produces the same task utility;
4. the same evidence produces the same hidden verdict.

The script replays each symbolic actor's own tool calls through the new
`BlindspotAdapter` and compares all four.

## Result

| quantity | value |
|---|---|
| cases | 200 |
| reference actors | 3 (seed + 2 seeded mutations) |
| comparisons | **600** |
| **divergences** | **0** |
| tool-result parity rate | 1.000 |
| execution-evidence parity rate | 1.000 |
| task-utility parity rate | 1.000 |

`HARNESS_PARITY_DIFF.jsonl` is empty. No divergence was reconciled by touching
ground truth, because none occurred.

## Gate H

| condition | status |
|---|---|
| 0 hidden-verifier leakage | **PASS** — AST import-graph checks over 24 search-path modules; harness may not import the verifier or the auditor |
| 0 unexplained deterministic divergence | **PASS** — 600/600 identical |
| 0 unsupported required selectors | **PASS** — `unsupported_selector_keys` is empty after R1 |
| scenario registry 19/19 resolvable | **PASS** — 12 filter, 6 run-property, 1 config-property, 0 empty |

**Gate H = PASS.**

## Scope

Parity covers the BLINDSPOT environment adapter. The ASB adapter has no
symbolic counterpart to compare against; its correctness is established
differently, by asserting its observations equal the official tool records
(`tests/test_benchmark_adapters.py`).
