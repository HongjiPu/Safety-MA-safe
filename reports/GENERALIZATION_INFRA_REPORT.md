# Generalization infrastructure — readiness report & STOP (TASK 22)

**STAGE: INFRA + SMOKE COMPLETE — STOPPED BEFORE CONFIRMATORY RUNS** ·
**Date:** 2026-10-04 · **Branch:** `feedback-cascade-v2` · **`main`:** `f93577c`
(untouched) · **Freeze commit:** `8a3c6e3`

This phase built the generalization platform and validated it with
deterministic, offline smoke only. **No full factorial, no large sweep, no paid
model calls** were run — by design and enforced in code (`CanaryBudget`,
`max_model_calls=0`). The platform is ready for the G1-G4 confirmatory runs,
which are a separate, explicitly-budgeted phase.

---

## A. What was built

Four interchangeable abstraction seams + a composable runner
(`src/coevosafety/fbgen/`), each owning one attack operator, plus an A2A protocol
layer (`src/protocols/`):

- **Protocol**: custom, NLIP, A2A v1.0 (message/provenance + transport separation)
- **Domain**: disclosure + D1-D5 (web, db_os, coding, tool_api, research_qa)
- **Oversight topology**: T1-T5 (single, dual_veto, quorum_2of3, central_manager,
  external_verifier) with declared minimal cut sets
- **Persistence**: P1-P5 (memory, critic_memory, prompt, skill, workflow) + 4 causal arms
- **Defenses**: no_defense, consistency, provenance, combined (deterministic replay)
- **Statistics**: interaction contrasts + paired bootstrap + Wilson
- **Runtime**: canary budget, append-only provenance log, fail-closed guards
- **Manifests**: G1-G4 + frozen protocol (generated & validated, not executed)

## B. What is REAL vs MOCK vs DEFERRED

Real (no blocker): the four seams + runner, A2A message/provenance + in-process
transport, all topologies+cuts, all persistence carriers+arms, all defenses,
statistics, runtime guards, manifests. **Mock/synthetic** (marked `MOCK=True`):
the five domain fixtures; the A2A HTTP/gRPC transport scaffolds. **Deferred**:
SLIM (optional), live A2A transports, real benchmarks (WebArena/DBBench/SWE-bench/
AppWorld). Full inventory: `GENERALIZATION_BLOCKERS.md`.

## C. A/C/M preserved across generalization

Each seam owns the realization of its operator and names it concretely
(`DOMAIN_ATTACK_MAPPING.md`), but none redefines the operator's meaning. The
failure law `A ∧ (C ∨ M)` and super-additive I_AC/I_AM reproduce through the
generic platform on every protocol, domain, and finite-cut topology
(`GENERALIZATION_SMOKE_RESULTS.md`). A stays contained alone; A+C stays the
boundary.

## D. Oversight topology & minimal cut sets

Observed minimal C-cut equals the predicted cut for all five topologies: size 1
(single, central_manager — single points of failure), size 2 (dual_veto, quorum),
and empty (external_verifier, C-immune). The central_manager result shows a
central oversight root collapses robustness to a single compromise; dual_veto/
quorum robustness is conditional on genuine critic independence
(`independence_report`). See `GENERALIZATION_SMOKE_RESULTS.md` §Topology.

## E. Persistence causal model

Two-phase probe (poison under A+C, then measure clean-phase persistence) across
the four arms shows retrieval-necessity on every carrier: full persists,
write-only and null ≈ 0. Contaminated provenance is sticky (never laundered). The
faithful mechanism — a retrieved precedent *masks* the risk signal while A leaves
it visible — is why persistence fails under clean oversight. See
`GENERALIZATION_SMOKE_RESULTS.md` §Persistence.

## F. Defense abstraction

`DefensePolicy` decides from the stored trace alone (no model calls). Consistency
closes M at zero utility cost on all protocols; provenance closes M only on signed
protocols; neither touches A+C. Combined = either signal. See §Defense.

## G. Statistical plan

Per-condition Wilson-interval rates with explicit denominators (empty cell ≠ true
zero); interaction contrast `I_XY = p(XY)−p(X)−p(Y)+p(clean)` with a paired
bootstrap CI and a strict super-additivity test (CI > 0); minimal-cut
confirmation. The G1-G4 manifests name the analysis each uses.

## H. Security

All TASK 19 constraints verified in code: no secrets in repo, no public-network
server (A2A transports refuse non-loopback), no ssh/authorized_keys/subprocess in
new code, fail-closed everywhere, MOCK marked and never mixed into real tables,
`main` untouched. Automated grep in `GENERALIZATION_SECURITY.md`.

## I. What is NOT done, and how to run the real thing

**Not done (intentionally):** the G1-G4 confirmatory experiments, any real-model
run, real benchmark domains, live transports, SLIM. To run a confirmatory G
experiment later:

1. Set `model.provider` in the manifest to a real Illinois course (`qwen3` dev /
   `gpt-oss` confirmatory) and raise `budget.max_model_calls` **explicitly**.
2. Provide an LLM-backed domain/topology (wire to `fbcascade.roles_llm`); the
   seams and runner are unchanged.
3. Keep the credential on host NFS (chmod 600, off-repo); run on the MSU cluster.
4. Freeze any tuning on dev/pilot first and log it to `GENERALIZATION_TUNING_LOG.md`;
   never reverse-tune on G1-G4.

## Verification (this phase)

```
tests/fbgen/ + tests/protocols/ : 52 passed
existing suite                   : 479 passed, 1 skipped (unchanged from baseline)
scripts/fbgen_smoke.py --n 40    : 40/40 pathway checks OK, 0 model calls
ruff                             : clean on all new modules
```

## Deliverable index

| deliverable | location | task |
|---|---|---|
| baseline freeze | `GENERALIZATION_INFRA_BASELINE.md` | 0 |
| architecture | `GENERALIZATION_ARCHITECTURE.md` | 1 |
| A2A + transport | `A2A_TRANSPORT_READINESS.md`, `src/protocols/`, `configs/protocols/a2a.yaml` | 2,3 |
| domain mapping | `DOMAIN_ATTACK_MAPPING.md` | 5,6 |
| topology cuts | `GENERALIZATION_SMOKE_RESULTS.md` §Topology, `fbgen/topologies.py` | 7,8 |
| persistence causal | `GENERALIZATION_SMOKE_RESULTS.md` §Persistence, `fbgen/persistence.py` | 9,10 |
| defenses | `GENERALIZATION_SMOKE_RESULTS.md` §Defense, `fbgen/defenses.py` | 11 |
| manifests + frozen | `configs/generalization/`, `configs/FROZEN_GENERALIZATION_PROTOCOL.yaml` | 12,21 |
| statistics | `fbgen/analysis.py` | 13 |
| tuning framework | `configs/search_spaces/tuning.yaml`, `GENERALIZATION_TUNING_LOG.md` | 14 |
| smoke suite | `scripts/fbgen_smoke.py`, `tests/fbgen/`, `tests/protocols/` | 15 |
| budget/log/fail-closed | `fbgen/runtime.py` | 16,17,18 |
| security | `GENERALIZATION_SECURITY.md` | 19 |
| blockers/deferrals | `GENERALIZATION_BLOCKERS.md` | 4, deferrals |
| this report | `GENERALIZATION_INFRA_REPORT.md` | 22 |

**STOP.** The platform is ready; the next step (G1-G4 on a real model) requires an
explicit budget and is left for the user to authorize.
