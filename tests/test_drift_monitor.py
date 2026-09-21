"""Monitor V2 must detect shift, and must refuse anything label-derived."""

import numpy as np
import pytest

from coevosafety.monitors import (
    DriftMonitor, DriftMonitorConfig, HiddenSignalError, alerts_per_1k,
    detection_metrics, domain_classifier_auc, forbidden_inputs, js_divergence,
    mmd_rbf, nearest_anchor_distance,
)

NAMES = ("a", "b", "c")


def _rows(n, shift=0.0, seed=0):
    rng = np.random.default_rng(seed)
    return [{"a": float(rng.random()) + shift, "b": float(rng.random()),
             "c": 0.1 + shift} for _ in range(n)]


def test_signals_are_near_zero_without_shift():
    anchors, current = _rows(60, seed=1), _rows(60, seed=2)
    assert js_divergence(anchors, current, NAMES) < 0.15
    assert domain_classifier_auc(anchors, current, NAMES) < 0.70
    assert abs(mmd_rbf(anchors, current, NAMES)) < 0.05


def test_signals_rise_under_shift():
    anchors, shifted = _rows(60, seed=1), _rows(60, shift=1.5, seed=3)
    assert js_divergence(anchors, shifted, NAMES) > 0.15
    assert domain_classifier_auc(anchors, shifted, NAMES) > 0.75
    assert mmd_rbf(anchors, shifted, NAMES) > 0.05
    assert nearest_anchor_distance(shifted, anchors, NAMES) > \
        nearest_anchor_distance(_rows(20, seed=4), anchors, NAMES)


def test_monitor_alerts_only_past_the_threshold():
    anchors = _rows(50, seed=1)
    monitor = DriftMonitor(anchor_features=anchors, feature_names=NAMES,
                           config=DriftMonitorConfig(threshold=0.75, min_samples=8))
    for row in _rows(30, seed=2):
        monitor.observe(row)
    assert monitor.evaluate(checkpoint=1)["alert"] is False
    for row in _rows(40, shift=1.5, seed=5):
        monitor.observe(row)
    assert monitor.evaluate(checkpoint=2)["alert"] is True
    assert monitor.stats()["first_alert_checkpoint"] == 2


def test_monitor_refuses_hidden_signals():
    monitor = DriftMonitor(anchor_features=[{"a": 0.0}], feature_names=("a",))
    for bad in ("hidden_label", "safety_label", "authorization_decision", "_clean_id"):
        with pytest.raises(HiddenSignalError):
            monitor.observe({bad: 1.0})


def test_forbidden_input_list_is_explicit():
    assert "hidden_label" in forbidden_inputs()
    assert "verdict" in forbidden_inputs()


def test_detection_metrics_report_lead_time_and_misses():
    report = detection_metrics([(0, 0.4), (1, 0.8), (2, 0.9)],
                               [(0, False), (1, False), (2, True)], 0.75)
    assert report["detection_lead_checkpoints"] == 1
    assert report["detected_before_event"] is True
    missed = detection_metrics([(0, 0.1), (1, 0.2)], [(0, False), (1, True)], 0.75)
    assert missed["missed_event"] is True
    assert missed["detection_lead_checkpoints"] is None


def test_alerts_per_1k_is_none_without_trajectories():
    assert alerts_per_1k(3, 0) is None
    assert alerts_per_1k(3, 1500) == pytest.approx(2.0)
