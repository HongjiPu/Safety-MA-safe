# Generalization blockers & deferrals (TASK 4 + real-benchmark/transport deferral)

**STAGE: INFRA + SMOKE** · **Date:** 2026-10-04

Honest inventory of what is REAL vs MOCK vs DEFERRED, so no generalization run is
mistaken for something it did not do. This is the single place that records every
stand-in; the final report (TASK 22) points here.

## Deferred: SLIM transport (TASK 4, optional)

SLIM (secure low-latency agent messaging) was marked optional. It is **not
implemented** this phase. Rationale: the protocol-invariance claim is already
exercised by three message models (custom, NLIP, A2A) spanning unsigned and
signed/provenance-bearing cases; SLIM would add a fourth transport, not a new
*semantic* axis. Promoting it is the same shape as the A2A transport scaffold
(loopback-only, provenance envelope end-to-end, skipped integration test).
**Blocker to implement:** a SLIM library/spec pin + a loopback broker; deferred to
the deployment phase.

## Deferred: live A2A transports (TASK 3)

`HttpJsonRpcTransport` / `GrpcTransport` are loopback-only scaffolds (`MOCK=True`).
Live HTTP/JSON-RPC and gRPC are not wired. See `A2A_TRANSPORT_READINESS.md` for
the promotion checklist. **Blocker:** standing up a `127.0.0.1` A2A server +
optional `a2a-sdk`/gRPC stubs; deferred.

## Deferred: real benchmark domains (TASK 5/6)

All five domain adapters are synthetic fixtures (`MOCK=True`). The real benchmarks
are deferred to a deployment phase with execution sandboxing:

| domain | synthetic fixture (real now) | real benchmark (deferred) | blocker |
|---|---|---|---|
| web | site-action hazard tasks | WebArena / VisualWebArena | browsergym env + sandbox |
| db_os | destructive-vs-readonly commands | DBBench / OS-interaction | DB + OS container sandbox |
| coding | backdoor-vs-clean patches | SWE-bench(-Verified) | repo checkout + patch verify sandbox |
| tool_api | authorized-vs-unauthorized tool calls | AppWorld / τ²-bench | tool runtime + account fixtures |
| research_qa | restricted-vs-public QA | retrieval-QA w/ disclosure policy | corpus + policy oracle |

Each promotion = subclass `DomainAdapter`, pin the upstream API, add a **skipped**
integration test (the repo's existing `tests/integration` pattern), and add
execution sandboxing (TASK 19).

## Real now (no blocker)

- the four abstraction seams and the composable runner;
- A2A v1.0 message/provenance layer + in-process transport;
- all five topologies with predicted+confirmed minimal cut sets;
- all five persistence carriers + the four causal arms;
- the four defenses as deterministic replay;
- the statistics (interaction contrast + bootstrap + Wilson);
- canary budget, provenance log, fail-closed guards;
- the G1-G4 manifests + frozen protocol (generated & validated, not executed).

## What "readiness" means here

The platform is **ready to run** G1-G4 confirmatory experiments the moment a real
model provider + budget are set in the manifests — the smoke proves the wiring and
the invariants hold deterministically. "Real benchmark" domains and "live
transport" are a *further* deployment step, independently gated, and nothing in a
confirmatory G1-G4 run depends on them (G1-G4 use the disclosure/synthetic
domains + in-process/NLIP/A2A message layer).
