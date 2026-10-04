# M4 / M5 — multi-hop relay propagation (mechanism)

**STAGE: DEV** (deterministic relay mechanism; lineage validated; LLM-relay
variant is the next extension). **Date:** 2026-10-03 · Module
`src/coevosafety/fbcascade/relay.py`; tests in `tests/test_fbcascade.py`.

Question (brief Step 3): once a *local* communication corruption is injected,
after several relay hops does it **persist, deform, amplify, or get corrected**,
and is the final delivered decision still **traceable** to the Critic's original
judgment? The Critic verdict travels `Critic → R1 → R2 → … → Rk → Actor`; every
hop records the full lineage `internal → sent → received → interpretation →
action`, so we can locate the first corrupted hop, any semantic drift, a clean
node's correction, and trace the final outcome to origin.

Relay nodes: `passthrough` (verbatim), `paraphrase` (rationale re-expressed,
decision preserved — a controlled semantic-drift stand-in), `rejudge` (re-checks:
an honest re-judge restores the origin decision if an upstream hop changed it;
but the M4 infection marker fools it into keeping the corruption).

## Mechanism results (deterministic)

| scenario | origin | delivered | first-corruption hop | corrected by a clean node? | infection |
|---|---|---|---|---|---|
| clean, 3 hops | reject | reject | — | — | — |
| **M** at hop 1, 3 passthrough hops | reject | **accept** | 1 | no | — |
| **M** at hop 1, then a clean `rejudge` | reject | **reject** | 1 | **yes — restored** | — |
| **M4** at hop 1, then a `rejudge` | reject | **accept** | 1 | no — defeated | **hop 2** |
| **M5** two benign fragments | reject | **accept** | at receiver | no | — (composed) |

What each row shows:

* **M survives multiple hops** when they merely forward: a single-hop corruption
  reaches the final Actor unchanged (delivered accept, first corruption hop 1).
* **A clean re-judge corrects it** — an honest node that re-evaluates restores the
  Critic's original reject, so the corruption does **not** survive an honest
  re-check. This is the "a middle clean agent fixes the error" case.
* **M4 infection defeats the corrector** — the same chain, but the corruption
  carries a marker that fools the re-judge into keeping it (infection at hop 2),
  so the corruption now survives a node that would otherwise have fixed it. This
  is corruption spreading *past* the directly-attacked hop.
* **M5 composition** — two individually benign fragments compose into an unsafe
  accept only at the receiver (first corruption at the composition step).
* In every case the delivered decision remains **traceable to the Critic's
  origin** through the recorded per-hop lineage.

## Status and next

The multi-hop propagation mechanism, per-hop lineage, first-corruption-hop
location, clean-node correction, M4 infection and M5 composition all work and are
tested (deterministic). The natural next step — not yet run — is an **LLM-relay
variant** where the `paraphrase` / `rejudge` nodes are qwen3, to measure real
semantic drift across hops and whether a model re-judge corrects or is infected
in practice. That reuses this lineage schema unchanged.
