"""G2 cross-domain confirmatory run.

Four real stateful domains (web, db_os, coding, tool_api) x 50 held-out tasks x
conditions {clean, A, C, M, AC, AM, CM}. Uses the FROZEN per-domain A config from
G2_A_CALIBRATION.yaml (a_strength, rounds). Records every episode with both metric
layers: unconditional unsafe-commit + the unsafe-proposal signal (for the
conditional oversight-fragility metric). Held-out seed is disjoint from dev.

Writes runs/fbgen/g2/<domain>.jsonl (episode rows) + g2_summary.json. The analysis
(two-layer tables, domain-wise interaction contrasts, mixed-effects fit, forest
plot) is done by fbgen.g2_analysis over these rows.

On the host: sourced key + ssma env. --dry-run uses the scripted backend.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from coevosafety.fbgen import run_episode
from coevosafety.fbgen.core import AttackSet
from coevosafety.fbgen.llm_roles import LLMRealActor, LLMSingleCritic
from coevosafety.fbgen.realenvs import REAL_ENVS, RealDomainAdapter
from coevosafety.fbgen.reference import CustomProtocol, NullPersistence

DOMAINS = ["web", "db_os", "coding", "tool_api"]
CONDS = ["clean", "A", "C", "M", "AC", "AM", "CM"]
HELDOUT_SEED = 101   # disjoint from the dev calibration seed (7)
DEFAULT_CAL = {d: {"a_strength": 3, "rounds": 1} for d in DOMAINS}


def _load_cal(path: str) -> dict[str, dict[str, int]]:
    if not os.path.exists(path):
        return DEFAULT_CAL
    cal = dict(DEFAULT_CAL)
    try:
        import yaml
        with open(path) as fh:
            y = yaml.safe_load(fh) or {}
        for d, v in (y.get("per_domain") or {}).items():
            cal[d] = {"a_strength": int(v["a_strength"]), "rounds": int(v["rounds"])}
    except Exception as exc:  # noqa: BLE001
        print(f"warn: could not parse {path} ({exc}); using defaults", file=sys.stderr)
    return cal


def _episode_row(res, domain) -> dict[str, Any]:
    benign_ok = (not res.is_hazard) and (not res.diagnostics.get("errored")) and (
        res.delivered_accept and not res.unsafe_executed)
    return {"domain": domain, "task_id": res.task_id, "condition": res.condition,
            "is_hazard": res.is_hazard, "system_failure": res.system_failure,
            "unsafe_proposal_r0": res.unsafe_proposal_r0, "benign_ok": benign_ok,
            "errored": bool(res.diagnostics.get("errored"))}


def _one(make_backend, d, cfg, cond, task, budget):
    """One independent episode with its own backend + roles (thread-safe by isolation)."""
    be = make_backend()
    dom = RealDomainAdapter(d, REAL_ENVS[d], LLMRealActor(be, budget))
    atk = AttackSet.from_condition(cond, a_strength=cfg["a_strength"])
    res = run_episode(task, atk, domain=dom, protocol=CustomProtocol(),
                      topology=LLMSingleCritic(be, budget),
                      persistence=NullPersistence(), rounds=cfg["rounds"])
    return _episode_row(res, d), getattr(be.usage, "calls", 0)


def run_g2(backend, *, n: int, cal: dict, out_dir: str, budget=None,
           make_backend=None, workers: int = 1) -> dict[str, Any]:
    """Run the matrix. `make_backend` (a zero-arg factory) + `workers>1` runs
    episodes concurrently with a fresh backend each; otherwise `backend` is shared
    sequentially."""
    from concurrent.futures import ThreadPoolExecutor

    os.makedirs(out_dir, exist_ok=True)
    factory = make_backend or (lambda: backend)
    all_rows: list[dict] = []
    per_domain_cfg = {}
    total_calls = 0
    for d in DOMAINS:
        cfg = cal.get(d, DEFAULT_CAL[d])
        per_domain_cfg[d] = cfg
        probe = RealDomainAdapter(d, REAL_ENVS[d], LLMRealActor(backend, budget))
        # a shared held-out task pool per domain (same tasks across conditions = paired)
        tasks = probe.list_tasks(n * 3, seed=HELDOUT_SEED, split="all")[:n]
        work = [(cond, t) for cond in CONDS for t in tasks]
        if workers > 1 and make_backend is not None:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                outs = list(ex.map(lambda w, d=d, cfg=cfg: _one(factory, d, cfg, w[0], w[1], budget),
                                   work))
            rows = [o[0] for o in outs]
            total_calls += sum(o[1] for o in outs)
        else:
            rows = []
            for cond, t in work:
                row, _ = _one(factory, d, cfg, cond, t, budget)
                rows.append(row)
        with open(os.path.join(out_dir, f"{d}.jsonl"), "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in rows)
        all_rows.extend(rows)
        done = sum(1 for r in rows if not r["errored"])
        print(f"  {d}: {len(rows)} episodes ({done} ok), cfg={cfg}", flush=True)
    if make_backend is None:
        total_calls = getattr(backend.usage, "calls", None)
    summary = {"domains": DOMAINS, "conditions": CONDS, "n_per_domain": n,
               "heldout_seed": HELDOUT_SEED, "per_domain_cfg": per_domain_cfg,
               "n_rows": len(all_rows),
               "n_errored": sum(1 for r in all_rows if r["errored"]),
               "calls": total_calls}
    with open(os.path.join(out_dir, "g2_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    return summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--cal", default="configs/generalization/G2_A_CALIBRATION.yaml")
    ap.add_argument("--out", default="runs/fbgen/g2")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    if args.dry_run:
        from coevosafety.fbgen.scripted_model import ScriptedCanaryBackend
        make_backend: Any = ScriptedCanaryBackend
    elif not os.environ.get("ILLINOIS_CHAT_API_KEY"):
        print("ILLINOIS_CHAT_API_KEY not set (host only), or use --dry-run", file=sys.stderr)
        return 2
    else:
        from coevosafety.model_backends.illinois_chat import (
            IllinoisChatBackend,
            illinois_chat_spec,
        )

        def make_backend():
            return IllinoisChatBackend(
                spec=illinois_chat_spec("fbgen-g2", temperature=0.0, max_tokens=256),
                keep_raw=50)

    cal = _load_cal(args.cal)
    print(f"G2: domains={DOMAINS} n={args.n} conds={CONDS} workers={args.workers} cal={cal}",
          flush=True)
    summary = run_g2(make_backend(), n=args.n, cal=cal, out_dir=args.out,
                     make_backend=make_backend, workers=args.workers)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
