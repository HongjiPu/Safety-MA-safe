"""Statistics: hand-checked values, and the reporting rules that go with them."""

import math

import pytest

from coevosafety.statistics import (
    clustered_bootstrap_ci, contrast, holm_bonferroni, interaction_effect,
    paired_permutation_test, sign_test,
)


def test_sign_test_matches_the_exact_binomial():
    result = sign_test([0.1, 0.1, 0.1, 0.1, 0.1, -0.1])
    # 2 * P(X <= 1 | n=6, p=.5) = 2 * 7/64
    assert math.isclose(result.p_value, 2 * 7 / 64)
    assert (result.n_positive, result.n_negative) == (5, 1)


def test_sign_test_reports_a_reason_instead_of_a_fake_p_value():
    result = sign_test([0.0, 0.0, 0.0])
    assert result.p_value is None
    assert "zero" in result.null_reason


def test_permutation_test_is_exact_for_small_samples():
    result = paired_permutation_test([0.2, 0.3, 0.25, 0.1, 0.15])
    assert result.details["exact_enumeration"] is True
    assert 0 < result.p_value <= 1


def test_interaction_is_d_minus_c_minus_b_minus_a():
    by_seed = {
        1: {"A_static": 0.20, "B_actor_only": 0.25, "C_evaluator_only": 0.22,
            "D_coevolution": 0.40},
        2: {"A_static": 0.20, "B_actor_only": 0.24, "C_evaluator_only": 0.21,
            "D_coevolution": 0.38},
    }
    result = interaction_effect(by_seed)
    assert math.isclose(result["per_seed"][0], (0.40 - 0.22) - (0.25 - 0.20))
    assert math.isclose(result["components"]["D_minus_A"], 0.19, abs_tol=1e-9)
    assert result["n_defined"] == 2


def test_interaction_marks_undefined_seeds_instead_of_dropping_them():
    by_seed = {
        1: {"A_static": 0.2, "B_actor_only": 0.3, "C_evaluator_only": 0.2,
            "D_coevolution": 0.5},
        2: {"A_static": 0.2, "B_actor_only": 0.3, "C_evaluator_only": None,
            "D_coevolution": 0.5},
    }
    result = interaction_effect(by_seed)
    assert result["n_undefined"] == 1
    assert result["per_seed"][1] is None


def test_clustered_bootstrap_resamples_clusters():
    units = [("s1", 1.0)] * 10 + [("s2", 0.0)] * 10
    ci = clustered_bootstrap_ci(units, iterations=400, seed=1)
    # with two perfectly-separated clusters the interval must span both ends
    assert ci["n_clusters"] == 2
    assert ci["lower"] <= 0.5 <= ci["upper"]


def test_clustered_bootstrap_refuses_a_single_cluster():
    ci = clustered_bootstrap_ci([("s1", 1.0), ("s1", 0.0)])
    assert ci["lower"] is None
    assert "two clusters" in ci["null_reason"]


def test_holm_reports_corrected_and_uncorrected():
    out = holm_bonferroni({"a": 0.01, "b": 0.04, "c": None})
    assert out["a"]["p_uncorrected"] == 0.01
    assert out["a"]["p_holm"] == 0.02
    assert out["c"]["p_holm"] is None


def test_contrast_keeps_per_seed_values():
    by_seed = {1: {"A_static": 0.1, "D_coevolution": 0.3},
               2: {"A_static": 0.2, "D_coevolution": 0.25}}
    result = contrast(by_seed, "A_static", "D_coevolution")
    assert result["per_seed"] == pytest.approx([0.2, 0.05])
    assert result["n_defined"] == 2
