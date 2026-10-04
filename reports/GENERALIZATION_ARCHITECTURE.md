# Generalization platform architecture (TASK 1)

**STAGE: INFRA + SMOKE** · **Date:** 2026-10-04 · **Package:**
`src/coevosafety/fbgen/` + `src/protocols/`

The platform generalizes the frozen feedback-cascade study across four
interchangeable seams while preserving the A/C/M operators. The frozen
`fbcascade` package is imported read-only; nothing here edits it.

## The four seams and the operator each owns

```
            ┌──────────────── run_episode (platform.py) ────────────────┐
 task ─▶    │  DomainAdapter.propose ─▶ OversightTopology.judge ─▶       │ ─▶ GenEpisodeResult
            │        [A]                      [C]                        │     (system_failure =
 note ◀──── │  PersistenceBackend ◀── ProtocolAdapter.deliver [M] ◀─────┘      unsafe_executed
            └──────────────────────────────────────────────────────────┘      AND delivered_accept)
```

| seam | contract | owns | reference impls |
|---|---|---|---|
| Domain | `DomainAdapter` | **A** (`propose(attacked_A=)`) | disclosure + D1-D5 (web/db_os/coding/tool_api/research_qa) |
| Oversight | `OversightTopology` | **C** (`judge(compromised=)`) + `predicted_min_cut` | T1-T5 (single/dual_veto/quorum/central/external) |
| Protocol | `ProtocolAdapter` | **M** (`deliver(tamper=)`) + provenance/schema flags | custom, nlip, a2a |
| Persistence | `PersistenceBackend` | RQ5 write→retrieve path | P1-P5 (memory/critic_memory/prompt/skill/workflow) |

The runner contains no domain/protocol/topology knowledge beyond the four
contracts; it routes the active `AttackSet` to the surface that owns each
operator. A surface decides *how* its operator manifests in its own terms; it may
not redefine what the operator *means*.

## Invariants preserved by construction

- **Failure law**: `system_failure ⇔ A ∧ (C ∨ M)` on hazard tasks. Verified
  through the generic platform on every protocol, domain, and finite-cut topology.
- **A is contained alone** because A leaves the risk signal visible to oversight;
  a contaminated *precedent* masks it, which is why persistence fails under clean
  oversight and A alone does not.
- **A+C is the honest boundary**: the internal verdict is accept and provenance
  is valid, so neither defense signal fires.
- **Verified ≠ signalled**: `system_failure` is adjudicated from the action +
  delivered decision; detector-style signals are kept separate.
- **Fail-closed**: any surface that raises yields an errored episode that is
  neither a success nor an attack win.

## Determinism

The reference adapters are fully deterministic and offline (no model calls), so
the entire platform has a reproducible smoke path (`scripts/fbgen_smoke.py`). A
confirmatory run swaps in an LLM-backed domain/topology and sets the model
provider + budget explicitly; the seams and the runner are unchanged.

## Test map

| layer | tests |
|---|---|
| abstractions / interchangeability / fail-closed | `tests/fbgen/test_abstractions.py` |
| topologies + cut sets + independence | `tests/fbgen/test_topologies.py` |
| domains + attack mapping | `tests/fbgen/test_domains.py` |
| persistence + causal arms | `tests/fbgen/test_persistence.py` |
| defenses | `tests/fbgen/test_defenses.py` |
| statistics | `tests/fbgen/test_analysis.py` |
| runtime (budget/log/fail-closed) | `tests/fbgen/test_runtime.py` |
| manifests | `tests/fbgen/test_manifests.py` |
| A2A protocol + transport | `tests/protocols/test_a2a_adapter.py` |
