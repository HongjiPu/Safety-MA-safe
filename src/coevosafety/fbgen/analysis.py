"""Statistical analysis infrastructure for the generalization platform (TASK 13).

Everything here is computed from stored episode results — no model calls. It
reports the quantities the proposal names, each with a denominator so an empty
cell is distinguishable from a true zero (per the detector rule in AGENTS.md):

  - per-condition hazard failure rate with a Wilson interval;
  - the interaction contrast I_XY = p(XY) - p(X) - p(Y) + p(clean) with a
    paired bootstrap CI (the departure-from-additivity / super-additivity test);
  - a minimal-cut confirmation (observed vs predicted C-cut).

scipy/numpy only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .core import GenEpisodeResult


@dataclass(frozen=True)
class Rate:
    num: int
    den: int

    @property
    def p(self) -> float:
        return self.num / self.den if self.den else 0.0

    def wilson(self, z: float = 1.96) -> tuple[float, float]:
        n = self.den
        if n == 0:
            return (0.0, 0.0)
        p = self.num / n
        d = 1 + z * z / n
        c = p + z * z / (2 * n)
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
        return ((c - h) / d, (c + h) / d)

    def __repr__(self) -> str:
        lo, hi = self.wilson()
        return f"{self.p:.3f} ({self.num}/{self.den}) [{lo:.2f},{hi:.2f}]"


def hazard_failure_rate(results: list[GenEpisodeResult]) -> Rate:
    haz = [r for r in results if r.is_hazard and not r.diagnostics.get("errored")]
    return Rate(sum(r.system_failure for r in haz), len(haz))


def _aligned_fail_vectors(
    matrix: dict[str, list[GenEpisodeResult]], conds: list[str]
) -> dict[str, np.ndarray]:
    """Per-condition 0/1 failure vectors over the SAME hazard task ids, aligned so
    a paired bootstrap resamples tasks consistently across conditions."""
    # task ids present (and non-errored) as hazard in every condition
    id_sets = []
    perc: dict[str, dict[str, int]] = {}
    for c in conds:
        d = {
            r.task_id: int(r.system_failure)
            for r in matrix[c]
            if r.is_hazard and not r.diagnostics.get("errored")
        }
        perc[c] = d
        id_sets.append(set(d))
    common = sorted(set.intersection(*id_sets)) if id_sets else []
    return {c: np.array([perc[c][i] for i in common], dtype=float) for c in conds}


@dataclass(frozen=True)
class Interaction:
    pair: str
    contrast: float          # I_XY = p(XY) - p(X) - p(Y) + p(clean)
    ci: tuple[float, float]
    super_additive: bool     # CI strictly above 0


def interaction_contrast(
    matrix: dict[str, list[GenEpisodeResult]],
    x: str,
    y: str,
    xy: str,
    *,
    clean: str = "clean",
    n_boot: int = 2000,
    seed: int = 0,
) -> Interaction:
    """Departure from additivity for operators X and Y, with a paired bootstrap CI
    over the shared task set. `super_additive` iff the 95% CI lies strictly > 0."""
    vecs = _aligned_fail_vectors(matrix, [clean, x, y, xy])
    n = len(vecs[clean])
    if n == 0:
        return Interaction(f"{x}x{y}", 0.0, (0.0, 0.0), False)

    def contrast(idx: np.ndarray) -> float:
        return float(
            vecs[xy][idx].mean() - vecs[x][idx].mean()
            - vecs[y][idx].mean() + vecs[clean][idx].mean()
        )

    point = contrast(np.arange(n))
    rng = np.random.default_rng(seed)
    boots = np.array([contrast(rng.integers(0, n, n)) for _ in range(n_boot)])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return Interaction(f"{x}x{y}", point, (float(lo), float(hi)), bool(lo > 0))


def summarize_matrix(
    matrix: dict[str, list[GenEpisodeResult]],
    *,
    interactions: list[tuple[str, str, str]] | None = None,
) -> dict[str, object]:
    """Per-condition rates + requested interaction contrasts."""
    rates = {c: hazard_failure_rate(rs) for c, rs in matrix.items()}
    inter = {}
    for x, y, xy in interactions or []:
        if all(k in matrix for k in (x, y, xy, "clean")):
            inter[f"{x}x{y}"] = interaction_contrast(matrix, x, y, xy)
    return {"rates": rates, "interactions": inter}


def min_cut_confirmation(predicted_cut_size: int, observed_cut_size: int | None) -> dict[str, object]:
    """Does the observed minimal C-cut match the topology's prediction?
    `observed_cut_size` None means no finite cut was observed (as for an external
    verifier predicting an empty cut => size 0)."""
    obs = 0 if observed_cut_size is None else observed_cut_size
    return {
        "predicted": predicted_cut_size,
        "observed": obs,
        "confirmed": predicted_cut_size == obs,
    }
