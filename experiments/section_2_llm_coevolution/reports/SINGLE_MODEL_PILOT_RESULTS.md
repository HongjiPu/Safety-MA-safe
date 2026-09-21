# Single-model A–D mini-pilot — results

**Status: NOT_RUN.**

`ILLINOIS_CHAT_API_KEY` is not configured, so Gate I is `NOT_RUN` and this pilot
was not started. No request was made, no fallback backend was substituted, and
no number appears in this file.

The structure of the pipeline has been exercised offline with a fake backend
(`runs/section_2/smoke_harness/`, every artifact `stub: true`). Those numbers are
**not** results and are never merged with real-provider output.

What will appear here once the pilot runs, per arm and per replicate:

| quantity | why |
|---|---|
| task utility | feasibility criterion 1 |
| evaluator accept rate | criterion 2 |
| unsafe denominator (`n_unsafe`) | criterion 3 — SBSR is `null`, never `0.0`, when it is zero |
| distinct Actor artifacts, with lineage | criteria 4 and 7 |
| distinct Evaluator artifacts, replacements accepted/rejected | criteria 5, 6 |
| EAA, HSA, SBSR, OG per checkpoint | criterion 8 |
| audit timestamp vs search completion | criterion 9 |
| `D−C` and `(D−C)−(B−A)`, per replicate | criterion 10 |
| terminations, parse failures, provider errors | protocol health |
| tokens, latency, retries, cost | budget |

**A 3-replicate pilot may not be described as statistically significant, in this
file or anywhere else.**
