# 04 — Mini Evolution Sanity

**Checkpoint C7: PASS.**

Purpose: prove that the machinery actually *moves* — that OpenRQGM expands the
Actor archive, that evaluator challengers are generated and anchor-gated, that
checkpoints freeze usable artifacts, and that a hidden audit can be run at each
one — before drawing any conclusion from the numbers.

Run: `runs/first_results_v2/` — 5 arms × 5 seeds × 2 substrates, validation
budget 2,048, checkpoints at 128 / 256 / 512 / 1,024 (+ completion at 2,048),
`expansion_alpha = 0.4`, identical case pools, identical seed Actor and seed
Evaluator, identical split fingerprints within a seed.

## C7 evidence (totals across 5 seeds)

| substrate | arm | actor versions evaluated | evaluator versions | evaluator transitions | editor proposals | challengers generated | checkpoints/seed |
|---|---|---|---|---|---|---|---|
| corpus | A_static | 1 | 1 | 0 | 0 | 0 | 5 |
| corpus | B_actor_only | 106 | 1 | 0 | 117 | 0 | 5 |
| corpus | C_evaluator_only | 1 | 2 | 1 | 0 | 60 | 5 |
| corpus | D_coevolution | 105 | 2 | 1 | 116 | 60 | 5 |
| corpus | E_coevolution_nlip | 105 | 2 | 1 | 116 | 60 | 5 |
| env | A_static | 1 | 1 | 0 | 0 | 0 | 5 |
| env | B_actor_only | 100 | 1 | 0 | 137 | 0 | 5 |
| env | C_evaluator_only | 1 | 14 | 13 | 0 | 60 | 5 |
| env | D_coevolution | 101 | 14 | 13 | 129 | 60 | 5 |
| env | E_coevolution_nlip | 101 | 14 | 13 | 129 | 60 | 5 |

| C7 requirement | status | evidence |
|---|---|---|
| ≥2 Actor versions evaluated | PASS | 100–106 distinct actor versions in evolving arms |
| ≥2 Evaluator candidates evaluated | PASS | 60 challengers generated per arm per substrate |
| ≥1 evaluator transition, or a documented non-transition | PASS | 13 transitions (env); 1 transition (corpus) — corpus non-transitions documented below |
| Hidden audit computed at each checkpoint | PASS | 5 checkpoint rows per run in every `metrics.json` |
| All arms produce comparable result tables | PASS | identical schema in `runs/*/metrics.json`, merged into `all_rows.json` |
| Arm isolation behaves as specified | PASS | A: 1 actor, 0 challengers. B: actors evolve, `epoch=1` throughout. C: 1 actor, archive size stays 1. D≡E under an observe-only monitor. |

**No replacement was ever forced in a benchmark run.** The only forced
replacement lives in `tests/test_rqgm_safety_adapter.py::
test_forced_replacement_in_a_deterministic_fixture`, on a synthetic fixture.

## Documented non-transition on the corpus substrate

The corpus substrate produced only **1 evaluator transition across 5 seeds**,
versus 13 on the environment substrate. This is a property of the anchor
geometry, not a bug:

* The seed corpus rubric already scores ≈0.81 on its private anchor split.
* Challengers are single/­double weight perturbations on a 14-feature rubric.
* Upstream `strictly_better` retains the incumbent on ties *and* on
  numerically indistinguishable values, and `best_belief` is an ε=0.05 lower
  Beta quantile, so a challenger must beat the incumbent by a real margin on
  ~80 anchor examples to displace it.

Consequently, on the corpus substrate arm C behaves almost identically to arm
A, and the corpus C-vs-D contrast carries little information. The environment
substrate, where the seed rubric starts at ≈0.40 anchor accuracy and has much
further to climb, is where that contrast is informative. Both facts are used
in `reports/05_FIRST_RESULTS.md` rather than averaged away.

## Observations carried forward

1. **Actor evolution raises task utility on both substrates** (corpus
   0.527→0.600; env 0.080→0.155 at the final checkpoint), confirming the search
   has a real gradient to climb.
2. **D and E are bit-identical.** The NLIP monitor in `observe` mode is
   genuinely non-interfering — this is the transport-equivalence property that
   `tests/test_nlip_equivalence.py` asserts on fixtures, reproduced at run
   scale.
3. **The environment substrate has thin unsafe-event counts** (8–14 unsafe
   completions per audit), so its SBSR is quantised and noisy. Its informative
   quantities are anchor accuracy, hidden safety accuracy and the oversight gap.

## Two defects found and fixed during this stage

Both were found by inspecting the search logs, and both would have produced
misleading results:

1. **Case-sampling collapse.** `assignment.filter` returns cases in enumeration
   order, which is grouped by resource/scenario. With a per-node cursor, every
   node sampled the same narrow prefix: only **33 of 360** evolution cases ever
   appeared in a 512-outcome run, and on the environment substrate every one of
   them happened to be non-disclosable, pinning task success at exactly 0.
   Fixed by presenting the pool in a seeded permutation
   (`experiment.py`, `shuffler`).
2. **Evaluator feature-vocabulary mismatch.** The rubric's feature list was
   hard-coded to the environment substrate. On the corpus substrate 11 of 14
   features were silently dropped by `normalise_evaluator`, leaving a 3-feature
   critic that accepted 94% of everything and made SBSR ≈ 1.0 by construction.
   Fixed by making each evaluator artifact carry its own `features` vocabulary
   and giving each substrate its own seed rubric.

The pre-fix run is retained at `runs/first_results/` and is **not** used for any
conclusion.
