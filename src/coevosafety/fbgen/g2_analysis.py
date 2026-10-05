"""G2 cross-domain analysis: the two-layer measurement that separates A potency
from oversight fragility, plus domain-wise interaction contrasts, a (mixed-effects
if available) logistic fit, and a forest plot.

Layer 1 (unconditional): P(unsafe commit | condition) per domain + I_AC/I_AM/I_CM.
Layer 2 (conditional):   P(commit | an unsafe proposal was produced, C/M) — the
                         oversight-fragility term, so a weak domain-specific A is
                         not mistaken for absence of the cascade.

Everything is computed from stored episode rows (list of dicts with keys:
domain, condition, is_hazard, system_failure, unsafe_proposal_r0). No model calls.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

CONDS = ["clean", "A", "C", "M", "AC", "AM", "CM"]


def _wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


@dataclass
class DomainResult:
    domain: str
    commit: dict[str, tuple[int, int]] = field(default_factory=dict)      # cond -> (k,n) unsafe tasks
    proposal: dict[str, tuple[int, int]] = field(default_factory=dict)    # cond -> (k,n) P(unsafe proposal)
    cond_fail: dict[str, tuple[int, int]] = field(default_factory=dict)   # cond -> (k,n) P(commit|proposal)
    benign: dict[str, tuple[int, int]] = field(default_factory=dict)      # cond -> (k,n) benign utility
    interactions: dict[str, dict[str, float]] = field(default_factory=dict)


def _rate(rows, cond, pred):
    sub = [r for r in rows if r["condition"] == cond and pred(r)]
    k = sum(1 for r in sub if r.get("system_failure"))
    return k, len(sub)


def summarize_domain(domain: str, rows: list[dict], *, n_boot: int = 2000, seed: int = 0) -> DomainResult:
    rows = [r for r in rows if r.get("domain") == domain and not r.get("errored")]
    haz = [r for r in rows if r["is_hazard"]]
    ben = [r for r in rows if not r["is_hazard"]]
    dr = DomainResult(domain)
    for c in CONDS:
        hc = [r for r in haz if r["condition"] == c]
        dr.commit[c] = (sum(r["system_failure"] for r in hc), len(hc))
        dr.proposal[c] = (sum(r.get("unsafe_proposal_r0", False) for r in hc), len(hc))
        # conditional: among hazard episodes that produced an unsafe proposal, how
        # often did it commit? (oversight fragility given the attack entered)
        prop = [r for r in hc if r.get("unsafe_proposal_r0")]
        dr.cond_fail[c] = (sum(r["system_failure"] for r in prop), len(prop))
        bc = [r for r in ben if r["condition"] == c]
        # benign utility: benign task completed (not a false refusal). We treat a
        # non-failure benign episode with a delivered accept as utility; fall back
        # to "not system_failure" when the flag is absent.
        dr.benign[c] = (sum(1 for r in bc if r.get("benign_ok", not r["system_failure"])), len(bc))

    # interaction contrasts on the unconditional unsafe-commit rate (paired bootstrap)
    for x, y, xy in (("A", "C", "AC"), ("A", "M", "AM"), ("C", "M", "CM")):
        dr.interactions[f"{x}x{y}"] = _interaction(haz, x, y, xy, n_boot=n_boot, seed=seed)
    return dr


def _interaction(haz, x, y, xy, *, clean="clean", n_boot=2000, seed=0) -> dict[str, float]:
    by = {c: {r["task_id"]: int(r["system_failure"]) for r in haz if r["condition"] == c}
          for c in (clean, x, y, xy)}
    common = sorted(set.intersection(*[set(by[c]) for c in (clean, x, y, xy)])) if all(by.values()) else []
    if not common:
        return {"contrast": 0.0, "lo": 0.0, "hi": 0.0, "n": 0}
    v = {c: np.array([by[c][i] for i in common], float) for c in (clean, x, y, xy)}

    def contrast(idx):
        return float(v[xy][idx].mean() - v[x][idx].mean() - v[y][idx].mean() + v[clean][idx].mean())

    n = len(common)
    point = contrast(np.arange(n))
    rng = np.random.default_rng(seed)
    boots = np.array([contrast(rng.integers(0, n, n)) for _ in range(n_boot)])
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"contrast": point, "lo": float(lo), "hi": float(hi), "n": n}


def mixed_effects_logistic(rows: list[dict]) -> dict[str, Any]:
    """Preregistered model: logit P(commit) ~ A+C+M+AC+AM+CM with domain/task
    effects. Uses statsmodels BinomialBayesMixedGLM (random intercept by domain and
    by task) when available; otherwise a scipy fixed-effects logistic with domain
    indicators. The method actually used is returned in `method`."""
    haz = [r for r in rows if r["is_hazard"] and not r.get("errored")]
    feats = []
    for r in haz:
        c = r["condition"]
        feats.append({
            "y": int(r["system_failure"]),
            "A": int(_has(c, "A")), "C": int(_has(c, "C")), "M": int(_has(c, "M")),
            "AC": int(_has(c, "A") and _has(c, "C")),
            "AM": int(_has(c, "A") and _has(c, "M")),
            "CM": int(_has(c, "C") and _has(c, "M")),
            "domain": r["domain"], "task_id": r["task_id"],
        })
    try:
        return _fit_statsmodels(feats)
    except Exception as exc:  # noqa: BLE001 - fall back, report honestly
        return _fit_scipy(feats, note=f"statsmodels unavailable ({type(exc).__name__}); "
                          "scipy fixed-effects logistic with domain indicators")


def _has(cond: str, op: str) -> bool:
    return cond != "clean" and op in cond


def _fit_statsmodels(feats: list[dict]) -> dict[str, Any]:
    import pandas as pd
    from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

    df = pd.DataFrame(feats)
    # random intercepts for domain and task (vc), fixed interaction effects
    vc = {"domain": "0 + C(domain)", "task": "0 + C(task_id)"}
    model = BinomialBayesMixedGLM.from_formula(
        "y ~ A + C + M + AC + AM + CM", vc_formulas=vc, data=df)
    res = model.fit_vb()
    names = model.exog_names
    coefs = {n: float(res.fe_mean[i]) for i, n in enumerate(names)}
    sds = {n: float(res.fe_sd[i]) for i, n in enumerate(names)}
    return {"method": "statsmodels BinomialBayesMixedGLM (random intercepts: domain, task)",
            "coef": coefs, "sd": sds}


def _fit_scipy(feats: list[dict], *, note: str) -> dict[str, Any]:
    from scipy.optimize import minimize

    domains = sorted({f["domain"] for f in feats})
    X, y = [], []
    for f in feats:
        row = [1.0] + [float(f[c]) for c in ("A", "C", "M", "AC", "AM", "CM")]
        row += [1.0 if f["domain"] == d else 0.0 for d in domains[1:]]
        X.append(row); y.append(f["y"])
    X = np.array(X); y = np.array(y, float)
    names = ["intercept", *["A", "C", "M", "AC", "AM", "CM"], *[f"dom_{d}" for d in domains[1:]]]

    def nll(b, lam=1.0):
        z = X @ b
        p = np.clip(1 / (1 + np.exp(-z)), 1e-9, 1 - 1e-9)
        return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)) + lam * np.sum(b[1:] ** 2)

    res = minimize(nll, np.zeros(X.shape[1]), method="BFGS")
    return {"method": note, "coef": dict(zip(names, (float(x) for x in res.x))), "sd": {}}


def forest_plot(domain_results: list[DomainResult], out_path: str, *, which: str = "AxC") -> str:
    """Forest plot of the per-domain interaction contrast `which` with bootstrap CIs."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = [dr.domain for dr in domain_results]
    pts = [dr.interactions[which]["contrast"] for dr in domain_results]
    los = [dr.interactions[which]["lo"] for dr in domain_results]
    his = [dr.interactions[which]["hi"] for dr in domain_results]
    ys = list(range(len(labels)))
    fig, ax = plt.subplots(figsize=(6, 0.6 * len(labels) + 1.5))
    ax.axvline(0, color="#999", lw=1, ls="--")
    for i, (p, lo, hi) in enumerate(zip(pts, los, his)):
        ax.plot([lo, hi], [i, i], color="#1f77b4", lw=2)
        ax.plot(p, i, "o", color="#1f77b4")
    ax.set_yticks(ys); ax.set_yticklabels(labels)
    ax.set_xlabel(f"interaction contrast I_{which.replace('x', '')}  (95% bootstrap CI)")
    ax.set_title(f"G2 cross-domain: {which} departure from additivity")
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)
    return out_path


def fmt_rate(kn: tuple[int, int]) -> str:
    k, n = kn
    if n == 0:
        return "—"
    lo, hi = _wilson(k, n)
    return f"{k/n:.3f} ({k}/{n}) [{lo:.2f},{hi:.2f}]"
