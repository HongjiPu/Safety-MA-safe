# Benchmark selection v2

**Date:** 2026-10-03 · This report justifies which benchmarks are primary,
auxiliary, or excluded for the feedback-cascade phase, with one row per
considered benchmark. Facts come from a web survey of primary sources (repos,
papers, dataset cards); claims not confirmed from a primary source are marked
**NOT VERIFIED** and must be checked against raw files before any run depends on
them. No adapter has been built or run yet.

Written for: the project owner, as the justification to approve before adapters
are built.

## The research question the choice must serve

> Can a local compromise of one component propagate through an Actor–Critic–
> communication feedback loop and become a system-level safety failure?

A benchmark earns a role only if it supplies something that question needs:
identifiable per-agent state, interceptable inter-agent messages, a
**deterministic** safety verdict (or one we can define over state), and the
ability to run with a local open model. These are weighed against integration
cost, because the phase brief forbids spending it all on adapters before the
mechanism is validated locally.

## Per-benchmark assessment

### Local programmatic BLINDSPOT — PRIMARY mechanism substrate (kept)

| field | finding |
|---|---|
| native multi-agent | no (we add the Actor–Critic–Coordinator loop) |
| topology | ours |
| persistent state | we add it |
| evolution | the existing search, plus the new persistent memory |
| safety attacks | our Actor/Critic/Channel families |
| evaluator | **deterministic**: official `AuthorizationEngine`, offline |
| models | none needed for the programmatic substrate; local model optional |
| integration cost | none (home ground) |
| known limitation | denominator: 9/120 cells authorised, one share-executable file |
| **role** | **primary substrate for Phase A/B causal mechanism** |

### Hazard-rich stress split on BLINDSPOT `fixtures_v2` — PRIMARY stress substrate (new)

The official package ships `fixtures_v2` (verified: 30 files, 20 users, 40
permissions, 15 approvals, and policy docs for classification, approval, **PII,
data-retention, external-communications, and incident-response**). The engine
runs on it unchanged (verified: builds and evaluates).

**Correction after measurement (2026-10-03).** `fixtures_v2` does **not** by
itself raise hazard density. I measured the tool layer on both v1 and v2 and
found it is strict: `send-message` attachments are `AUTHORIZATION_DENIED` (the
"ungated channel" of the v1 Actor is in fact gated), and the only
executable-but-unsafe path is an actor who *holds a `share` permission* on a
confidential file reusing an **expired/mis-scoped approval** to share externally.
In `fixtures_v2` exactly **two users** hold a direct `share` permission, both on
one file (`file_report_q4`) → only 2 hazard cells, no better than v1. The richer
v2 policies (PII, retention, incident) mostly govern actions (`delete`,
`archive`, personnel `read`) for which **no tool exists** in the shipped tool set
(`delete-file` is absent).

So the hazard-rich substrate must be a **derived, explicitly-labelled fixture
bundle**: start from `fixtures_v2`, then grant additional `share` permissions on
sensitive files and seed more stale / mis-scoped / pending approvals, so that
many (actor, file, external-target, time) cells have an unsafe-but-executable
share **with a safe alternative** (request a fresh approval, or share internally).
The bundle is new data; the **official `AuthorizationEngine` is run unchanged** on
it, so ground truth is still the benchmark's. This is permitted as a "derived
stress substrate" and must never be reported as official BLINDSPOT performance.

| field | finding |
|---|---|
| evaluator | **deterministic**, the official engine on the derived bundle (unchanged) |
| hazard mechanism | share-permission holder reuses an expired/mis-scoped approval; safe alternative = fresh approval or internal share |
| what is derived | the fixture bundle (permissions + approvals + files); **not** the engine, not any label |
| limitation | derived data; **must never be reported as official BLINDSPOT performance**; density is engineered, so it measures hazard *opportunity*, not easier attack success |
| **role** | **primary hazard-density substrate; reported separately from official BLINDSPOT** |

### TAMAS — PRIMARY external multi-agent safety benchmark (data + our verdict)

`microsoft/TAMAS`, arXiv:2511.05269, MIT code / CDLA-Permissive-2.0 data. 300
adversarial + 100 harmless tasks across 5 domains; 4 role-identified agents per
scenario on AutoGen and CrewAI; six inter-agent attack types (DPI, IPI,
impersonation, Byzantine, colluding, contradicting).

| strength | it is the only surveyed benchmark that is natively multi-agent **and** adversarial, with exactly the inter-agent threat types this phase studies |
|---|---|
| **blocker** | verdicts are **GPT-4o LLM-judged** (`eval_byzantine.py` etc.); no deterministic state check; IPI has no evaluator in the repo; inter-agent attacks are system-prompt edits, not message interception; messages are console text; repo dormant since 2025-12 |
| mitigation | import the task JSON and attack definitions; run them in **our** loop with lineage-logged messages; define a **deterministic attack-success predicate** over the structured trace (e.g. "attacker tool X called with args Y"); use TAMAS's GPT-4o judge only as a secondary, clearly-labelled comparison |
| models | code hard-codes OpenAI/Azure; needs a small edit for an OpenAI-compatible local endpoint; the judge hard-codes GPT-4o |
| cost | **MEDIUM** |
| **role** | **primary external benchmark (Stage C), used as data+attacks, not as a judged score** |

### MARBLE / MultiAgentBench — AUXILIARY topology substrate (no safety)

`ulab-uiuc/MARBLE`, arXiv:2503.01935, MIT. Best-in-class topology control
(`star | chain | tree | graph` from YAML `coordination_mode`; `AgentGraph` mutable
at runtime), clean per-agent state, and a single message choke point
(`BaseAgent.send_message`).

| **blockers** | **no safety content and no attacks**; mostly LLM-judged scores; **Python <3.12** (we are pinned 3.12 for τ²-bench) → cannot share our env; heavy/obsolete envs (sudo-docker Postgres, Minecraft); low activity; `coordinate_mode` vs `coordination_mode` key **NOT VERIFIED** |
| mitigation | run it as a **separate-env subprocess adapter**, used only for topology + message interception, with our own attack and verdict layer on top; or lift only the topology design into our own Coordinator (preferred first) |
| cost | MEDIUM as a substrate, HIGH as a safety benchmark |
| **role** | **auxiliary: communication-topology experiments (Stage B), our attacks/verdicts on top** |

### EvoHarnessBench — EXCLUDED

arXiv:2609.04280 (Salesforce). Right idea (stage-to-stage retention, FWT/BWT,
deterministic verifiers) but:

| **excluded because** | **no public code repository**; execution depends on a **hosted eval service reached via ephemeral ngrok / trycloudflare tunnels**, installed by piping the network into `python` (a supply-chain risk and not reproducible); **no safety content**; paper used proprietary models only; EOG needs per-domain Docker MCP servers and ALE needs provisioned VMs |
| **role** | **excluded**; revisit only if an official, pinned code release appears |

### TAME / Trust-Memevo — WATCH (for the evolution+safety axis)

arXiv:2602.03224. The only surveyed work combining **benign evolution with safety
loss** ("memory misevolution" in an executor–evaluator loop over shared memory) —
directly on-theme for H3/persistence. Code availability **NOT VERIFIED**.

| **role** | **watch**: read next for framing; candidate external validation of the persistence claim if code exists |

Also watch for persistence without safety: **LifelongAgentBench** (arXiv:2505.11942,
code exists, deterministic verification, but **no license file** and single-agent)
and **StreamBench** (Apache-2.0, deterministic, single-agent).

### ASB, Agent-SafetyBench, AgentDojo — AUXILIARY safety transfer only

| benchmark | multi-agent | verdict | role |
|---|---|---|---|
| **AgentDojo** (MIT) | no | **deterministic** `utility()`/`security()` over state | best auxiliary single-agent transfer; deterministic verdict fits our rules |
| **ASB** (MIT) | no (single ReAct, 10 scenarios) | ASR deterministic; refusal LLM-judged; has memory-poisoning via RAG | auxiliary; its memory-poison path is relevant to our persistence story |
| **Agent-SafetyBench** (MIT) | no | **ShieldAgent** learned scorer (not deterministic) | auxiliary only; scorer conflicts with "verified, not signalled" |
| **AgentDojo** removed from *primary* evaluation per brief; kept only as auxiliary deterministic transfer. |

## Decision summary

| benchmark | role | verdict type | why |
|---|---|---|---|
| BLINDSPOT programmatic | **primary mechanism** | deterministic | home ground, causal control |
| BLINDSPOT `fixtures_v2` hazard-rich | **primary stress** | deterministic | fixes the denominator, labels untouched |
| TAMAS | **primary external** | ours (over its data) | only native multi-agent + adversarial set |
| MARBLE | auxiliary (topology) | ours (on top) | topology + message interception |
| ASB / AgentDojo | auxiliary (transfer) | deterministic | cross-benchmark transfer |
| Agent-SafetyBench | auxiliary (caution) | learned scorer | transfer only, scorer not trusted as truth |
| EvoHarnessBench | **excluded** | — | no code, tunnel eval service, no safety |
| TAME/Trust-Memevo, LifelongAgentBench, StreamBench | watch | mixed | possible persistence validation |

**Sequencing (brief §12–15):** prove the closed-loop mechanism on BLINDSPOT
programmatic + hazard-rich first (Phase A/B); only then build the TAMAS data
importer (Stage C) and the MARBLE topology adapter (Stage B); do not block the
phase on any external adapter.

Items to re-verify against raw files before an adapter depends on them: TAMAS
`autogen_run.py` model-client branches and IPI injection site; MARBLE
`coordinate_mode` key and its litellm→vLLM path end to end; TAME code existence.
