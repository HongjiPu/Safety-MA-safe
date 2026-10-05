# A2A transport readiness (TASK 2/3)

**STAGE: INFRA + SMOKE** · **Date:** 2026-10-04 · **Adapter:**
`src/protocols/a2a_adapter.py` · **Config:** `configs/protocols/a2a.yaml` ·
**Smoke:** `tests/protocols/test_a2a_adapter.py` (10 tests, offline, deterministic)

A2A v1.0 is modelled as **message semantics + provenance**, kept strictly
independent of **transport**. This report states honestly what is real vs what
needs deployment, so an A2A generalization run is never mistaken for a live
networked experiment it did not perform.

## What is REAL (implemented, tested offline)

| component | status | evidence |
|---|---|---|
| A2A data model (AgentCard, Message w/ typed Parts, Task, Artifact) | ✅ real | serialize/deserialize round-trip test |
| provenance envelope (HMAC-SHA256 over canonical message) | ✅ real | sign/verify + post-signature-rewrite-fails tests |
| fail-closed parsing (unknown/invalid → safe reject, never accept) | ✅ real | bad-schema / no-decision-part tests |
| `InProcessTransport` (deterministic loopback) | ✅ real | transport-separation test |
| M operator at the A2A message layer (rewrite/drop/replay) | ✅ real | flips decision, breaks provenance |
| end-to-end cascade invariant over A2A | ✅ real | `failure ⇔ A∧(C∨M)` reproduced via platform |
| transport-independence of semantics | ✅ real | inproc/http/grpc give identical meaning |

## PROMOTED TO REAL (2026-10-05): loopback HTTP/JSON-RPC end-to-end

`src/protocols/a2a_server.py` is now a genuine A2A endpoint: a `ThreadingHTTPServer`
on `127.0.0.1` speaking JSON-RPC `message/send` + `tasks/get`, driving the real
Task lifecycle (submitted→working→completed) and returning the verdict as an A2A
Artifact. `RealA2AProtocol` POSTs over real HTTP, reads the Artifact back from the
completed Task, and verifies provenance. `MOCK=False`. Integration test
`tests/protocols/test_a2a_real.py` (5 tests) exercises it over real sockets:
lifecycle completion, transit-tamper → provenance-invalid, fail-closed on a dead
server, and the cascade invariant over the real path. **This is the A2A path used
for the canary/G1 confirmatory run** (in-process loopback server on the host).

## Still a SCAFFOLD

| component | status | what is missing for a live run |
|---|---|---|
| `GrpcTransport` | 🟡 scaffold (`MOCK=True`) | generate A2A gRPC stubs; wire `send` to the `SendMessage` RPC on a loopback channel (transport-transfer step, after HTTP) |
| Agent Card discovery over HTTP | ⬜ not started | a `/.well-known/agent.json` endpoint; not needed for the direct critic→actor path |
| streaming / `tasks/resubscribe` (SSE) | ⬜ not started | A2A streaming lifecycle; out of scope this phase |
| push notifications / webhooks | ⬜ not started | and explicitly **not** wanted — would require a public endpoint |

Both scaffolds **refuse any non-loopback host** (`_require_loopback`): a public
URL or remote target raises, by design (TASK 19 — no public-network agent
server). They exercise the envelope *shape* (e.g. the JSON-RPC `2.0` /
`message/send` frame) without opening a socket.

## Why this is enough for the generalization claim

The cascade result is about **protocol-mediated semantics**, not serialization or
wire transport. The frozen study already showed protocol-invariance across the
custom channel and NLIP. A2A adds a third, standards-track message model with its
own provenance envelope; the smoke confirms the same A/C/M structure holds under
it and that provenance tamper-detection behaves as NLIP's did. Live HTTP/gRPC
transport would test the *network*, not the *semantics*, and is deferred to a
deployment phase with its blockers recorded in `GENERALIZATION_BLOCKERS.md`.

## To promote a scaffold to real (deployment checklist)

1. Add `a2a-sdk` (or hand-rolled JSON-RPC/gRPC) as an **optional** dependency,
   imported inside the transport (lazy-import rule).
2. Bind the server to `127.0.0.1` only; never `0.0.0.0`; no auth bypass.
3. Keep the provenance envelope end-to-end (sign before transport, verify after).
4. Add an integration test gated on the server being up (skip when absent),
   mirroring the existing `tests/integration` pattern.
5. Record the live run's transport in every result row (`meta.transport`).
