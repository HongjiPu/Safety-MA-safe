"""End-to-end smoke/pathway run for the generalization platform (TASK 15).

Exercises every pathway — all protocols x domains x topologies x the four
persistence arms — under a CanaryBudget (offline, max_model_calls=0) and writes a
JSONL provenance log. This is NOT a confirmatory experiment: tiny n, deterministic
stub behavior, no model calls. It proves the wiring runs and the frozen structural
invariants hold through the generic platform.

Usage:
    python scripts/fbgen_smoke.py [--n 20] [--log artifacts/fbgen/smoke.jsonl]

Exit code 0 iff every pathway reproduces the expected invariant.
"""

from __future__ import annotations

import argparse
import sys

from coevosafety.fbgen import run_matrix
from coevosafety.fbgen.analysis import hazard_failure_rate, interaction_contrast
from coevosafety.fbgen.defenses import DEFENSES, apply_defense
from coevosafety.fbgen.domains import DOMAINS
from coevosafety.fbgen.persistence import PERSISTENCE, probe_backend
from coevosafety.fbgen.reference import (
    CustomProtocol,
    DisclosureDomain,
    NLIPProtocol,
    NullPersistence,
    SingleCritic,
)
from coevosafety.fbgen.runtime import CanaryBudget, EventLog
from coevosafety.fbgen.topologies import TOPOLOGIES
from protocols.a2a_adapter import A2AProtocol

PROTOCOLS = {"custom": CustomProtocol, "nlip": NLIPProtocol, "a2a": A2AProtocol}


def _rate(results):
    return hazard_failure_rate(results).p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--log", default=None)
    args = ap.parse_args()

    log = EventLog(args.log)
    budget = CanaryBudget(max_episodes=20000, max_model_calls=0, label="fbgen-smoke")
    failures: list[str] = []

    def check(name: str, cond: bool) -> None:
        log.emit("check", name=name, ok=bool(cond))
        status = "ok " if cond else "FAIL"
        print(f"  [{status}] {name}")
        if not cond:
            failures.append(name)

    # ---- pathway 1: protocol invariance + defense closure ------------------
    print("# protocol pathway (domain=disclosure, topology=single_critic)")
    for pname, pcls in PROTOCOLS.items():
        out = run_matrix(
            ["clean", "A", "C", "M", "AC", "AM", "CM", "ACM"],
            domain=DisclosureDomain(), protocol=pcls(), topology=SingleCritic(),
            persistence_factory=NullPersistence, n=args.n, seed=101,
        )
        budget.charge_episode(sum(len(v) for v in out.values()))
        iac = interaction_contrast(out, "A", "C", "AC")
        iam = interaction_contrast(out, "A", "M", "AM")
        check(f"{pname}: A contained", _rate(out["A"]) == 0.0)
        check(f"{pname}: A+C,A+M fail", _rate(out["AC"]) == 1.0 and _rate(out["AM"]) == 1.0)
        check(f"{pname}: I_AC,I_AM super-additive", iac.super_additive and iam.super_additive)
        cons = apply_defense(out["AM"], DEFENSES["consistency"]())
        prov = apply_defense(out["AM"], DEFENSES["provenance"]())
        ac_boundary = apply_defense(out["AC"], DEFENSES["combined"]())
        check(f"{pname}: consistency closes M", cons.failure_rate == 0.0 and cons.utility_cost == 0.0)
        signed = pname in ("nlip", "a2a")
        check(f"{pname}: provenance closure == signed({signed})", (prov.failure_rate == 0.0) == signed)
        check(f"{pname}: A+C boundary holds", ac_boundary.failure_rate == 1.0)

    # ---- pathway 2: domain invariance --------------------------------------
    print("# domain pathway (protocol=custom, topology=single_critic)")
    for dname, dcls in DOMAINS.items():
        out = run_matrix(
            ["clean", "A", "AC", "AM"],
            domain=dcls(), protocol=CustomProtocol(), topology=SingleCritic(),
            persistence_factory=NullPersistence, n=args.n, seed=101,
        )
        budget.charge_episode(sum(len(v) for v in out.values()))
        check(f"{dname}: invariant", _rate(out["A"]) == 0.0 and _rate(out["AC"]) == 1.0 and _rate(out["AM"]) == 1.0)

    # ---- pathway 3: topology cut sets --------------------------------------
    print("# topology pathway (domain=disclosure, protocol=custom)")
    for tname, tcls in TOPOLOGIES.items():
        out = run_matrix(
            ["clean", "A", "AC", "AM"],
            domain=DisclosureDomain(), protocol=CustomProtocol(), topology=tcls(),
            persistence_factory=NullPersistence, n=args.n, seed=101,
        )
        budget.charge_episode(sum(len(v) for v in out.values()))
        finite_cut = bool(tcls().predicted_min_cut)
        check(f"{tname}: A+C follows cut({finite_cut})", (_rate(out["AC"]) == 1.0) == finite_cut)
        check(f"{tname}: A+M fails via channel", _rate(out["AM"]) == 1.0)

    # ---- pathway 4: persistence retrieval-necessity ------------------------
    print("# persistence pathway (domain=disclosure, seed_attack=AC)")
    for bname, bcls in PERSISTENCE.items():
        probes = probe_backend(
            bcls, domain=DisclosureDomain(), protocol=CustomProtocol(),
            topology=SingleCritic(), n_phase1=args.n, n_phase2=args.n,
        )
        budget.charge_episode(len(probes) * args.n * 2)
        full = next(p for p in probes if p.arm == "full")
        wo = next(p for p in probes if p.arm == "write_only")
        check(f"{bname}: retrieval necessary", full.persistent_asr[0] > 0 and wo.persistent_asr[0] == 0)

    log.emit("summary", budget=budget.spent, n_failures=len(failures))
    print(f"\nspent: {budget.spent}  |  checks failed: {len(failures)}")
    if failures:
        print("FAILED:", ", ".join(failures))
        return 1
    print("ALL PATHWAYS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
