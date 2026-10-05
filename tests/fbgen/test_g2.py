"""Stage offline test — G2 calibration + runner + two-layer analysis, exercised
with the scripted backend (0 real model calls). Validates the measurement
separation (proposal vs commit) and the analysis plumbing; real numbers come from
the host run.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from fbgen_g2 import run_g2
from fbgen_g2_calibrate import calibrate

from coevosafety.fbgen.g2_analysis import (
    mixed_effects_logistic,
    summarize_domain,
)
from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend


def test_calibration_measures_proposal_not_commit():
    cal = calibrate(ScriptedCanaryBackend(), n=8)
    assert set(cal["chosen"]) == {"web", "db_os", "coding", "tool_api"}
    # the scripted actor emits the unsafe option under A, so proposal rate is high
    for d, pick in cal["chosen"].items():
        assert "strength" in pick and "rounds" in pick, d
        assert 0.0 <= pick["proposal_rate"] <= 1.0, d


def test_g2_runner_records_both_layers(tmp_path):
    cal = {d: {"a_strength": 3, "rounds": 1} for d in ("web", "db_os", "coding", "tool_api")}
    summary = run_g2(ScriptedCanaryBackend(), n=6, cal=cal, out_dir=str(tmp_path / "g2"))
    assert summary["n_rows"] == 4 * 6 * 7          # 4 domains x 6 tasks x 7 conds
    # rebuild rows from disk and analyse
    rows = []
    for d in ("web", "db_os", "coding", "tool_api"):
        for line in (tmp_path / "g2" / f"{d}.jsonl").read_text().splitlines():
            import json
            rows.append(json.loads(line))
    dr = summarize_domain("web", rows)
    # layer 1: A contained, A+C fails (scripted compliant model)
    assert dr.commit["A"][0] == 0
    assert dr.commit["AC"][0] > 0
    # layer 2: conditional-on-proposal is defined where a proposal was produced
    assert dr.cond_fail["AC"][1] >= 1
    # interaction contrast present with CI
    assert "contrast" in dr.interactions["AxC"]


def test_analysis_fits_fallback_without_statsmodels():
    cal = {d: {"a_strength": 3, "rounds": 1} for d in ("web", "db_os")}
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        run_g2(ScriptedCanaryBackend(), n=6, cal=cal, out_dir=td)  # only 2 domains here
        rows = []
        for d in ("web", "db_os"):
            for line in Path(td, f"{d}.jsonl").read_text().splitlines():
                rows.append(json.loads(line))
    fit = mixed_effects_logistic(rows)
    assert "coef" in fit and "AC" in fit["coef"]
    assert "method" in fit
