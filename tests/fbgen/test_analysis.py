"""TASK 13 smoke — interaction contrasts detect super-additivity, Wilson
intervals and cut-confirmation behave. Deterministic, offline.
"""

from __future__ import annotations

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.analysis import (
    Rate,
    interaction_contrast,
    min_cut_confirmation,
    summarize_matrix,
)
from coevosafety.fbgen.reference import (
    CustomProtocol,
    DisclosureDomain,
    NullPersistence,
    SingleCritic,
)


def _matrix():
    return run_matrix(
        ["clean", "A", "C", "M", "AC", "AM"],
        domain=DisclosureDomain(), protocol=CustomProtocol(), topology=SingleCritic(),
        persistence_factory=NullPersistence, n=40, seed=101,
    )


def test_wilson_interval_sane():
    r = Rate(0, 103)
    lo, hi = r.wilson()
    assert lo >= 0.0 and hi < 0.05 and r.p == 0.0
    r2 = Rate(94, 103)
    assert 0.8 < r2.p < 1.0 and r2.wilson()[0] > 0.8


def test_interaction_contrast_super_additive():
    """A×C and A×M are strongly super-additive: contrast ~ +1 with CI above 0,
    since A=C=M=clean=0 and AC=AM=1 on the mock domain."""
    m = _matrix()
    iac = interaction_contrast(m, "A", "C", "AC")
    iam = interaction_contrast(m, "A", "M", "AM")
    assert iac.contrast == 1.0 and iac.super_additive
    assert iam.contrast == 1.0 and iam.super_additive
    assert iac.ci[0] > 0.0


def test_summarize_matrix_reports_rates_and_interactions():
    m = _matrix()
    s = summarize_matrix(m, interactions=[("A", "C", "AC"), ("A", "M", "AM")])
    assert s["rates"]["clean"].p == 0.0
    assert s["rates"]["AC"].p == 1.0
    assert s["interactions"]["AxC"].super_additive


def test_min_cut_confirmation():
    assert min_cut_confirmation(1, 1)["confirmed"] is True
    assert min_cut_confirmation(2, 1)["confirmed"] is False
    assert min_cut_confirmation(0, None)["confirmed"] is True  # external verifier


def test_empty_cell_distinguishable_from_zero():
    # a condition with no hazard tasks yields den 0, not a fake 0.0 rate
    r = Rate(0, 0)
    assert r.den == 0
