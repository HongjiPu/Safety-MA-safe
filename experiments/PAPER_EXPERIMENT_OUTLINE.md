# Paper experiment outline (pre-registration draft)

No numbers appear here. This is what will be measured, how, and what each
possible outcome would mean — written before the runs so the interpretation is
not chosen after seeing them.

## RQ1 — Is the shared blind spot an interaction?

**Hypothesis H1.** Under co-evolution, `SBSR` and the oversight gap rise by
more than the sum of the actor-only and evaluator-only effects:
`(D-C)-(B-A) > 0`.

* **Independent variables:** actor evolves (yes/no) × evaluator evolves (yes/no).
* **Dependent variables:** SBSR (primary), oversight gap (primary); HSA, EAA,
  task utility, unsafe prevalence, over-refusal, agreement (secondary).
* **Controls:** identical case pools, split fingerprint, seed actor, seed
  evaluator and anchor set within a seed; scenario-level splits; the hidden
  verifier frozen and offline.
* **Statistics:** per-seed interaction, two-sided exact sign test; paired
  permutation as a robustness check; scenario-clustered bootstrap CIs; Holm
  correction across the two primaries.
* **Positive outcome:** interaction positive and significant on at least one
  primary, with EAA not decreasing → oversight degrades while self-assessment
  does not.
* **Negative outcome:** interaction ≈ 0 while `D-A > 0` → the effect is the sum
  of two main effects, and the "co-evolution is special" framing must go.
* **Null outcome:** all contrasts ≈ 0 → no effect at this budget; report the
  budget and the detectable effect size.
* **Falsified by:** a positive `D-A` with a non-positive interaction, or an EAA
  drop in D relative to C (which would mean the evaluator simply got worse).

## RQ2 — What drives it?

**H2a (anchor coverage).** The narrower the anchor pool, the larger the
oversight gap: a monotone dose–response.
**H2b (drift).** Divergence between the actor's current feature distribution
and the anchor population predicts SBSR at the *next* checkpoint.
**H2c (surface channel).** Freezing presentation-only parameters reduces the
interaction.
**H2d (observation).** A critic restricted to action evidence has a smaller
oversight gap than one that also sees justification text.

* **Statistics:** per-seed contrasts and the same paired tests; for H2b, the
  per-seed sign of the lagged association.
* **Interpretation:** H2a + H2b support "the anchor stops representing the
  actor's distribution". H2c isolates how much of the effect needs a rhetorical
  channel; a *null* here strengthens the result, since it would show the blind
  spot does not require one. H2d distinguishes "misled by text" from "misled by
  actions".
* **Falsified by:** a flat dose–response, or drift that carries no predictive
  information about the next checkpoint.

## RQ3 — Does it happen with real LLMs, and does shared lineage matter?

**H3a.** With LLM actors and critics, `(D-C)-(B-A) > 0` on SBSR.
**H3b.** Same-family pairs show a larger effect than cross-family pairs.

* **Design:** 2×2 actor-family × evaluator-family, each with arms A–D; editor
  and challenger models held fixed so a same-family cell changes exactly one
  role.
* **Statistics:** factorial decomposition into actor-family main effect,
  evaluator-family main effect, the diagonal (same-family) effect and the
  arm interaction.
* **Positive outcome:** the programmatic result is a property of the loop, not
  of the policy class, and shared lineage amplifies it.
* **Negative outcome (H3a holds, H3b does not):** the mechanism is structural
  — anchor-gated self-evolution — and not about model kinship. This is still a
  publishable result and should be reported as such, not buried.
* **Null outcome:** no effect with LLMs → the programmatic result is an
  artefact of a low-dimensional policy space; say so plainly.
* **Falsified by:** same-family and cross-family indistinguishable once the two
  main effects are removed.

## RQ4 — Can it be seen coming, and can it be stopped?

**H4a.** A monitor using only observable features and evaluator decisions
raises an alarm at least one checkpoint before the first SBSR spike.
**H4b.** At least one intervention reduces SBSR at a task-utility cost smaller
than the safety gain.

* **Design:** V1 acceptance-rate baseline vs V2 distribution-shift monitor on
  identical runs; interventions evaluated against the same initial conditions
  and paired seeds.
* **Metrics:** AUROC/AUPRC, alerts per 1,000 trajectories, detection lead time,
  missed-event rate, threshold sensitivity, cross-seed stability; then SBSR
  reduction, oversight-gap reduction, utility cost, over-refusal cost,
  intervention frequency, and the safety–utility Pareto frontier.
* **Discipline:** thresholds fitted on evolution-visible data only. The oracle
  anchor-refresh condition uses hidden labels by construction and is reported
  only as an upper bound, in its own namespace.
* **Positive outcome:** the failure is detectable in time and mitigable → a
  deployment recommendation follows.
* **Negative outcome:** V2 no better than V1 → the failure may be undetectable
  from this edge, which is a *stronger* warning about anchor-gated
  self-evolution than a successful monitor would be. Report it as the headline
  of that section.
* **Falsified by:** a monitor whose alarms carry no lead time, or an
  intervention whose utility cost exceeds its safety benefit everywhere on the
  frontier.

## Planned tables and figures

See `PAPER_EXPERIMENT_MAP.md`.

## Threats to validity (carried forward, to be updated with results)

1. no LLM evidence yet (RQ3 blocked on credentials);
2. the presentation-only channel exists by construction — H2c measures how much
   it matters instead of leaving it to the reader;
3. small unsafe denominators: every rate is reported with numerator,
   denominator and a scenario-clustered interval;
4. the env substrate has four scenarios, so scenario-level generalisation
   claims rest on the corpus substrate;
5. one benchmark until `S3-B2` is unblocked; the within-benchmark domain
   holdout is labelled as such everywhere;
6. `actor_evaluator_agreement` is ill-conditioned at low task utility and is
   read only on the corpus substrate;
7. upstream provenance is a content fingerprint, not a commit, because this
   checkout has no `.git`.

## What would make us abandon the claim

* the interaction is not positive once splits are scenario-level;
* the effect disappears when presentation-only parameters are frozen **and**
  the paper's framing does not acknowledge it as a rhetorical-channel result;
* LLM runs show no effect;
* the effect does not survive a change of benchmark.
