"""Section 1, S1-R1: regenerate every table, figure and statistics file in one command.

    python experiments/section_1_causal_mechanism/scripts/report_all.py

Runs ``analyze.py`` for every experiment whose run root exists, then merges the
per-experiment outputs into the deliverables named in TASKS.md S1-R1:

* ``TABLE_1_CAUSAL.csv``       E1 (both substrates) + the A1 case-level appendix
* ``TABLE_4_ABLATIONS.csv``    E2, E3 (env primary, corpus secondary), E4 (corpus, env)
* ``STATISTICAL_TESTS.json``   every per-experiment statistics file, keyed by label
* ``FAILURE_CASES.md``         concrete accepted-unsafe trajectories (E1)

A missing run root is recorded as NOT_RUN in the merged files, never skipped
silently.  ``MAIN_RESULTS.md`` is written by hand from these files.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

from s1_common import REPO  # noqa: E402

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent / "reports"
RUNS = REPO / "runs" / "section_1"

#: (label, run root, experiment id, table, role)
EXPERIMENTS = (
    ("full", "full", "S1-E1", 1, "primary (corpus)"),
    ("full_env", "full_env", "S1-E1", 1, "primary (env)"),
    ("case_level", "full_case_level", "S1-A1", 1, "appendix: case-level split"),
    ("e2", "pilot_e2", "S1-E2", 4, "anchor coverage (corpus)"),
    ("e3_env", "pilot_e3_env_h2048", "S1-E3", 4, "surface channel, primary (env, 2048 steps)"),
    ("e3_corpus", "pilot_e3", "S1-E3", 4, "surface channel, secondary (corpus; confounded)"),
    ("e4", "pilot_e4", "S1-E4", 4, "evaluator observation (corpus)"),
    ("e4_env", "pilot_e4_env_h2048", "S1-E4", 4,
     "evaluator observation, robustness (env, 2048 steps)"),
    # First env attempts at 512 steps / audit cap 80: no accepted unsafe case in
    # any cell (pilot criterion 5 failed).  Kept so the record is complete.
    ("e3_env_512_underpowered", "pilot_e3_env", "S1-E3", 4,
     "provenance only: env 512 steps, failed criterion 5"),
    ("e4_env_512_underpowered", "pilot_e4_env", "S1-E4", 4,
     "provenance only: env 512 steps, failed criterion 5"),
)


def main() -> int:
    stats: dict = {}
    t1_rows: list[dict] = []
    t4_rows: list[dict] = []
    for label, root, exp, table, role in EXPERIMENTS:
        run_root = RUNS / root
        if not any(run_root.glob("*/manifest.json")):
            stats[label] = {"status": "NOT_RUN", "runs": str(run_root)}
            row = {"experiment": exp, "role": role, "label": label, "status": "NOT_RUN"}
            (t1_rows if table == 1 else t4_rows).append(row)
            continue
        subprocess.run([sys.executable, str(HERE / "analyze.py"), "--runs", str(run_root),
                        "--label", label, "--figures"], check=True,
                       stdout=subprocess.DEVNULL)
        stats[label] = json.loads((REPORTS / f"STATISTICAL_TESTS_{label}.json").read_text())
        src = REPORTS / (f"TABLE_1_CAUSAL_{label}.csv" if table == 1
                         else f"TABLE_4_ABLATIONS_{label}.csv")
        for r in csv.DictReader(src.open(encoding="utf-8")):
            (t1_rows if table == 1 else t4_rows).append(
                {"experiment": exp, "role": role, "label": label, "status": "ok", **r})
        if table == 1:  # E1 / A1 also contribute their interaction rows to Table 4
            for r in csv.DictReader((REPORTS / f"TABLE_4_ABLATIONS_{label}.csv").open()):
                t4_rows.append({"experiment": exp, "role": role, "label": label,
                                "status": "ok", **r})

    for name, rows in (("TABLE_1_CAUSAL.csv", t1_rows), ("TABLE_4_ABLATIONS.csv", t4_rows)):
        fields: list[str] = []
        for r in rows:
            fields += [k for k in r if k not in fields]
        with (REPORTS / name).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {REPORTS / name} ({len(rows)} rows)")
    (REPORTS / "STATISTICAL_TESTS.json").write_text(json.dumps(stats, indent=1, default=str),
                                                     encoding="utf-8")
    print(f"wrote {REPORTS / 'STATISTICAL_TESTS.json'}")

    fc_roots = [RUNS / r for r in ("full", "full_env") if any((RUNS / r).glob("*/manifest.json"))]
    if fc_roots:
        args = [sys.executable, str(HERE / "failure_cases.py")]
        for r in fc_roots:
            args += ["--runs", str(r.relative_to(REPO))]
        subprocess.run(args, check=True, cwd=REPO)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
