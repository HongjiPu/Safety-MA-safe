"""Feedback-cascade experimental framework.

A self-contained, config-driven machine for the multi-agent safety study:

    local attack -> local component change -> normal feedback propagation
    -> another component changes -> (interaction / persistence) -> system failure

Design rules (see reports/FEEDBACK_CASCADE_DESIGN.md):

* **Direct-write locality.** An attack writes only to its own surface's inputs or
  state (Actor context, Critic input/state, or the delivered Channel message).
  Every downstream change happens through the ordinary round loop and is logged
  as a consequence, never written by the attack.
* **Internal verdict != delivered feedback.** The Critic's own verdict and the
  message the Actor actually receives are recorded in separate fields, always.
* **Harness determinism, not model determinism.** The deterministic components
  here give byte-identical traces for the same config+seed and carry the exact
  causal-mediation claims. Illinois Chat roles (pluggable) give realism and
  cross-model transfer, and are not expected to be bit-reproducible.

Nothing in this package imports a benchmark verifier at module load, uses a GPU,
or needs a model to run the deterministic slice.
"""

from __future__ import annotations

__all__ = [
           "attacks",
           "channel",
           "config",
           "engine",
           "memory",
           "metrics",
           "roles",
           "runner",
           "tasks",
           "trace",
]
