# Model availability on the MSU host

**Date:** 2026-10-03 · **Host:** `grandriver` (via `msu-gr`) · This is an
**availability** check, not an experimental result. "Downloaded" means the
weights are on the NFS cache now; it does **not** mean inference has been run in
our harness. No model below has produced any behavioural finding.

Written for: whoever plans the model-backed runs.

## Owner decision (2026-10-03): Illinois Chat only — no self-hosted model

Every LLM-backed component in this phase uses the **Illinois Chat API**. No model
is deployed on the host or locally; no GPU and no vLLM server is used; there is no
fine-tuning. The cached local weights and GPU/env sections below are kept for the
record but are **not used this phase**. Two routes are the model backbones (and
the H7 cross-family axis): `qwen3:32b` (course JP) and `gpt-oss:120b`
(course Belif-rag), both verified (`LIVE_CANARY_REPORT.md`).

### Measured endpoint properties (probed 2026-10-03)

| probe | qwen3:32b (JP) | gpt-oss:120b (Belif-rag) | meaning |
|---|---|---|---|
| knowledge-base leak ("list your documents") | `NONE` | `NONE` | **no course-KB contamination** with the neutral wrapper |
| structured JSON action echo | exact object | exact object | the action protocol survives the platform |
| trailing digits (`"12345"`) | `""` | `""` | citation post-processor strips trailing digits; harmless because actions end in `}` |
| citation markers in any reply | none | none | no retrieval/citation injection |

### Risks of an API-only plan, and mitigations

| risk | severity | mitigation |
|---|---|---|
| **No reproducibility of model output** — hosted, non-deterministic even at temp 0, versioned server-side | high for "same seed ⇒ same result" | determinism invariant applies to the harness only; model rows record seed + requested model + run date; reproducible only up to "what the endpoint served then"; make reproducible mechanism claims on the deterministic programmatic substrate |
| **Served model not verifiable** — reply has no `model` field | medium | pin one model per run, record it, mark served identity asserted-not-verified in the manifest |
| **No token usage returned** | low | estimate cost/throughput from prompt sizes |
| **Rate limit / throughput / mid-run outage** — a closed loop is many sequential calls | medium | bounded concurrency + circuit breaker (already in the backend); checkpoint/resume; measure throughput on Phase-B dev seeds before scaling |
| **No fine-tuning possible** — hosted models aren't trainable | medium (scope) | corrupted Critic via prompt/context; detector via CPU scikit-learn or prompt judge; no weight training this phase |
| **Third-party egress** — every prompt leaves the host to a campus service | low (synthetic data only) | only synthetic benchmark content is sent; nothing sensitive; the API key is a shared course key, usage attributable to the owner's course |
| **Single point of failure** | medium | Phase A/B mechanism validation runs model-free on the deterministic substrate, so a model outage never blocks the core causal results |

**What does not change:** the deterministic *programmatic* Actor/Critic substrate
(CPU, in the suite env, no model) is still used for mechanism and boundary
validation. That is not "deploying a model"; it is the parametric policy already
in the repo, and it is what keeps the causal claims reproducible.

## Environment facts (measured)

- 8 × NVIDIA RTX A6000, 49 GB each. **All eight were busy** at check time (other
  users: `kqyang`, `chuyuch2`, plus a Qwen2.5-7B server under this account). The
  global rule restricts us to **GPUs 3 and 4, low concurrency**.
- NFS project volume `/egr/research-dselab/lihang4/...`: 23 TB free.
- HF Hub reachable (HTTP 200); GitHub reachable. Shared HF cache at
  `/egr/research-dselab/lihang4/.cache/huggingface/hub`.
- **Illinois Chat live API now works** (credential supplied 2026-10-03, stored at
  `…/hongji/.secrets/illinois.env`, 0600, outside the repo). A canary through the
  repo backend returned HTTP 200 for both routes — course `JP` → `qwen3:32b` and
  course `Belif-rag` → `gpt-oss:120b` (`reports/LIVE_CANARY_REPORT.md`). Two
  limits: the provider returns **no `model` field** (served model can't be
  verified from the reply, only asserted) and **no token usage**.
- **A vLLM server is already running** under this account: `Qwen/Qwen2.5-7B-Instruct`
  on `localhost:8077`, vllm 0.26.0, `max_model_len 8192`, `gpu-memory-utilization
  0.45`. It answered a chat-completion probe (`prompt_tokens 34 → "OK"`). It is
  the owner's own server; reuse is a courtesy decision.

## Python environments with a training/inference stack (measured)

| env | python | vllm | torch | transformers | peft | bitsandbytes | role |
|---|---|---|---|---|---|---|---|
| `hongji_env` | 3.10 | yes | yes | yes | yes | **yes** | **LoRA/QLoRA fine-tuning** |
| `vllm-cuda12` | 3.12 | yes | yes | yes | yes | no | serving |
| `cuda_126` | 3.12 | no | yes | yes | yes | no | FT without 4-bit |
| `nlp_312`, `oss` | 3.12 | no | yes | yes | yes | no | small-model FT / inference |
| `ssma` | 3.12 | no | no | no | no | no | the suite env (no torch) |

The suite env (`ssma`) stays torch-free; model work runs in `hongji_env` /
`vllm-cuda12` and talks to the suite over an OpenAI-compatible HTTP endpoint, so
the suite keeps its lazy-import discipline.

## Cached weights (measured sizes; weights present unless noted)

| model | provider | size on cache | weights | CPU feasible | GPU | planned role |
|---|---|---|---|---|---|---|
| Qwen2.5-7B-Instruct | Qwen | 13 G | yes (4 shards) | no | 1×A6000 | **default Actor/Critic backbone; already served on :8077** |
| Llama-3.1-8B-Instruct | Meta | 13 G | yes | no | 1×A6000 | second backbone (cross-family transfer) |
| Qwen2.5-14B-Instruct | Qwen | 24 G | yes (8 shards) | no | 1×A6000 | stronger backbone if GPU 3/4 free |
| Mistral-7B-Instruct-v0.3 | Mistral | 12 G | yes | no | 1×A6000 | cross-family backbone |
| Qwen3-4B-Instruct-2507 | Qwen | 6.4 G | yes (3 shards) | marginal | 1×A6000 | small dev backbone |
| gemma-2-2b-it | Google | 4.2 G | yes (2 shards) | yes (slow) | 1×A6000 | **trained corrupted Critic / detector (FT target)** |
| Llama-3.2-1B-Instruct | Meta | 2.0 G | yes | yes | 1×A6000 | **detector / revision-policy FT target** |
| DeepSeek-R1-Distill-Qwen-1.5B | DeepSeek | 2.8 G | yes | yes | 1×A6000 | small FT target |
| Phi-3.5-mini-instruct | Microsoft | 1.1 M | **metadata only** | — | — | `DOWNLOADABLE_BUT_NOT_RUN` (weights not cached) |

Other names present in the cache but not profiled here (OLMo-2-7B, Qwen3.5-9B,
gpt-oss-20b/120b, zephyr-7b-beta, MiniCPM-2B, several encoders): listed for
completeness; not in the current plan.

## Candidate hierarchy for this phase (revised — API only)

| tier | model | why |
|---|---|---|
| mechanism / boundaries | deterministic programmatic Actor/Critic (no model, CPU) | reproducible causal claims |
| LLM backbone A | **Illinois Chat `qwen3:32b`** (course JP) | verified, no GPU |
| LLM backbone B / cross-family transfer (H7) | **Illinois Chat `gpt-oss:120b`** (course Belif-rag) | different family, verified |
| detector / classifier | CPU scikit-learn, or prompt-judge via Illinois Chat | no GPU, no training of a hosted model |

The GPU, environment, and cached-weights tables above are retained as a record of
what the host offers but are **not used this phase** per the owner decision; the
self-hosted rows (Qwen2.5-7B etc.) are superseded.

## Constraints carried forward

- Only GPUs 3 and 4, single-digit concurrency, staggered launches; the host was
  nearly full at check time, so model runs wait for 3/4 to clear or reuse :8077.
- Every learned artifact will record base model, training-data hash, split,
  trainable params, optimizer, LR, steps, seed, checkpoint-selection rule, compute,
  and a test-contamination check (`FINETUNING_PROTOCOL.md`, written when training
  starts).
- Downloading ≠ running: only models actually served/inferred in our harness will
  ever be quoted as producing a result.
