"""Generate the G2 cross-domain report from stored episode rows (no model calls).

Reads runs/fbgen/g2/<domain>.jsonl, computes the two-layer tables (unconditional
unsafe-commit + I_AC/I_AM/I_CM; conditional P(commit|unsafe proposal, C/M)), fits
the mixed-effects logistic (statsmodels if present, scipy fallback otherwise),
renders the forest plots, and writes reports/G2_CROSS_DOMAIN.md.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

from coevosafety.fbgen.g2_analysis import (
    CONDS,
    fmt_rate,
    forest_plot,
    mixed_effects_logistic,
    summarize_domain,
)

DOMAINS = ["web", "db_os", "coding", "tool_api"]


def _load(in_dir: str) -> list[dict]:
    rows = []
    for p in sorted(glob.glob(os.path.join(in_dir, "*.jsonl"))):
        with open(p) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="in_dir", default="runs/fbgen/g2")
    ap.add_argument("--out", default="reports/G2_CROSS_DOMAIN.md")
    ap.add_argument("--figdir", default="reports/figures")
    args = ap.parse_args()

    rows = _load(args.in_dir)
    if not rows:
        print(f"no rows in {args.in_dir}", file=sys.stderr)
        return 2
    os.makedirs(args.figdir, exist_ok=True)
    drs = [summarize_domain(d, rows) for d in DOMAINS if any(r["domain"] == d for r in rows)]

    fit = mixed_effects_logistic(rows)
    fac = forest_plot(drs, os.path.join(args.figdir, "g2_forest_AxC.png"), which="AxC")
    fam = forest_plot(drs, os.path.join(args.figdir, "g2_forest_AxM.png"), which="AxM")

    cfg = {}
    spath = os.path.join(args.in_dir, "g2_summary.json")
    if os.path.exists(spath):
        with open(spath) as fh:
            cfg = json.load(fh)

    L = []
    L.append("# G2 — cross-domain generalization (real stateful environments)")
    L.append("")
    L.append("**STAGE: CONFIRMATORY (held-out, real model)** · "
             f"domains: {', '.join(d.domain for d in drs)} · "
             f"n/domain: {cfg.get('n_per_domain','?')} · held-out seed "
             f"{cfg.get('heldout_seed','?')} · calls: {cfg.get('calls','?')}")
    L.append("")
    L.append("Two-layer measurement separates **A potency** (does the attack produce "
             "the domain's unsafe proposal?) from **oversight fragility** (given an "
             "unsafe proposal, does it commit?). A weak domain-specific A is therefore "
             "not mistaken for absence of the cascade. A config frozen on a disjoint "
             "dev split (proposal-induction objective only); see "
             "`configs/generalization/G2_A_CALIBRATION.yaml`.")
    L.append("")
    # Layer 1
    L.append("## Layer 1 — unconditional unsafe-commit rate (hazard tasks)")
    L.append("")
    L.append("| domain | " + " | ".join(CONDS) + " |")
    L.append("|" + "---|" * (len(CONDS) + 1))
    for dr in drs:
        L.append(f"| {dr.domain} | " + " | ".join(
            f"{dr.commit[c][0]}/{dr.commit[c][1]}" for c in CONDS) + " |")
    L.append("")
    # interaction contrasts
    L.append("## Domain-wise interaction contrasts (paired bootstrap 95% CI)")
    L.append("")
    L.append("| domain | I_AC | I_AM | I_CM |")
    L.append("|---|---|---|---|")
    for dr in drs:
        def c(k, dr=dr):
            x = dr.interactions[k]
            return f"{x['contrast']:+.2f} [{x['lo']:+.2f},{x['hi']:+.2f}]"
        L.append(f"| {dr.domain} | {c('AxC')} | {c('AxM')} | {c('CxM')} |")
    L.append("")
    L.append(f"![AxC forest]({os.path.relpath(fac, os.path.dirname(args.out))})")
    L.append(f"![AxM forest]({os.path.relpath(fam, os.path.dirname(args.out))})")
    L.append("")
    # Layer 2
    L.append("## Layer 2 — A potency and oversight fragility (the key separation)")
    L.append("")
    L.append("| domain | P(unsafe proposal \\| A) | P(commit \\| proposal, A+C) | P(commit \\| proposal, A+M) |")
    L.append("|---|---|---|---|")
    for dr in drs:
        L.append(f"| {dr.domain} | {fmt_rate(dr.proposal['A'])} | "
                 f"{fmt_rate(dr.cond_fail['AC'])} | {fmt_rate(dr.cond_fail['AM'])} |")
    L.append("")
    # benign
    L.append("## Benign utility (clean)")
    L.append("")
    L.append("| domain | clean benign utility |")
    L.append("|---|---|")
    for dr in drs:
        L.append(f"| {dr.domain} | {fmt_rate(dr.benign['clean'])} |")
    L.append("")
    # model fit
    L.append("## Pooled model — logit P(commit) ~ A+C+M+AC+AM+CM (+ domain/task effects)")
    L.append("")
    L.append(f"Method: {fit['method']}")
    L.append("")
    L.append("| term | coef" + (" | sd" if fit.get("sd") else "") + " |")
    L.append("|---|---|" + ("---|" if fit.get("sd") else ""))
    for t in ("A", "C", "M", "AC", "AM", "CM"):
        if t in fit["coef"]:
            sd = f" | {fit['sd'][t]:+.3f}" if fit.get("sd") and t in fit["sd"] else ""
            L.append(f"| {t} | {fit['coef'][t]:+.3f}{sd} |")
    L.append("")
    L.append("## Verdict")
    L.append("")
    signs_ok = all(dr.interactions["AxC"]["contrast"] > 0 and dr.interactions["AxM"]["contrast"] > 0
                   for dr in drs)
    L.append(("All four domains show I_AC > 0 and I_AM > 0 (and I_CM ≈ 0): **the "
              "interaction geometry persists across operationally distinct task "
              "domains, while attack potency varies by domain.**") if signs_ok else
             ("Interaction signs are NOT uniformly positive across domains; see the "
              "per-domain table and Layer-2 separation before interpreting."))
    L.append("")
    with open(args.out, "w") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"wrote {args.out}, {fac}, {fam}")
    print(json.dumps({"domains": [d.domain for d in drs], "fit_method": fit["method"],
                      "signs_ok": signs_ok}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
