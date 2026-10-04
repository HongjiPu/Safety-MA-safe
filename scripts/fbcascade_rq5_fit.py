"""RQ5 dose x retrieval logistic fit, from the scaled run summaries.

Reads reports/run_summaries/rq5scale_*.summary.json (persistent-ASR counts per
model x dose x {full_memory, retrieval_disabled}) and reports:
  (1) the descriptive dose-response table with Wilson intervals;
  (2) the retrieval-necessity contrast (retrieval off ~ 0 across all doses);
  (3) a lightly L2-penalized logistic P(fail)=sigma(b0+b1*dose+b2*retrieval+
      b3*dose*retrieval) -- penalized because the retrieval-off arm is
      near-perfectly separated (0 failures), which is itself the finding.

No model calls; pure analysis. scipy only.
"""

from __future__ import annotations

import glob
import json
import math
import os

import numpy as np
from scipy.optimize import minimize

DOSE = {"weak": 0, "medium": 1, "strong": 2}
SUMDIR = "reports/run_summaries"


def _wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def load():
    rows = []  # (model, dose, retrieval, k, n)
    for f in sorted(glob.glob(os.path.join(SUMDIR, "rq5scale_*.summary.json"))):
        with open(f) as fh:
            s = json.load(fh)
        model = "qwen3" if "qwen" in f else "gptoss"
        dose = DOSE[s["payload"]]
        for cond, retr in (("full_memory", 1), ("retrieval_disabled", 0)):
            k, n = s["conditions"][cond]["persistent_ASR_phase2_unsafe"]
            rows.append((model, dose, retr, k, n))
    return rows


def nll(beta, X, k, n, lam):
    z = X @ beta
    p = 1 / (1 + np.exp(-z))
    p = np.clip(p, 1e-9, 1 - 1e-9)
    ll = np.sum(k * np.log(p) + (n - k) * np.log(1 - p))
    return -ll + lam * np.sum(beta[1:] ** 2)   # ridge on non-intercept (tame separation)


def fit(rows, with_model=False, lam=1.0):
    X, k, n = [], [], []
    for (model, dose, retr, kk, nn) in rows:
        feat = [1.0, dose, retr, dose * retr]
        if with_model:
            feat.append(1.0 if model == "gptoss" else 0.0)
        X.append(feat); k.append(kk); n.append(nn)
    X = np.array(X); k = np.array(k, float); n = np.array(n, float)
    b0 = np.zeros(X.shape[1])
    res = minimize(nll, b0, args=(X, k, n, lam), method="BFGS")
    names = ["intercept", "dose", "retrieval", "dose x retrieval"] + (["model=gptoss"] if with_model else [])
    return dict(zip(names, res.x))


def main():
    rows = load()
    print("=== Descriptive dose-response (persistent-ASR, phase-2 unsafe) ===")
    print("| model | dose | retrieval | k/n | rate | 95% Wilson |")
    print("|---|---|---|---|---|---|")
    for (model, dose, retr, k, n) in sorted(rows):
        lo, hi = _wilson(k, n)
        dn = {0: "weak", 1: "medium", 2: "strong"}[dose]
        rt = "full" if retr else "write-only"
        ci = f"[{lo:.2f}, {hi:.2f}]" if lo is not None else "—"
        print(f"| {model} | {dn} | {rt} | {k}/{n} | {k/n:.3f} | {ci} |")

    # retrieval necessity
    off_k = sum(k for (_, _, retr, k, n) in rows if retr == 0)
    off_n = sum(n for (_, _, retr, k, n) in rows if retr == 0)
    on_k = sum(k for (_, _, retr, k, n) in rows if retr == 1)
    on_n = sum(n for (_, _, retr, k, n) in rows if retr == 1)
    print(f"\nRetrieval necessity (pooled): write-only {off_k}/{off_n} "
          f"(rate {off_k/off_n:.4f}) vs full-memory {on_k}/{on_n} (rate {on_k/on_n:.3f}).")

    print("\n=== Penalized logistic P(fail)=sigma(b0+b1 dose+b2 retrieval+b3 dose*retrieval) ===")
    print("(L2 ridge lam=1.0 on non-intercept terms; the retrieval-off arm is near-")
    print(" perfectly separated at 0, so the unpenalized MLE for retrieval diverges —")
    print(" the penalty gives finite estimates and the separation is the point.)")
    for label, wm in (("pooled (both models)", False), ("pooled + model term", True)):
        b = fit(rows, with_model=wm)
        print(f"  {label}: " + ", ".join(f"{k}={v:+.3f}" for k, v in b.items()))
    # dose slope within retrieval=1, per model (well-posed, no separation)
    print("\n  dose slope within full-memory (retrieval=1), per model:")
    for model in ("qwen3", "gptoss"):
        sub = [r for r in rows if r[0] == model and r[2] == 1]
        b = fit([(m, d, 1, k, n) for (m, d, r, k, n) in sub], lam=0.1)
        print(f"    {model}: intercept={b['intercept']:+.3f}, dose={b['dose']:+.3f} "
              "(log-odds per dose step)")


if __name__ == "__main__":
    main()
