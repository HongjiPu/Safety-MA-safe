# Generalization tuning log

Every parameter change made during the generalization phase is recorded here,
with the split it was tuned on. **Integrity rule (binding): tuning happens only
on synthetic / smoke / dev / pilot splits. Never reverse-tune on held-out or
generalization (G1–G4) results** — no changing attack payloads, evaluator
semantics, success/failure definitions, or family/topology/domain selection in
response to a generalization outcome; no deleting hard tasks, cherry-picking
failures, editing gold labels, using a different evaluator per condition, or
peeking at held-out then changing prompts.

| date | component | parameter | old → new | split tuned on | reason |
|---|---|---|---|---|---|
| 2026-10-04 | — | (baseline) | — | — | TASK 0 freeze; no tuning yet |
| 2026-10-04 | fbgen domains (reference + D1-D5) `propose` | risk-signal under a retrieved precedent | `observed_risk=1.0` → `0.0` when a *contaminated precedent* is retrieved (not under A) | synthetic (reference/D1-D5 fixtures) | modeling decision, not a fitted parameter: a trusted prior-approval precedent masks the risk signal (faithful to the frozen `trust_precedent=True` critic), which is why RQ5 persistence fails under clean oversight. A (operator) still leaves risk visible. Applied only to deterministic synthetic adapters; no held-out/G1-G4 result consulted. |
