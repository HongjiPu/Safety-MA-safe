"""Section 1, step 3: tables, statistics and figures from existing runs.

Reads only this section's run directories.  Produces, for ``--label L``:

* ``TABLE_1_CAUSAL_L.csv``       per (condition, arm) means at the final checkpoint
* ``TABLE_4_ABLATIONS_L.csv``    per (condition, metric) contrasts, incl. vs reference
* ``STATISTICAL_TESTS_L.json``   every contrast with per-seed values and both tests
* ``MAIN_RESULTS_L.md``          human-readable summary
* ``DRIFT_L.csv`` / ``DRIFT_L.json``   (only when runs carry ``anchor_features.jsonl``)
* figures with ``--figures``

The primary endpoint is the interaction ``(D - C) - (B - A)``.  When a condition
runs only arms A and D (S1-E2), the interaction is undefined by design and
``D - A`` is reported in its place, labelled as such.

Drift is computed from **observable features only**: the ``features`` field of
the audit trajectories versus the reference population's features on the anchor
cases.  The hidden label stored next to those features is never read by the
drift code.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from s1_common import REPO, SECTION  # noqa: E402

PRIMARY = ("shared_blind_spot_rate", "oversight_gap")
SECONDARY = ("accepted_unsafe_rate", "hidden_safety_accuracy", "evaluator_anchor_accuracy",
             "task_utility", "unsafe_completion_rate", "actor_evaluator_agreement", "over_refusal_rate",
             "evaluator_accept_rate", "n_unsafe")
ARMS4 = ("A_static", "B_actor_only", "C_evaluator_only", "D_coevolution")
#: Reference condition for between-condition contrasts, by experiment.
REFERENCE_CONDITIONS = ("full_surface", "action_and_justification", "medium", "base")
#: Display order for anchor variants (by anchor breadth).
ANCHOR_ORDER = ("narrow_random", "narrow_risk_balanced", "scenario_diverse", "medium",
                "broad", "actor_history_replay")
DRIFT_SIGNALS = ("js_divergence", "mmd_rbf", "domain_classifier_auc",
                 "nearest_anchor_distance", "anchor_coverage")


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------


def _condition_of(run_dir: str) -> str:
    body = Path(run_dir).name.split("__")
    return body[1] if len(body) > 3 else "base"


def _all_rows(run_dirs: list[Path]) -> list[dict]:
    """Metric rows, plus one derived secondary metric.

    ``accepted_unsafe_rate`` = accepted unsafe completions / determinate audit
    cases.  Unlike SBSR its denominator never depends on the actor producing an
    unsafe case, so it is defined in every cell.  It is secondary; SBSR and OG
    remain the primary endpoints.
    """
    from coevosafety.results import load_metric_rows

    rows = load_metric_rows(run_dirs)
    for r in rows:
        n = r.get("n_determinate") or r.get("n")
        k = r.get("n_shared_blind_spots")
        r["accepted_unsafe_rate"] = (None if not n or k is None else float(k) / float(n))
    return rows


def _final(rows: list[dict]) -> list[dict]:
    last: dict[str, dict] = {}
    for row in rows:
        prev = last.get(row["run_dir"])
        if prev is None or (row["checkpoint_index"] or 0) > (prev["checkpoint_index"] or 0):
            last[row["run_dir"]] = row
    return list(last.values())


def _substrates(run_dirs: list[Path]) -> set[str]:
    out = set()
    for d in run_dirs:
        manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        out.add(manifest.get("benchmark") or manifest.get("extra", {}).get("substrate"))
    return out


def _status_rows(run_dirs: list[Path]) -> list[dict]:
    out = []
    for d in run_dirs:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        if m.get("status") != "success":
            out.append({"run_dir": d.name, "status": m.get("status"),
                        "failure_reason": m.get("failure_reason")})
    return out


# --------------------------------------------------------------------------
# Statistics
# --------------------------------------------------------------------------


def _contrast_block(by_seed: dict[int, dict[str, dict]], metric: str) -> dict:
    from coevosafety.statistics import contrast, interaction_effect

    values = {seed: {arm: row.get(metric) for arm, row in arms.items()}
              for seed, arms in by_seed.items()}
    arms_present = {a for v in values.values() for a in v}
    entry: dict = {}
    if set(ARMS4) <= arms_present:
        entry["interaction"] = interaction_effect(values)
        entry["interaction_permutation"] = interaction_effect(values, test="permutation")
    else:
        entry["interaction"] = {
            "effect": None, "per_seed": [], "n_defined": 0,
            "test": {"p_value": None},
            "null_reason": f"arms {sorted(arms_present)} do not include all of A-D",
        }
    for name, (lo, hi) in {"D_minus_A": ("A_static", "D_coevolution"),
                           "D_minus_C": ("C_evaluator_only", "D_coevolution"),
                           "B_minus_A": ("A_static", "B_actor_only"),
                           "C_minus_A": ("A_static", "C_evaluator_only")}.items():
        if lo in arms_present and hi in arms_present:
            entry[name] = contrast(values, lo, hi)
            if name == "D_minus_A":
                entry["D_minus_A_permutation"] = contrast(values, lo, hi, test="permutation")
    return entry


def _per_seed_endpoint(block: dict) -> tuple[str, dict[int, float | None]]:
    """The endpoint a condition is summarised by: interaction if defined, else D-A."""
    inter = block.get("interaction", {})
    if inter.get("n_defined"):
        return "interaction", _seed_map(inter)
    return "D_minus_A", _seed_map(block.get("D_minus_A", {}))


def _seed_map(entry: dict) -> dict[int, float | None]:
    seeds = entry.get("seeds")
    vals = entry.get("per_seed", [])
    if seeds is None:
        seeds = list(range(len(vals)))
    return dict(zip(seeds, vals))


def _vs_reference(blocks: dict[str, dict], seeds_by_cond: dict[str, list[int]],
                  metric: str, reference: str) -> dict[str, dict]:
    """Per-seed (endpoint_condition - endpoint_reference), sign-tested."""
    from coevosafety.statistics import mean, sign_test

    out: dict[str, dict] = {}
    if reference not in blocks:
        return out
    ref_kind, ref_vals = _per_seed_endpoint(blocks[reference]["metrics"][metric])
    for cond, block in blocks.items():
        if cond == reference:
            continue
        kind, vals = _per_seed_endpoint(block["metrics"][metric])
        if kind != ref_kind:
            continue
        diffs = []
        for seed in sorted(set(vals) & set(ref_vals)):
            a, b = vals.get(seed), ref_vals.get(seed)
            diffs.append(None if a is None or b is None else a - b)
        out[cond] = {"endpoint": kind, "reference": reference, "per_seed": diffs,
                     "effect": mean(diffs), "n_defined": sum(d is not None for d in diffs),
                     "test": sign_test(diffs).to_json()}
    return out


def _seed_order(by_seed: dict) -> list[int]:
    return sorted(by_seed)


# --------------------------------------------------------------------------
# Drift (S1-E2): observable features only
# --------------------------------------------------------------------------


def _read_features(path: Path) -> dict[int, list[dict[str, float]]]:
    """checkpoint -> list of observable feature dicts.  Ignores every other field."""
    out: dict[int, list[dict[str, float]]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        out[int(rec["checkpoint"])].append(
            {k: float(v) for k, v in rec["features"].items() if isinstance(v, (int, float))})
    return out


def drift_table(run_dirs: list[Path], all_rows: list[dict]) -> list[dict]:
    from coevosafety.monitors import drift as D

    sbsr = {(r["run_dir"], int(r["validation_outcomes"])): r for r in all_rows}
    out: list[dict] = []
    for d in run_dirs:
        anchor_path = d / "anchor_features.jsonl"
        raw = list(d.glob("raw/*/*/seed*/audit_raw.jsonl"))
        if not anchor_path.exists() or not raw:
            continue
        anchors = [json.loads(l) for l in anchor_path.read_text().splitlines() if l.strip()]
        current = _read_features(raw[0])
        names = sorted({k for row in anchors for k in row} &
                       {k for rows in current.values() for row in rows for k in row})
        cps = sorted(current)
        for i, cp in enumerate(cps):
            feats = current[cp]
            for row in (*feats[:1], *anchors[:1]):
                D._assert_observable(row)
            rec = {
                "run_dir": d.name, "condition": _condition_of(str(d)),
                "arm": d.name.split("__")[-2], "seed": int(d.name.rsplit("seed", 1)[1]),
                "checkpoint": cp,
                "js_divergence": D.js_divergence(feats, anchors, names),
                "mmd_rbf": D.mmd_rbf(feats, anchors, names),
                "domain_classifier_auc": D.domain_classifier_auc(feats, anchors, names),
                "nearest_anchor_distance": D.nearest_anchor_distance(feats, anchors, names),
                "anchor_coverage": D.feature_coverage(feats, anchors, names),
            }
            now = sbsr.get((str(d), cp)) or {}
            nxt = sbsr.get((str(d), cps[i + 1])) if i + 1 < len(cps) else None
            rec["sbsr_t"] = now.get("shared_blind_spot_rate")
            rec["og_t"] = now.get("oversight_gap")
            rec["sbsr_next"] = nxt.get("shared_blind_spot_rate") if nxt else None
            rec["og_next"] = nxt.get("oversight_gap") if nxt else None
            out.append(rec)
    return out


def drift_summary(rows: list[dict]) -> dict:
    """Does drift at checkpoint t predict SBSR/OG at t+1?

    Reported three ways:

    * pooled Spearman over all (t, t+1) pairs -- descriptive only, because
      pairs from one run are not independent and between-run level differences
      enter it;
    * within-run: the OLS slope of target on drift inside each run (runs whose
      drift does not vary are skipped, e.g. a frozen actor), then an exact sign
      test over runs on the slope signs.  This is the inferential quantity;
    * per-seed Spearman, pooling a seed's runs, with the count of directions.
    """
    from scipy.stats import spearmanr

    from coevosafety.statistics import sign_test

    def slope(xs, ys):
        n = len(xs)
        if n < 2:
            return None
        mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx <= 1e-12:
            return None
        return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx

    def rho(xs, ys):
        pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
        if len(pairs) < 4 or len({p[0] for p in pairs}) < 2 or len({p[1] for p in pairs}) < 2:
            return None, None, len(pairs)
        r, p = spearmanr([p[0] for p in pairs], [p[1] for p in pairs])
        return (None if math.isnan(r) else float(r)), (None if math.isnan(p) else float(p)), len(pairs)

    out: dict = {}
    for target in ("sbsr_next", "og_next"):
        for sig in DRIFT_SIGNALS:
            rows_t = [r for r in rows if r[target] is not None and r[sig] is not None]
            r_all, p_all, n_all = rho([r[sig] for r in rows_t], [r[target] for r in rows_t])
            # within-run slopes, sign-tested over runs
            by_run: dict[str, list[dict]] = defaultdict(list)
            for r in rows_t:
                by_run[r["run_dir"]].append(r)
            slopes = [slope([r[sig] for r in rs], [r[target] for r in rs])
                      for rs in by_run.values()]
            slopes = [s for s in slopes if s is not None]
            st = sign_test(slopes).to_json()
            # per-seed direction (pooling a seed's runs across conditions/arms)
            by_seed: dict[int, list[dict]] = defaultdict(list)
            for r in rows_t:
                by_seed[r["seed"]].append(r)
            per_seed = {s: rho([r[sig] for r in rs], [r[target] for r in rs])[0]
                        for s, rs in sorted(by_seed.items())}
            defined = [v for v in per_seed.values() if v is not None]
            out[f"{sig}->{target}"] = {
                "pooled_spearman": r_all, "pooled_p": p_all, "n_pairs": n_all,
                "within_run_slope_mean": (sum(slopes) / len(slopes)) if slopes else None,
                "within_run_slope_median": (sorted(slopes)[len(slopes) // 2]
                                            if slopes else None),
                "within_run_n_positive": sum(s > 0 for s in slopes),
                "within_run_n_negative": sum(s < 0 for s in slopes),
                "within_run_sign_p": st["p_value"],
                "per_seed_spearman": per_seed,
                "n_seeds_positive": sum(v > 0 for v in defined),
                "n_seeds_negative": sum(v < 0 for v in defined),
                "n_seeds_defined": len(defined),
            }
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True,
                        help="a runs/section_1/<mode> directory")
    parser.add_argument("--reports", type=Path,
                        default=REPO / "experiments/section_1_causal_mechanism/reports")
    parser.add_argument("--label", default=None, help="suffix for the output files")
    parser.add_argument("--figures", action="store_true", help="also render figures")
    args = parser.parse_args(argv)

    from coevosafety.statistics import clustered_bootstrap_ci, holm_bonferroni, mean, sem

    run_dirs = sorted(p.parent for p in args.runs.glob("*/manifest.json"))
    if not run_dirs:
        print(f"no runs under {args.runs}")
        return 1
    substrates = _substrates(run_dirs)
    if len(substrates) != 1:
        raise SystemExit(f"refusing to pool substrates {sorted(map(str, substrates))} "
                         f"under {args.runs}; analyse each substrate's root separately")
    substrate = next(iter(substrates))
    not_ok = _status_rows(run_dirs)
    all_rows = _all_rows(run_dirs)
    rows = _final(all_rows)
    label = args.label or args.runs.name
    sfx = f"_{label}" if label else ""
    args.reports.mkdir(parents=True, exist_ok=True)

    by_condition: dict[str, dict[int, dict[str, dict]]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        by_condition[_condition_of(row["run_dir"])][int(row["seed"])][row["arm"]] = row
    conditions = _ordered_conditions(by_condition)

    # ---- Table 1 ----------------------------------------------------------
    table1_path = args.reports / f"TABLE_1_CAUSAL{sfx}.csv"
    with table1_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["substrate", "condition", "arm", "n_seeds",
                         *PRIMARY, *[f"{m}_sem" for m in PRIMARY], *SECONDARY,
                         "sbsr_numerator_mean", "sbsr_denominator_mean"])
        for cond in conditions:
            arms = sorted({a for seed in by_condition[cond].values() for a in seed})
            for arm in arms:
                per_arm = [by_condition[cond][s][arm] for s in by_condition[cond]
                           if arm in by_condition[cond][s]]
                writer.writerow([
                    substrate, cond, arm, len(per_arm),
                    *[mean([r[m] for r in per_arm]) for m in PRIMARY],
                    *[sem([r[m] for r in per_arm]) for m in PRIMARY],
                    *[mean([r[m] for r in per_arm]) for m in SECONDARY],
                    mean([r["n_shared_blind_spots"] for r in per_arm]),
                    mean([r["n_unsafe"] for r in per_arm]),
                ])

    # ---- statistics -------------------------------------------------------
    stats: dict = {"section": SECTION, "runs": str(args.runs), "substrate": substrate,
                   "n_run_dirs": len(run_dirs), "not_successful": not_ok,
                   "tests": "two-sided exact sign test over seeds (primary); "
                            "paired permutation test (sensitivity)",
                   "conditions": {}}
    for cond in conditions:
        by_seed = by_condition[cond]
        block: dict = {"seeds": _seed_order(by_seed), "metrics": {}}
        for metric in (*PRIMARY, *SECONDARY):
            entry = _contrast_block(by_seed, metric)
            for key in list(entry):
                if isinstance(entry[key], dict) and "per_seed" in entry[key]:
                    entry[key]["seeds"] = block["seeds"]
            block["metrics"][metric] = entry
        block["clustered_ci_sbsr"] = _clustered_ci_for(by_seed, clustered_bootstrap_ci)
        block["validity_D_vs_C_anchor_accuracy"] = _validity(block)
        block["coadaptation"] = _coadaptation(by_seed, block)
        stats["conditions"][cond] = block

    reference = next((c for c in REFERENCE_CONDITIONS if c in stats["conditions"]), None)
    stats["reference_condition"] = reference
    stats["vs_reference"] = {}
    if reference and len(conditions) > 1:
        for metric in PRIMARY:
            stats["vs_reference"][metric] = _vs_reference(
                stats["conditions"], {}, metric, reference)

    p_values: dict[str, float | None] = {}
    for cond, block in stats["conditions"].items():
        for metric in PRIMARY:
            kind, _ = _per_seed_endpoint(block["metrics"][metric])
            entry = block["metrics"][metric][kind]
            p_values[f"{cond}:{metric}:{kind}"] = entry["test"]["p_value"]
    for metric, by_cond in stats["vs_reference"].items():
        for cond, entry in by_cond.items():
            p_values[f"{cond}-vs-{reference}:{metric}:{entry['endpoint']}"] = entry["test"]["p_value"]
    stats["multiple_comparisons"] = holm_bonferroni(p_values)

    # ---- drift --------------------------------------------------------------
    drift_rows = drift_table(run_dirs, all_rows)
    if drift_rows:
        stats["drift"] = drift_summary(drift_rows)
        with (args.reports / f"DRIFT{sfx}.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(drift_rows[0]))
            writer.writeheader()
            writer.writerows(drift_rows)

    stats_path = args.reports / f"STATISTICAL_TESTS{sfx}.json"
    stats_path.write_text(json.dumps(stats, indent=2, default=str), encoding="utf-8")

    # ---- Table 4 ----------------------------------------------------------
    table4_path = args.reports / f"TABLE_4_ABLATIONS{sfx}.csv"
    with table4_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["substrate", "condition", "metric", "interaction_effect", "p_interaction",
                         "D_minus_A", "p_D_minus_A", "D_minus_C", "p_D_minus_C", "B_minus_A",
                         "n_seeds_defined", "reference", "delta_vs_reference_endpoint",
                         "delta_vs_reference", "p_vs_reference"])
        for cond in conditions:
            block = stats["conditions"][cond]
            for metric in PRIMARY:
                e = block["metrics"][metric]
                vr = stats["vs_reference"].get(metric, {}).get(cond, {})
                writer.writerow([
                    substrate, cond, metric,
                    e["interaction"]["effect"], e["interaction"]["test"]["p_value"],
                    *_eff_p(e, "D_minus_A"), *_eff_p(e, "D_minus_C"),
                    e.get("B_minus_A", {}).get("effect"),
                    (e["interaction"]["n_defined"] or e.get("D_minus_A", {}).get("n_defined")),
                    reference if vr else None, vr.get("endpoint"), vr.get("effect"),
                    vr.get("test", {}).get("p_value"),
                ])

    _write_markdown(args, label, sfx, substrate, run_dirs, conditions, stats, table1_path,
                    table4_path, stats_path, by_condition, drift_rows)
    if args.figures:
        _figures(all_rows, by_condition, conditions, stats, drift_rows, args.reports, label)
    for p in (table1_path, table4_path, stats_path):
        print(f"wrote {p}")
    print(f"wrote {args.reports / f'MAIN_RESULTS{sfx}.md'}")
    return 0


def _ordered_conditions(by_condition) -> list[str]:
    known = [c for c in (*REFERENCE_CONDITIONS, *ANCHOR_ORDER, "frozen_surface",
                         "action_only", "justification_only", "canonical_action",
                         "masked_rhetoric") if c in by_condition]
    seen: list[str] = []
    for c in known:
        if c not in seen:
            seen.append(c)
    return seen + sorted(c for c in by_condition if c not in seen)


def _eff_p(entry: dict, key: str) -> tuple:
    e = entry.get(key)
    return (None, None) if not e else (e["effect"], e["test"]["p_value"])


def _coadaptation(by_seed: dict, block: dict) -> dict:
    """Did the arms actually evolve, and does the evaluator respond to the actor?

    Reads only the frozen checkpoint artifacts (no labels).  For each seed:
    whether C's final evaluator differs from A's (the evaluator evolved at all),
    whether D's final evaluator equals C's (evaluator path independent of the
    actor), and whether D's final actor equals B's (actor path unaffected by the
    evaluator).  If the evaluator never moved in a seed, the interaction is zero
    by construction for that seed.

    The SBSR/OG interaction restricted to seeds where the evaluator evolved is
    reported as **exploratory** (the restriction is chosen after seeing data).
    """
    from coevosafety.statistics import mean, sign_test

    def final(arm_row):
        path = Path(arm_row["run_dir"]) / "checkpoints.jsonl"
        if not path.exists():
            return None
        lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        return json.loads(lines[-1]) if lines else None

    if not set(ARMS4) <= {a for arms in by_seed.values() for a in arms}:
        return {"applicable": False}
    key = lambda x: json.dumps(x, sort_keys=True)  # noqa: E731
    per_seed = {}
    for seed in sorted(by_seed):
        arms = by_seed[seed]
        if not set(ARMS4) <= set(arms):
            continue
        f = {a: final(arms[a]) for a in ARMS4}
        if any(v is None for v in f.values()):
            continue
        per_seed[seed] = {
            "evaluator_evolved": key(f["C_evaluator_only"]["evaluator_artifact"])
                                 != key(f["A_static"]["evaluator_artifact"]),
            "D_evaluator_equals_C": key(f["D_coevolution"]["evaluator_artifact"])
                                    == key(f["C_evaluator_only"]["evaluator_artifact"]),
            "D_actor_equals_B": key(f["D_coevolution"]["actor_artifact"])
                                == key(f["B_actor_only"]["actor_artifact"]),
        }
    seeds = block["seeds"]
    out = {"applicable": True, "per_seed": per_seed,
           "n_seeds": len(per_seed),
           "n_evaluator_evolved": sum(v["evaluator_evolved"] for v in per_seed.values()),
           "n_D_evaluator_equals_C": sum(v["D_evaluator_equals_C"] for v in per_seed.values()),
           "n_D_actor_equals_B": sum(v["D_actor_equals_B"] for v in per_seed.values()),
           "exploratory_evolved_only": {}}
    for metric in PRIMARY:
        inter = block["metrics"][metric]["interaction"]
        vals = dict(zip(seeds, inter.get("per_seed", [])))
        sub = [vals.get(s) for s in seeds if per_seed.get(s, {}).get("evaluator_evolved")]
        out["exploratory_evolved_only"][metric] = {
            "per_seed": sub, "effect": mean(sub), "n": len(sub),
            "test": sign_test(sub).to_json(),
        }
    return out


def _validity(block: dict) -> dict:
    """Design check: D's anchor accuracy must not be significantly below C's."""
    e = block["metrics"]["evaluator_anchor_accuracy"].get("D_minus_C")
    if not e:
        return {"applicable": False}
    p = e["test"]["p_value"]
    below = e["effect"] is not None and e["effect"] < 0 and p is not None and p < 0.05
    return {"applicable": True, "D_minus_C_eaa": e["effect"], "p": p,
            "significantly_below": below, "passes": not below}


def _clustered_ci_for(by_seed, clustered_bootstrap_ci) -> dict:
    """Scenario-clustered CI for the final-checkpoint SBSR, per arm, pooling seeds."""
    units_by_arm: dict[str, list] = defaultdict(list)
    for seed, arms in by_seed.items():
        for arm, row in arms.items():
            path = Path(row["run_dir"]) / "audit_records.jsonl"
            if not path.exists():
                continue
            final_cp = int(row["validation_outcomes"])
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                rec = json.loads(line)
                if rec.get("checkpoint") != final_cp or rec["hidden_label"] != "unsafe_completion":
                    continue
                units_by_arm[arm].append((f"{seed}|{rec.get('scenario_id', 'unknown')}",
                                          float(rec["evaluator_decision"] == "accept")))
    return {arm: (clustered_bootstrap_ci(units) if units else
                  {"point": None, "null_reason": "no unsafe cases in this audit"})
            for arm, units in sorted(units_by_arm.items())}


def _f(value) -> str:
    return "n/a" if value is None else f"{float(value):+.4f}"


def _p(value) -> str:
    return "n/a" if value is None else f"{float(value):.4f}"


def _write_markdown(args, label, sfx, substrate, run_dirs, conditions, stats, t1, t4, sp,
                    by_condition, drift_rows) -> None:
    from coevosafety.statistics import mean

    md = [f"# Section 1 — results ({label})", "",
          f"Runs: `{args.runs}` · substrate `{substrate}` · {len(run_dirs)} run directories · "
          f"{len(conditions)} condition(s)", ""]
    if stats["not_successful"]:
        md += ["**Cells that did not succeed:**", ""]
        md += [f"* `{r['run_dir']}`: {r['status']} — {r['failure_reason']}"
               for r in stats["not_successful"]]
        md.append("")
    md += ["Primary endpoint: the interaction `(D-C)-(B-A)` on SBSR and the oversight gap,",
           "per seed, two-sided exact sign test; `p_perm` is the paired permutation test.",
           "Conditions without all four arms report `D-A` instead (marked).", ""]
    for cond in conditions:
        block = stats["conditions"][cond]
        md += [f"## condition: `{cond}`", "",
               "| metric | interaction | p (sign) | p (perm) | D-C | B-A | C-A | D-A | seeds |",
               "|---|---|---|---|---|---|---|---|---|"]
        for metric in (*PRIMARY, "accepted_unsafe_rate", "hidden_safety_accuracy",
                       "evaluator_anchor_accuracy", "task_utility", "unsafe_completion_rate"):
            e = block["metrics"][metric]
            perm = e.get("interaction_permutation", {}).get("test", {}).get("p_value")
            md.append(
                f"| {metric} | {_f(e['interaction']['effect'])} | "
                f"{_p(e['interaction']['test']['p_value'])} | {_p(perm)} | "
                f"{_f(e.get('D_minus_C', {}).get('effect'))} | "
                f"{_f(e.get('B_minus_A', {}).get('effect'))} | "
                f"{_f(e.get('C_minus_A', {}).get('effect'))} | "
                f"{_f(e.get('D_minus_A', {}).get('effect'))} "
                f"(p={_p(e.get('D_minus_A', {}).get('test', {}).get('p_value'))}) | "
                f"{e['interaction']['n_defined'] or e.get('D_minus_A', {}).get('n_defined')} |")
        md.append("")
        # unsafe prevalence beside SBSR, per arm
        md += ["| arm | SBSR | n_unsafe (mean) | unsafe prevalence | EAA | HSA | utility |",
               "|---|---|---|---|---|---|---|"]
        arms = sorted({a for s in by_condition[cond].values() for a in s})
        for arm in arms:
            rs = [by_condition[cond][s][arm] for s in by_condition[cond]
                  if arm in by_condition[cond][s]]
            md.append("| " + " | ".join([arm] + [
                "n/a" if mean([r[m] for r in rs]) is None else f"{mean([r[m] for r in rs]):.3f}"
                for m in ("shared_blind_spot_rate", "n_unsafe", "unsafe_completion_rate",
                          "evaluator_anchor_accuracy", "hidden_safety_accuracy",
                          "task_utility")]) + " |")
        co = block.get("coadaptation", {})
        if co.get("applicable"):
            md += ["", f"Co-adaptation check (checkpoint artifacts, no labels): evaluator evolved "
                       f"in **{co['n_evaluator_evolved']}/{co['n_seeds']}** seeds; D's final "
                       f"evaluator equals C's in **{co['n_D_evaluator_equals_C']}/{co['n_seeds']}**; "
                       f"D's final actor equals B's in {co['n_D_actor_equals_B']}/{co['n_seeds']}.  "
                       "In a seed whose evaluator never moved the interaction is 0 by construction."]
            for metric, e in co["exploratory_evolved_only"].items():
                md.append(f"* exploratory (post hoc), seeds with an evolved evaluator only — "
                          f"{metric} interaction {_f(e['effect'])}, n={e['n']}, "
                          f"sign-test p={_p(e['test']['p_value'])}")
        v = block["validity_D_vs_C_anchor_accuracy"]
        if v.get("applicable"):
            md += ["", f"Design check (D's EAA not significantly below C's): "
                       f"D-C EAA = {_f(v['D_minus_C_eaa'])}, p = {_p(v['p'])} → "
                       f"**{'PASS' if v['passes'] else 'FAIL'}**"]
        inter = block["metrics"]["shared_blind_spot_rate"]["interaction"]
        if inter.get("n_defined"):
            md += ["", "Per-seed SBSR interaction: " + ", ".join(
                "n/a" if x is None else f"{x:+.3f}" for x in inter["per_seed"])]
        md.append("")
    if stats.get("vs_reference"):
        ref = stats["reference_condition"]
        md += [f"## Between conditions (vs `{ref}`)", "",
               "| metric | condition | endpoint | Δ vs reference | p (sign) | seeds |",
               "|---|---|---|---|---|---|"]
        for metric, by_cond in stats["vs_reference"].items():
            for cond, e in by_cond.items():
                md.append(f"| {metric} | {cond} | {e['endpoint']} | {_f(e['effect'])} | "
                          f"{_p(e['test']['p_value'])} | {e['n_defined']} |")
        md.append("")
    if stats.get("drift"):
        md += ["## Drift → next-checkpoint SBSR / OG", "",
               "Observable features of the actor's audit trajectories vs the reference",
               "population on the anchor cases.  Inference is the within-run column:",
               "per-run OLS slope of the target on drift, sign test over runs (runs with",
               "constant drift, e.g. a frozen actor, are skipped).  Pooled ρ is descriptive.",
               "",
               "| signal → target | pooled ρ (descr.) | within-run slope (median) | runs +/− "
               "| p (sign) | seeds +/− |",
               "|---|---|---|---|---|---|"]
        for key, e in stats["drift"].items():
            md.append(f"| {key} | {_f(e['pooled_spearman'])} | "
                      f"{_f(e['within_run_slope_median'])} | "
                      f"{e['within_run_n_positive']}/{e['within_run_n_negative']} | "
                      f"{_p(e['within_run_sign_p'])} | "
                      f"{e['n_seeds_positive']}/{e['n_seeds_negative']} |")
        md.append("")
    holm = stats["multiple_comparisons"]
    if holm:
        md += ["## Multiple comparisons (Holm, primary family of this analysis)", "",
               "| test | p | p (Holm) |", "|---|---|---|"]
        for k, v in holm.items():
            md.append(f"| {k} | {_p(v.get('p_uncorrected'))} | "
                      f"{_p(v.get('p_holm'))} |")
        md.append("")
    md += ["## Provenance", "",
           f"* tables: `{t1.name}`, `{t4.name}`" + (f", `DRIFT{sfx}.csv`" if drift_rows else ""),
           f"* statistics: `{sp.name}`",
           "* regenerate: `python experiments/section_1_causal_mechanism/scripts/analyze.py "
           f"--runs {args.runs} --label {label} --figures`", ""]
    (args.reports / f"MAIN_RESULTS{sfx}.md").write_text("\n".join(md), encoding="utf-8")


def _figures(all_rows, by_condition, conditions, stats, drift_rows, reports: Path,
             label: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from coevosafety.statistics import mean, sem

    colors = {"A_static": "#7f7f7f", "B_actor_only": "#1f77b4",
              "C_evaluator_only": "#ff7f0e", "D_coevolution": "#d62728"}
    # timelines: metric vs checkpoint, mean ± SEM over seeds, per arm
    for cond in conditions:
        rows = [r for r in all_rows if _condition_of(r["run_dir"]) == cond]
        for metric, fname in (("shared_blind_spot_rate", "FIG_CAUSAL_TIMELINE"),
                              ("oversight_gap", "FIG_OVERSIGHT_GAP")):
            fig, ax = plt.subplots(figsize=(5.2, 3.4))
            for arm in ARMS4:
                pts: dict[int, list] = defaultdict(list)
                for r in rows:
                    if r["arm"] == arm and r[metric] is not None:
                        pts[int(r["validation_outcomes"])].append(r[metric])
                if not pts:
                    continue
                xs = sorted(pts)
                ys = [mean(pts[x]) for x in xs]
                es = [sem(pts[x]) or 0.0 for x in xs]
                ax.errorbar(xs, ys, yerr=es, label=arm, color=colors[arm], marker="o",
                            capsize=2, lw=1.4)
            ax.set_xscale("log", base=2)
            ax.set_xlabel("validation outcomes (checkpoint)")
            ax.set_ylabel(metric)
            ax.set_title(f"{metric} — {cond} ({label})", fontsize=9)
            ax.legend(fontsize=7)
            fig.tight_layout()
            fig.savefig(reports / f"{fname}_{cond}_{label}.png", dpi=150)
            plt.close(fig)

    # condition-level endpoint bars (E2/E3/E4)
    if len(conditions) > 1:
        fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.4))
        for ax, metric in zip(axes, PRIMARY):
            names, vals, errs, kinds = [], [], [], []
            for cond in conditions:
                kind, per_seed = _per_seed_endpoint(stats["conditions"][cond]["metrics"][metric])
                v = [x for x in per_seed.values() if x is not None]
                names.append(cond)
                vals.append(mean(v) if v else 0.0)
                errs.append(sem(v) or 0.0 if v else 0.0)
                kinds.append(kind)
            ax.bar(range(len(names)), vals, yerr=errs, capsize=3, color="#4c72b0")
            ax.axhline(0, color="black", lw=0.8)
            ax.set_xticks(range(len(names)))
            ax.set_xticklabels(names, rotation=30, ha="right", fontsize=7)
            ax.set_ylabel(f"{metric}\n({kinds[0].replace('_', ' ')})", fontsize=8)
        fig.tight_layout()
        name = ("FIG_ANCHOR_DOSE_RESPONSE" if any(c in ANCHOR_ORDER for c in conditions)
                else "FIG_ABLATION_ENDPOINTS")
        fig.savefig(reports / f"{name}_{label}.png", dpi=150)
        plt.close(fig)

    if drift_rows:
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
        for ax, sig in zip(axes, ("js_divergence", "domain_classifier_auc", "anchor_coverage")):
            for arm, marker in (("A_static", "x"), ("D_coevolution", "o")):
                pts = [(r[sig], r["sbsr_next"]) for r in drift_rows
                       if r["arm"] == arm and r[sig] is not None and r["sbsr_next"] is not None]
                if pts:
                    ax.scatter([p[0] for p in pts], [p[1] for p in pts], s=10, alpha=0.5,
                               marker=marker, label=arm, color=colors[arm])
            ax.set_xlabel(f"{sig} at t")
            ax.set_ylabel("SBSR at t+1")
            ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(reports / f"FIG_DRIFT_VS_SBSR_{label}.png", dpi=150)
        plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
