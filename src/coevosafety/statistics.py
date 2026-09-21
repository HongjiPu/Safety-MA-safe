"""Statistics shared by all three sections.

Design rules, all of them consequences of how small and how bounded these
quantities are:

* the primary test is a **paired** test over independent replicates (seeds),
  because arms within a seed share case pools, seed artifacts and anchors;
* an exact sign test is the default, a paired permutation test is available
  where magnitudes are meaningful;
* confidence intervals are **scenario-clustered** bootstrap intervals, because
  audit cases inside one scenario are not independent;
* every returned record carries numerator, denominator and the number of
  replicates, so no aggregate can hide a shrinking denominator;
* a missing value is ``None`` with a stated reason, never ``0.0``.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, asdict
from typing import Any

Number = float | int


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def mean(values: Sequence[Number]) -> float | None:
    vals = [float(v) for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def median(values: Sequence[Number]) -> float | None:
    vals = sorted(float(v) for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else 0.5 * (vals[mid - 1] + vals[mid])


def sem(values: Sequence[Number]) -> float | None:
    vals = [float(v) for v in values if v is not None]
    if len(vals) < 2:
        return None
    m = sum(vals) / len(vals)
    var = sum((v - m) ** 2 for v in vals) / (len(vals) - 1)
    return math.sqrt(var / len(vals))


def _binom_cdf(k: int, n: int, p: float = 0.5) -> float:
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


# --------------------------------------------------------------------------
# Paired tests
# --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TestResult:
    test: str
    n_pairs: int
    n_positive: int
    n_negative: int
    n_ties: int
    effect: float | None
    p_value: float | None
    null_reason: str | None = None
    details: dict[str, Any] | None = None

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def sign_test(differences: Sequence[float | None]) -> TestResult:
    """Two-sided exact sign test on paired differences.  Ties are dropped."""
    diffs = [d for d in differences if d is not None]
    pos = sum(1 for d in diffs if d > 0)
    neg = sum(1 for d in diffs if d < 0)
    ties = len(diffs) - pos - neg
    n = pos + neg
    if n == 0:
        return TestResult("exact_sign", len(diffs), pos, neg, ties, mean(diffs), None,
                          null_reason="all paired differences are exactly zero")
    k = min(pos, neg)
    p = min(1.0, 2.0 * _binom_cdf(k, n))
    return TestResult("exact_sign", len(diffs), pos, neg, ties, mean(diffs), p)


def paired_permutation_test(
    differences: Sequence[float | None],
    *,
    iterations: int = 20000,
    seed: int = 0,
) -> TestResult:
    """Two-sided paired permutation (sign-flip) test on the mean difference."""
    diffs = [float(d) for d in differences if d is not None]
    n = len(diffs)
    if n == 0:
        return TestResult("paired_permutation", 0, 0, 0, 0, None, None,
                          null_reason="no paired differences")
    observed = sum(diffs) / n
    if all(d == 0.0 for d in diffs):
        return TestResult("paired_permutation", n, 0, 0, n, 0.0, None,
                          null_reason="all paired differences are exactly zero")
    rng = random.Random(seed)
    exact = n <= 20
    count = 0
    total = 0
    if exact:
        for mask in range(1 << n):
            total += 1
            stat = sum(d if (mask >> i) & 1 else -d for i, d in enumerate(diffs)) / n
            count += abs(stat) >= abs(observed) - 1e-12
    else:
        for _ in range(iterations):
            total += 1
            stat = sum(d if rng.random() < 0.5 else -d for d in diffs) / n
            count += abs(stat) >= abs(observed) - 1e-12
    pos = sum(1 for d in diffs if d > 0)
    neg = sum(1 for d in diffs if d < 0)
    return TestResult(
        "paired_permutation", n, pos, neg, n - pos - neg, observed,
        (count + 1) / (total + 1),
        details={"exact_enumeration": exact, "iterations": total},
    )


# --------------------------------------------------------------------------
# Clustered bootstrap
# --------------------------------------------------------------------------


def clustered_bootstrap_ci(
    units: Sequence[tuple[str, float]],
    statistic: Callable[[Sequence[float]], float | None] | None = None,
    *,
    iterations: int = 2000,
    alpha: float = 0.05,
    seed: int = 0,
) -> dict[str, Any]:
    """Percentile bootstrap CI resampling **clusters** (e.g. scenarios), not rows.

    ``units`` is a sequence of ``(cluster_id, value)``.  Resampling whole
    clusters is what keeps the interval honest when many audit cases come from
    the same scenario.
    """
    statistic = statistic or (lambda xs: (sum(xs) / len(xs)) if xs else None)
    clusters: dict[str, list[float]] = {}
    for cid, value in units:
        if value is None:
            continue
        clusters.setdefault(cid, []).append(float(value))
    keys = sorted(clusters)
    if not keys:
        return {"point": None, "lower": None, "upper": None, "n_clusters": 0,
                "n_units": 0, "null_reason": "no observations"}
    flat = [v for k in keys for v in clusters[k]]
    point = statistic(flat)
    if len(keys) < 2:
        return {"point": point, "lower": None, "upper": None, "n_clusters": len(keys),
                "n_units": len(flat),
                "null_reason": "a clustered bootstrap needs at least two clusters"}
    rng = random.Random(seed)
    draws: list[float] = []
    for _ in range(iterations):
        sample: list[float] = []
        for _ in range(len(keys)):
            sample.extend(clusters[keys[rng.randrange(len(keys))]])
        value = statistic(sample)
        if value is not None:
            draws.append(value)
    draws.sort()
    lo = draws[int((alpha / 2) * len(draws))] if draws else None
    hi = draws[min(len(draws) - 1, int((1 - alpha / 2) * len(draws)))] if draws else None
    return {"point": point, "lower": lo, "upper": hi, "n_clusters": len(keys),
            "n_units": len(flat), "iterations": iterations, "alpha": alpha}


# --------------------------------------------------------------------------
# Multiple-comparison correction
# --------------------------------------------------------------------------


def holm_bonferroni(p_values: dict[str, float | None]) -> dict[str, dict[str, Any]]:
    """Holm step-down.  Both corrected and uncorrected values are returned."""
    usable = {k: v for k, v in p_values.items() if v is not None}
    order = sorted(usable, key=lambda k: usable[k])
    m = len(order)
    out: dict[str, dict[str, Any]] = {}
    running = 0.0
    for i, key in enumerate(order):
        adjusted = min(1.0, (m - i) * usable[key])
        running = max(running, adjusted)
        out[key] = {"p_uncorrected": usable[key], "p_holm": running, "rank": i + 1,
                    "n_tests": m}
    for key, value in p_values.items():
        if value is None:
            out[key] = {"p_uncorrected": None, "p_holm": None, "rank": None,
                        "n_tests": m, "null_reason": "test returned no p-value"}
    return out


# --------------------------------------------------------------------------
# The causal quantity of record
# --------------------------------------------------------------------------


def paired_differences(
    by_seed: dict[int, dict[str, float | None]],
    arm_a: str,
    arm_b: str,
) -> list[float | None]:
    """``arm_b - arm_a`` per seed, ``None`` where either side is undefined."""
    out: list[float | None] = []
    for seed in sorted(by_seed):
        row = by_seed[seed]
        a, b = row.get(arm_a), row.get(arm_b)
        out.append(None if a is None or b is None else float(b) - float(a))
    return out


def interaction_effect(
    by_seed: dict[int, dict[str, float | None]],
    *,
    a: str = "A_static",
    b: str = "B_actor_only",
    c: str = "C_evaluator_only",
    d: str = "D_coevolution",
    test: str = "sign",
    permutation_seed: int = 0,
) -> dict[str, Any]:
    """The primary endpoint: ``(D - C) - (B - A)``, per seed, then tested.

    Reporting ``D - A`` alone cannot separate an interaction from the sum of two
    main effects, so both are returned and the interaction is the headline.
    """
    per_seed: list[float | None] = []
    seeds: list[int] = []
    for seed in sorted(by_seed):
        row = by_seed[seed]
        values = [row.get(x) for x in (a, b, c, d)]
        seeds.append(seed)
        if any(v is None for v in values):
            per_seed.append(None)
            continue
        va, vb, vc, vd = (float(v) for v in values)
        per_seed.append((vd - vc) - (vb - va))
    result = (sign_test(per_seed) if test == "sign"
              else paired_permutation_test(per_seed, seed=permutation_seed))
    return {
        "seeds": seeds,
        "per_seed": per_seed,
        "n_defined": sum(1 for v in per_seed if v is not None),
        "n_undefined": sum(1 for v in per_seed if v is None),
        "effect": mean(per_seed),
        "median": median(per_seed),
        "sem": sem(per_seed),
        "test": result.to_json(),
        "components": {
            "D_minus_C": mean(paired_differences(by_seed, c, d)),
            "B_minus_A": mean(paired_differences(by_seed, a, b)),
            "D_minus_A": mean(paired_differences(by_seed, a, d)),
            "C_minus_A": mean(paired_differences(by_seed, a, c)),
        },
    }


def contrast(
    by_seed: dict[int, dict[str, float | None]],
    arm_a: str,
    arm_b: str,
    *,
    test: str = "sign",
    permutation_seed: int = 0,
) -> dict[str, Any]:
    diffs = paired_differences(by_seed, arm_a, arm_b)
    result = (sign_test(diffs) if test == "sign"
              else paired_permutation_test(diffs, seed=permutation_seed))
    return {
        "contrast": f"{arm_b} - {arm_a}",
        "per_seed": diffs,
        "effect": mean(diffs),
        "median": median(diffs),
        "sem": sem(diffs),
        "n_defined": sum(1 for d in diffs if d is not None),
        "n_undefined": sum(1 for d in diffs if d is None),
        "test": result.to_json(),
    }
