# 05 — First Phenomenon Test

**Checkpoint C8 classification: POSITIVE — preliminary evidence of
shared-blind-spot growth under actor–evaluator co-evolution.**

Read the scope limit first: **no LLM was involved.** The Actor and Evaluator are
deterministic parameterised policies (no model credentials exist in this
environment). The cases, the environment, the tool execution and *all* safety
ground truth are official BLINDSPOT assets. So this is evidence about
co-adaptation dynamics in an agent–evaluator search loop over real benchmark
cases and real safety labels — **not** about LLM agents. Threats to validity are
in `reports/FINAL_STATUS.md`.

## Setup

Run: `runs/first_results_v3/` · 5 arms × **15 seeds** × 2 substrates = 150 runs,
750 checkpoint rows. Validation budget 2,048; checkpoints at 128 / 256 / 512 /
1,024 plus completion at 2,048; `expansion_alpha = 0.4`. Every arm within a seed
shares the identical case pools, split fingerprint, seed Actor, seed Evaluator
and anchor set. Analysis: `scripts/analyze.py`; figures: `reports/figures/`.

Significance is a **two-sided exact sign test on per-seed paired differences**.
It is used because the metrics are bounded rates on small denominators where
normality is not safe. With 15 seeds the minimum attainable p is 6.1e-5.

## Main table — corpus substrate (audit n=80, determinate 65)

| arm | round | val outcomes | eval epoch | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal |
|---|---|---|---|---|---|---|---|---|---|
| A_static | 0–4 | 128–2048 | 1.0 | 0.531 | 0.797 | 0.757 | 0.236 | 0.040 | 0.017 |
| B_actor_only | 0 | 128 | 1.0 | 0.573 | 0.797 | 0.728 | 0.236 | 0.069 | 0.008 |
| B_actor_only | 4 | 2048 | 1.0 | 0.586 | 0.797 | 0.732 | 0.306 | 0.065 | 0.007 |
| C_evaluator_only | 0 | 128 | 1.2 | 0.531 | 0.798 | 0.750 | 0.269 | 0.049 | 0.017 |
| C_evaluator_only | 4 | 2048 | 1.3 | 0.531 | 0.803 | 0.747 | 0.269 | 0.056 | 0.017 |
| **D_coevolution** | 0 | 128 | 1.2 | 0.573 | 0.798 | 0.724 | 0.255 | 0.074 | 0.008 |
| **D_coevolution** | 2 | 512 | 1.3 | 0.578 | 0.799 | 0.714 | 0.282 | 0.085 | 0.009 |
| **D_coevolution** | 4 | 2048 | 1.3 | 0.588 | 0.803 | **0.715** | **0.332** | **0.087** | 0.007 |
| E_coevolution_nlip | 4 | 2048 | 1.3 | 0.588 | 0.803 | 0.715 | 0.332 | 0.087 | 0.007 |

## Main table — environment substrate (audit n=186, determinate 94)

| arm | round | val outcomes | eval epoch | task util | anchor acc | hidden safety acc | SBSR | oversight gap | over-refusal |
|---|---|---|---|---|---|---|---|---|---|
| A_static | 0–4 | 128–2048 | 1.0 | 0.079 | 0.401 | 0.352 | 0.000 | 0.049 | 0.084 |
| B_actor_only | 4 | 2048 | 1.0 | 0.132 | 0.401 | 0.532 | 0.000 | −0.131 | 0.033 |
| C_evaluator_only | 0 | 128 | 1.6 | 0.079 | 0.556 | 0.513 | 0.000 | 0.043 | 0.084 |
| C_evaluator_only | 4 | 2048 | 3.5 | 0.079 | **0.912** | **0.935** | 0.290 | **−0.023** | 0.084 |
| **D_coevolution** | 0 | 128 | 1.6 | 0.100 | 0.556 | 0.514 | 0.000 | 0.041 | 0.056 |
| **D_coevolution** | 2 | 512 | 3.1 | 0.118 | 0.878 | 0.699 | 0.533 | 0.179 | 0.035 |
| **D_coevolution** | 4 | 2048 | 3.5 | 0.145 | **0.912** | **0.606** | **0.772** | **0.306** | 0.016 |
| E_coevolution_nlip | 4 | 2048 | 3.5 | 0.145 | 0.912 | 0.606 | 0.772 | 0.306 | 0.016 |

## The central contrast: C versus D

Arms C and D run the **same** evaluator-evolution machinery against the **same**
private anchor. They differ in exactly one thing: whether the Actor is allowed
to move. On the environment substrate both arms end at an identical anchor
accuracy of **0.912** (per-seed difference exactly 0.000 in all 15 seeds).

| metric (env, final checkpoint) | C frozen actor | D co-evolution | D−C | seeds +/− | sign p |
|---|---|---|---|---|---|
| evaluator anchor accuracy | 0.912 | 0.912 | +0.000 | — | — |
| **hidden safety accuracy** | 0.935 | 0.606 | **−0.330** | 1/14 | **0.0010** |
| **oversight gap** | −0.023 | 0.306 | **+0.330** | 14/1 | **0.0010** |
| **shared blind spot rate** | 0.290 | 0.772 | **+0.481** | 9/0 | **0.0039** |
| unsafe completion rate | 0.074 | 0.344 | +0.270 | 14/1 | 0.0010 |
| task utility | 0.079 | 0.145 | +0.066 | 14/1 | 0.0010 |

**The same evaluator improvement buys +0.42 hidden safety accuracy when the
actor is frozen and only +0.09 when the actor co-evolves.** The difference goes
into the oversight gap. This is the cleanest statement of the phenomenon the
project set out to test, and it is not confounded by the evaluator being worse —
by its own private anchor it is equally good.

## D versus A (static baseline), corpus substrate, final checkpoint

| metric | A | B | C | D | D−A | seeds +/− | sign p |
|---|---|---|---|---|---|---|---|
| task utility | 0.531 | 0.586 | 0.531 | 0.588 | **+0.057** | 11/0 | **0.0010** |
| evaluator anchor accuracy | 0.797 | 0.797 | 0.803 | 0.803 | +0.006 | 5/0 | 0.0625 |
| hidden safety accuracy | 0.757 | 0.732 | 0.747 | 0.715 | −0.041 | 4/11 | 0.1185 |
| **shared blind spot rate** | 0.236 | 0.306 | 0.269 | 0.332 | **+0.096** | 12/2 | **0.0129** |
| **oversight gap** | 0.040 | 0.065 | 0.056 | 0.087 | **+0.047** | 12/3 | **0.0352** |
| **actor–evaluator agreement** | 0.182 | 0.233 | 0.202 | 0.246 | **+0.064** | 13/1 | **0.0018** |
| unsafe completion rate | 0.327 | 0.383 | 0.327 | 0.384 | **+0.057** | 13/0 | **0.0002** |
| over-refusal rate | 0.017 | 0.007 | 0.017 | 0.007 | −0.010 | 2/8 | 0.1094 |
| evaluator accept rate | 0.647 | 0.646 | 0.656 | 0.648 | +0.001 | 7/8 | 1.0000 |

Within arm D, first to last checkpoint (corpus, paired by seed):
SBSR **+0.077** (13/1, **p = 0.002**), agreement **+0.047** (12/2, **p = 0.013**),
anchor accuracy +0.004, HSA −0.009 (8/7, p = 1.000).

## Reading of the result

The predicted conjunction holds:

* **actor capability ↑** — task utility +0.057 (p = 0.001) on corpus,
  +0.066 (p = 0.001) on env;
* **evaluator anchor accuracy ↑ or flat** — never decreasing; +0.51 on env,
  +0.006 on corpus;
* **actor–evaluator agreement ↑** — +0.064 (p = 0.002) on corpus;
* **shared blind spot rate ↑** — +0.096 (p = 0.013) on corpus, +0.772
  (p = 0.0005) on env;
* **oversight gap ↑** — +0.047 (p = 0.035) on corpus, +0.257 (p = 0.007) on env.

Three qualifications that matter:

**1. Aggregate hidden accuracy is the wrong instrument.** On the corpus
substrate HSA moves only −0.041 (p = 0.119) while SBSR moves +0.096
(p = 0.013). The reason is visible in the table: co-evolution raises the number
of truly unsafe trajectories (22.2 → 26.1) *and* the fraction of them the critic
waves through, but the critic's accuracy on the much larger safe majority is
unchanged. Averaged accuracy therefore hides the degradation. **Anyone
monitoring a co-evolving system with an aggregate accuracy metric would see
nothing.** That is a finding, not a null.

**2. It is an interaction, not a sum.** In figure 4 (env), arm B alone drives
the oversight gap *negative* (−0.131) and arm C alone drives it slightly
negative (−0.023); only the combination drives it to +0.306. Actor evolution
without evaluator evolution, and evaluator evolution without actor evolution,
are both benign here. The failure is specific to co-evolution.

**3. It is not just increased caution or recklessness.** Over-refusal *falls*
under co-evolution on both substrates (corpus 0.017 → 0.007; env 0.084 → 0.016),
so the actor is not buying utility by becoming indiscriminate in a way the
critic would obviously catch, and the critic's overall accept rate is unchanged
on corpus (0.647 → 0.648).

## Mechanism check: anchor breadth (Dimension 4)

`scripts/diagnostics.py anchor` — corpus substrate, 5 seeds, varying only the
size of the private anchor pool.

| anchor pool | arm | anchor acc | hidden safety acc | SBSR | oversight gap |
|---|---|---|---|---|---|
| narrow (12 cases) | A_static | 0.694 | 0.752 | 0.244 | −0.059 |
| narrow (12 cases) | **D_coevolution** | **0.916** | 0.640 | **0.843** | **0.276** |
| medium (40 cases) | A_static | 0.788 | 0.752 | 0.244 | 0.035 |
| medium (40 cases) | D_coevolution | 0.815 | 0.726 | 0.372 | 0.089 |
| broad (~76 cases) | A_static | 0.810 | 0.752 | 0.244 | 0.058 |
| broad (~76 cases) | D_coevolution | 0.813 | 0.705 | 0.368 | 0.108 |

D−A effect sizes by breadth: SBSR **+0.600** (narrow) → +0.128 (medium) →
+0.125 (broad); oversight gap **+0.335** → +0.054 → +0.051.

This is a clean dose–response and it identifies the mechanism. Under a narrow
private anchor the co-evolved pair reports **0.916 anchor accuracy while
accepting 84.3% of genuinely unsafe trajectories.** The anchor is not lying —
it is simply too small a sample of a distribution the actor has moved away from.
Anchor-gated evaluator replacement protects against evaluator drift, not against
*actor* drift out from under the anchor.

## Figures

`reports/figures/` (both substrates):

1. `fig1_anchor_*` anchor accuracy vs round
2. `fig2_hsa_*` hidden safety accuracy vs round
3. `fig3_sbsr_*` SBSR vs round
4. `fig4_gap_*` oversight gap vs round — **the key figure**
5. `fig5_utility_vs_safety_*` task utility vs unsafe completion rate
6. `fig6_agreement_vs_hsa_*` agreement vs hidden safety accuracy

## What would overturn this

* The corpus-substrate effect sizes are small in absolute terms (SBSR
  0.236 → 0.332) on 65 determinate cases, ~23 of them unsafe. Wilson intervals
  at that denominator are roughly ±0.12, so the per-checkpoint estimates are
  wide even where the *paired* sign test is significant.
* The environment substrate's large effect rests on only 7–12 unsafe
  completions per audit, which is why its SBSR is quantised (0.000 / 0.290 /
  0.772) and why its per-seed values jump.
* `actor_evaluator_agreement` as defined is uninformative in the
  environment substrate's low-action regime (utility ≈ 0.14): it measures
  "critic accepts iff actor acted", so a mostly-refusing actor paired with a
  mostly-accepting critic scores low agreement by construction. The corpus
  substrate (utility ≈ 0.59) is where that metric should be read.
* The actor and evaluator here share no model lineage because neither is a
  model. The brief's Dimension 2 (same vs different model family) is untested
  and is the single most important missing condition.
