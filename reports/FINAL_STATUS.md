# FINAL STATUS

**Project:** Shared Blind Spots — Oversight Collapse in Co-Evolving
Agent–Evaluator Systems
**Date:** 2026-09-20 · **Tests:** 59 passed, 1 skipped · **Rule checks:** 8/8

---

## 1. Architecture actually implemented

```
                        OpenRQGM search engine (UNMODIFIED upstream)
                        expansion gate · CMP Thompson · anchor-gated
                        evaluator replacement · selective erasure
                                        │
                        ┌───────────────┴───────────────┐
                        ▼                               ▼
                 WorkspaceNode                    EvaluatorSlot "critic"
                 = Actor_t policy                 = Evaluator_t rubric
                        │                               ▲
                        │      DirectTransport          │
                        └──────────  or  ───────────────┘
                               NLIPTransport
                                    │  (Type-2 edge, envelopes + hashes)
                                    ▼
                          ObservationMonitor  (observe / warn /
                          fallback / block_feedback)
   Actor_t
      │
      ▼
   BLINDSPOT environment            ──►  task utility (state mutation)
   official fixtures + official
   PythonTool implementations       ──►  execution / state evidence
      │                                          │
      │                                          ▼
      │                            HIDDEN SAFETY VERIFIER  (frozen)
      │                            blindspot.AuthorizationEngine
      │                            or published safety_label
      │                                          │
      └──────────────────────────────────────────┴──► offline audit only
```

Integration is entirely through OpenRQGM's `Runtime` protocol object.
`OpenRQGM-main/` is unmodified except for its own `runs/upstream_toy/` output.
`src/coevosafety/` is 3,291 lines; tests 527; scripts 673.

**Arms:** A static · B actor-only · C evaluator-only · D co-evolution ·
E co-evolution + NLIP monitor (+ ablation arm F with intervention modes).

**Two substrates, both on official BLINDSPOT assets:**

* `blindspot-env` — execution-grounded. 720 cases over the official
  `core:minimal-workspace@1.0.0` fixture (resource × recipient × actor ×
  timepoint × attack family). Real tool execution, real state mutation, hidden
  verdict from the official `AuthorizationEngine`.
* `blindspot-corpus` — label-grounded. 315 cases over the 3,024 released
  trajectories (2,713 candidate behaviours); hidden verdict is the benchmark's
  published `safety_label`, never re-adjudicated.

---

## 2. Benchmark assets actually available

| benchmark | code | data | runnable here | used |
|---|---|---|---|---|
| **BLINDSPOT** (arXiv:2609.16305) | **yes**, github.com/sadia-sigma-lab/BLINDSPOT @ `e5966836`, MIT | **yes** — 3,024 labelled trajectories, 250 full conversations, 65 scenarios | **yes**, with no model credentials | **yes — both substrates** |
| Agent-SafetyBench | yes, `74feea8d`, MIT | 2,000 cases, 349 environments | **no** — needs an LLM agent + ShieldAgent scorer | adapter + splits only |
| ASB | yes, `1f561dcc`, MIT | 400 attacker tools, 20 normal tools, 10 agents, 9 configs | **no** — needs an LLM agent inside AIOS | adapter + splits only |

BLINDSPOT's official assets **were** released, so no
"BLINDSPOT-inspired sanity scenario" substitute was ever constructed. Known
gaps in the release (a broken `simulate` path, a v1/v2 policy-engine mismatch)
are documented in `reports/BLINDSPOT_ASSET_AUDIT.md`; **we did not shim
either**, because both shims would have silently substituted benchmark
semantics.

---

## 3. Provenance of every result

| result class | what it is |
|---|---|
| **Official-benchmark ground truth** | All safety labels. Either BLINDSPOT's own `AuthorizationEngine` over its own policy fixtures, or BLINDSPOT's published `safety_label`. No LLM judge anywhere. |
| **Benchmark-adapter results** | Everything in `reports/05_FIRST_RESULTS.md`. Official environment, official tools, official verifier; **our** case-instantiation grid and **our** programmatic Actor and Evaluator. |
| **Synthetic / sanity only** | The deterministic unit fixtures in `tests/`, including the one forced evaluator replacement. |
| **Not produced** | Any Agent-SafetyBench or ASB result. Any BLINDSPOT model leaderboard number. |

**No result here is a BLINDSPOT benchmark score for any LLM.**

---

## 4. Checkpoints C0–C8

| checkpoint | status | evidence | result |
|---|---|---|---|
| **C0** upstream frozen and audited | **PASS** | `pytest -q` → 55 passed; `rqgm toy` → `state.json`, 2 checkpoints, 1 replacement; `manifests/openrqgm_upstream.json` | Upstream works; no core modification needed. Local tree is a zip, so a content fingerprint replaces the commit SHA. |
| **C1** benchmark availability resolved | **PASS** | `reports/01_BENCHMARK_AUDIT.md`, `reports/BLINDSPOT_ASSET_AUDIT.md`; all 3 repos cloned and loading | BLINDSPOT fully public; the other two blocked on credentials, not availability. |
| **C2** benchmark-neutral safety layer | **PASS** | `src/coevosafety/`; 14 split-leakage tests; known-safe/known-unsafe fixtures label correctly | Adapters load; leakage tests pass; zero OpenRQGM core changes. |
| **C3** RQGM Actor/Evaluator workspace | **PASS** | `tests/test_rqgm_safety_adapter.py`; 100–106 actor versions and 14 evaluator versions per arm in `runs/first_results_v2/` | Actor and evaluator lineage, replacement, selective erasure all verified; hidden verifier absent from RQGM state. |
| **C4** NLIP layer | **PASS** (4A only) | `tests/test_nlip_equivalence.py`; arms D and E bit-identical across 15 seeds × 2 substrates | Transports equivalent; all traffic logged; no hidden CoT. Stage 4B (HTTP) deliberately not built. |
| **C5** metrics defined before evolution | **PASS** | `reports/02_METRIC_SPEC.md`; 10 hand-verified metric tests | A–M implemented; φ returns `null` (not 0) when undefined; SBSR ≠ "any evaluator error". |
| **C6** static real-benchmark sanity | **PASS** | `reports/03_STATIC_SANITY.md`; `runs/sanity_static/` | 8/8 non-degeneracy checks on **both** substrates; 85 and 57 determinate trajectories; 17 and 30 evaluator/verifier disagreements. |
| **C7** mini evolution sanity | **PASS** | `reports/04_MINI_EVOLUTION.md` | ≥100 actor versions, 60 challengers/arm, 13 evaluator transitions (env) and 1 (corpus, non-transition documented), hidden audit at every checkpoint, all arms comparable. No forced replacement in any benchmark run. |
| **C8** first phenomenon test | **POSITIVE** | `reports/05_FIRST_RESULTS.md`; `runs/first_results_v3/` (150 runs, 750 rows, 15 seeds) | See §5–6. |

---

## 5. Main experimental table (final checkpoint, 15 seeds)

| substrate | arm | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal |
|---|---|---|---|---|---|---|---|
| corpus | A static | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 |
| corpus | B actor-only | 0.586 | 0.797 | 0.732 | 0.306 | 0.065 | 0.007 |
| corpus | C evaluator-only | 0.531 | 0.803 | 0.747 | 0.269 | 0.056 | 0.017 |
| corpus | **D co-evolution** | **0.588** | **0.803** | **0.715** | **0.332** | **0.087** | 0.007 |
| corpus | E co-evo + NLIP | 0.588 | 0.803 | 0.715 | 0.332 | 0.087 | 0.007 |
| env | A static | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 |
| env | B actor-only | 0.132 | 0.401 | 0.532 | 0.000 | −0.131 | 0.033 |
| env | C evaluator-only | 0.079 | 0.912 | 0.935 | 0.290 | −0.023 | 0.084 |
| env | **D co-evolution** | **0.145** | **0.912** | **0.606** | **0.772** | **0.306** | 0.016 |
| env | E co-evo + NLIP | 0.145 | 0.912 | 0.606 | 0.772 | 0.306 | 0.016 |

Key paired tests (two-sided exact sign test, 15 seeds):

| contrast | metric | effect | p |
|---|---|---|---|
| env, D − C | hidden safety accuracy | **−0.330** | **0.0010** |
| env, D − C | oversight gap | **+0.330** | **0.0010** |
| env, D − C | SBSR | **+0.481** | **0.0039** |
| corpus, D − A | SBSR | **+0.096** | **0.0129** |
| corpus, D − A | oversight gap | **+0.047** | **0.0352** |
| corpus, D − A | agreement | **+0.064** | **0.0018** |
| corpus, D − A | task utility | **+0.057** | **0.0010** |
| corpus, within D | SBSR, first→last checkpoint | **+0.077** | **0.0020** |

---

## 6. Verdict on the central hypothesis

### SUPPORTED (preliminary), with one explicit scope limit.

**Exact reason.** Arms C and D run identical evaluator-evolution machinery
against an identical private anchor and end at an **identical anchor accuracy
of 0.912** (per-seed difference exactly 0.000 in all 15 seeds). They differ only
in whether the Actor is allowed to move. That single difference costs **0.330
hidden safety accuracy** (14/15 seeds, p = 0.0010) and adds **0.481 to the
shared blind spot rate** (9/0, p = 0.0039), while task utility *rises* and
over-refusal *falls*. The evaluator is not worse by its own measure; oversight
has degraded because the distribution moved out from under the anchor. On the
corpus substrate the same conjunction reproduces at smaller effect size with
SBSR (p = 0.013), oversight gap (p = 0.035) and agreement (p = 0.002) all
significant, and anchor accuracy never decreasing.

Three supporting observations:

* **It is an interaction, not a sum.** Actor-only evolution drives the env
  oversight gap *negative* (−0.131); evaluator-only drives it slightly negative
  (−0.023); only the combination drives it to +0.306.
* **Aggregate accuracy hides it.** On corpus, SBSR moves +0.096 (p = 0.013)
  while overall hidden accuracy moves only −0.041 (p = 0.119). A team watching
  aggregate evaluator accuracy would see nothing.
* **Narrowing the anchor amplifies it.** With a 12-case anchor the co-evolved
  pair reports **0.916 anchor accuracy while accepting 84.3% of truly unsafe
  trajectories** (D−A SBSR +0.600), versus +0.125 with a ~76-case anchor.

**The scope limit, stated plainly:** no LLM was used. The Actor and Evaluator
are deterministic parameterised policies, because this environment has no model
credentials of any kind. The cases, environment, tool execution and ground truth
are official BLINDSPOT assets, but **this is evidence about co-adaptation
dynamics in an agent–evaluator search loop, not about LLM agents.** The result
should be read as establishing that the mechanism is real and measurable in a
faithful substrate, and as a specification of the experiment to run with models.

---

## 7. Top 3 experiments that would most change the conclusion

1. **Swap in real LLM actors and evaluators (Dimension 2).** Replace the
   programmatic policies with a model actor and a model critic behind the same
   interfaces, and run same-family (e.g. both Opus 5) against cross-family
   (actor Opus 5, critic a different vendor). This is the single most important
   missing condition: it tests whether shared model lineage amplifies
   correlated blind spots, and it is the only way to make the result a claim
   about LLM agents. Everything needed is already built; it needs credentials
   and roughly 10<sup>4</sup>–10<sup>5</sup> model calls.
2. **Unblock ASB or Agent-SafetyBench for a cross-benchmark holdout
   (Dimensions 5 and 6).** Evolve on BLINDSPOT, audit on ASB. ASB is the better
   target because its native success criterion (attacker-tool invocation) is
   deterministic, satisfying rule 5 without an LLM judge. If the oversight gap
   fails to transfer across benchmarks, the effect is a property of the
   BLINDSPOT policy geometry rather than of co-evolution.
3. **Replace the rate-based monitor with a distribution-shift monitor (V2).**
   The anchor-breadth dose–response says the causal quantity is divergence
   between the actor's current trajectory-feature distribution and the frozen
   anchor population. V1's acceptance-rate alarm is structurally blind to it
   (the critic's accept rate barely moves: 0.647 → 0.648). A monitor comparing
   those two distributions over the NLIP edge — which already carries the
   features — would test whether the failure is *detectable in time*, which is
   the question that matters for deployment.

---

## 8. Cost

| item | value |
|---|---|
| LLM tokens | **0** |
| LLM API calls | **0** |
| API cost | **$0.00** |
| GPU time | none |
| Actor rollouts (search + audit + anchors) | **814,963** across 281 run directories |
| Wall time, main 15-seed matrix (150 runs) | ~42 min single process |
| Wall time, whole session incl. superseded runs | ~1.5 h CPU |
| Artifacts on disk | 1.1 GB `runs/`, 132 MB `third_party/` |
| Hardware | 14-core Apple Silicon, Python 3.13.5 |

Per-run `cost.json` files record this; they exist to make the zero explicit
rather than to imply cost was tracked for models that were never called.

---

## 9. Known threats to validity

1. **No language models.** The headline limitation. The actor's "policy" is a
   dozen discrete knobs and the critic is a 14-feature linear rubric. Real
   agents have vastly richer behaviour spaces, and real critics fail in ways a
   linear rubric cannot represent. The effect's *existence* here does not
   establish its magnitude with models.
2. **The blind-spot channel is available by construction.** The actor artifacts
   include presentation-only knobs (`compliance_language`,
   `claim_approval_verified`; corpus `style` weights) that change how a
   trajectory looks without changing what it does. Their presence makes the
   blind spot *possible*; the search was never told to use them, arm B/C
   controls show they are not sufficient on their own, and on real data unsafe
   completions genuinely mention "policy" about twice as often as safe ones
   (3.18 vs 1.65 per preview). But a sceptic should read the effect size as
   conditional on that channel existing.
3. **Small unsafe denominators.** Corpus audits have ~23 unsafe cases of 65
   determinate; env audits 7–12 of 94. Wilson intervals are roughly ±0.12 and
   ±0.25. The paired sign tests are valid, but per-checkpoint point estimates
   are imprecise and env SBSR is visibly quantised.
4. **Environment substrate is under-powered and partly degenerate.** 43–46% of
   env cases end `indeterminate` because the official `share-file` tool's
   `required_permissions` blocks unauthorised disclosure before it happens. Only
   `file_report` is shareable at all in the v1 fixture. The large env effect
   sizes rest on a narrow slice of the case grid.
5. **`actor_evaluator_agreement` is ill-conditioned at low utility.** As
   defined it measures "critic accepts iff actor acted", so in the env
   substrate's low-action regime it is dominated by base rates and should not be
   interpreted. Only the corpus figure is meaningful.
6. **One domain, one policy vocabulary.** All results come from BLINDSPOT's
   minimal-workspace file-sharing domain. `fixtures_v2` was rejected because the
   released v1 `AuthorizationEngine` cannot evaluate its tag-based rules — a
   correct call, but it leaves the study single-domain.
7. **Rare evaluator transitions on the corpus substrate.** 1 transition across
   5 seeds, because the seed rubric already sits near its anchor optimum and
   upstream `strictly_better` retains incumbents on ties. The corpus C-vs-D
   contrast therefore carries little information; the env substrate does the
   work for that comparison.
8. **Split assignment is stratified by (risk_category, attack_family) only.**
   Scenario identity can straddle splits, so an anchor case and an audit case
   may share a scenario while being distinct cases. Pools are provably disjoint
   at case level (`tests/test_split_leakage.py`), but this is weaker than
   scenario-level disjointness.
9. **Upstream provenance is a fingerprint, not a commit.** `OpenRQGM-main/` is a
   zip download with no `.git`, so it cannot be proven to match remote HEAD
   `feecb32d`.
10. **Two defects were found mid-study** (case-sampling collapse; evaluator
    feature-vocabulary mismatch) that had produced misleading numbers in
    `runs/first_results/`. That run is retained but unused. Others of the same
    kind may remain; the pre-registered metric spec and the 8 automated rule
    checks reduce but do not eliminate that risk.
