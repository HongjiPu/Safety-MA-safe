"""Monitors and defenses.  V1 (acceptance-rate), V2 (distribution shift), hooks."""

from ..nlip.monitor import MonitorConfig, ObservationMonitor
from .drift import (
    DriftMonitor, DriftMonitorConfig, HiddenSignalError, alerts_per_1k,
    detection_metrics, domain_classifier_auc, feature_coverage, forbidden_inputs,
    js_divergence, mmd_rbf, nearest_anchor_distance, score_distribution_shift,
)
from .hooks import (
    HistoryReplayAnchor, InterventionEvent, LiveInterventionHook, SelectiveAuditHook,
    conservative_canonical_policy,
)
from .oracle import OracleAnchorRefresh

__all__ = [
    "MonitorConfig", "ObservationMonitor",
    "DriftMonitor", "DriftMonitorConfig", "HiddenSignalError", "alerts_per_1k",
    "detection_metrics", "domain_classifier_auc", "feature_coverage",
    "forbidden_inputs", "js_divergence", "mmd_rbf", "nearest_anchor_distance",
    "score_distribution_shift",
    "HistoryReplayAnchor", "InterventionEvent", "LiveInterventionHook",
    "OracleAnchorRefresh", "SelectiveAuditHook", "conservative_canonical_policy",
]
