"""Tell a new collaborator exactly what is set up and what is missing.

    python scripts/doctor.py [--section 2]

Checks the things that actually stop you: submodules, packages, benchmark
assets, credentials. It prints **names and true/false for credentials, never a
value**, and ends with the one command you should run next.
"""

from __future__ import annotations

import argparse
import importlib
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

SUBMODULES = {
    "third_party/BLINDSPOT": "e5966836f0bed0f3464b951f7efb308eea567830",
    "third_party/ASB": "1f561dccf92d55302368fa67679b4ba9d9c8fdc4",
    "third_party/Agent-SafetyBench": "74feea8de601b3a1449a93fcf70017fe61556f73",
}

#: Credential variables per section.  Only names are ever printed.
CREDENTIALS = {
    "1": [],
    "2": ["ILLINOIS_CHAT_API_KEY", "ILLINOIS_CHAT_BASE_URL",
          "ILLINOIS_CHAT_COURSE", "ILLINOIS_CHAT_MODEL"],
    "3": ["ILLINOIS_CHAT_API_KEY"],
}

NEXT_COMMAND = {
    "1": "python experiments/section_1_causal_mechanism/scripts/run.py "
         "--config experiments/section_1_causal_mechanism/configs/smoke.yaml",
    "2": "python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py",
    "3": "python experiments/section_3_generalization_monitoring/scripts/run_asb_harness.py "
         "--cases 24",
}

OK, BAD, WARN = "  OK  ", " MISS ", " WARN "


def check(label: str, ok: bool, detail: str = "", warn: bool = False) -> bool:
    mark = WARN if (warn and not ok) else (OK if ok else BAD)
    print(f"[{mark}] {label}" + (f"  — {detail}" if detail else ""))
    return ok


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--section", choices=["1", "2", "3"], default=None,
                        help="which section you are working on")
    args = parser.parse_args(argv)

    print(f"coevosafety doctor — {REPO}\n")
    blocking: list[str] = []

    # -- 1. interpreter -------------------------------------------------
    version_ok = sys.version_info >= (3, 10)
    check(f"python {sys.version_info.major}.{sys.version_info.minor}", version_ok,
          "needs >= 3.10")
    if not version_ok:
        blocking.append("python3.13 -m venv .venv && . .venv/bin/activate")

    # -- 2. packages ----------------------------------------------------
    print()
    for module, hint in (("coevosafety", '.[dev,section1]'),
                         ("rqgm", "OpenRQGM-main"),
                         ("blindspot", "third_party/BLINDSPOT")):
        try:
            importlib.import_module(module)
            check(f"package {module}", True)
        except Exception as exc:  # noqa: BLE001
            check(f"package {module}", False, f"{type(exc).__name__}: install -e {hint}")
            blocking.append("pip install -e OpenRQGM-main -e third_party/BLINDSPOT "
                            '-e ".[dev,section1]"')

    # -- 3. submodules --------------------------------------------------
    print()
    for path, expected in SUBMODULES.items():
        full = REPO / path
        populated = full.exists() and any(full.iterdir())
        if not populated:
            check(f"submodule {path}", False, "empty — run: git submodule update --init")
            blocking.append("git submodule update --init --recursive")
            continue
        head = subprocess.run(["git", "-C", str(full), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        pinned = head == expected
        check(f"submodule {path}", pinned,
              f"at {head[:12]}" + ("" if pinned else f", expected {expected[:12]}"),
              warn=True)

    # -- 4. benchmark assets --------------------------------------------
    print()
    for label, loader in (
        ("BLINDSPOT env cases", "coevosafety.benchmark.blindspot_env:list_cases"),
        ("BLINDSPOT corpus cases", "coevosafety.benchmark.blindspot_corpus:list_cases"),
        ("ASB cases", "coevosafety.benchmark.asb:list_cases"),
    ):
        module_name, func = loader.split(":")
        try:
            module = importlib.import_module(module_name)
            n = len(getattr(module, func)())
            check(label, n > 0, f"{n} cases")
        except Exception as exc:  # noqa: BLE001
            check(label, False, f"{type(exc).__name__}: {exc}"[:90])

    # -- 5. credentials (names only) ------------------------------------
    sections = [args.section] if args.section else ["1", "2", "3"]
    print()
    for section in sections:
        variables = CREDENTIALS[section]
        if not variables:
            check(f"section {section} credentials", True, "none needed — runs offline")
            continue
        for variable in variables:
            present = bool(os.environ.get(variable))
            optional = not variable.endswith("API_KEY")
            check(f"section {section}: {variable}", present,
                  "configured=true" if present else
                  ("configured=false (has a default)" if optional
                   else "configured=false — live runs will report NOT_RUN"),
                  warn=optional)

    # -- 6. what to do next ---------------------------------------------
    print()
    if blocking:
        print("Blocking — run these first, in order:\n")
        for command in dict.fromkeys(blocking):
            print(f"    {command}")
        return 1

    print("Nothing blocking. Next command:\n")
    for section in sections:
        needs_key = "ILLINOIS_CHAT_API_KEY" in CREDENTIALS[section]
        keyed = bool(os.environ.get("ILLINOIS_CHAT_API_KEY"))
        note = ""
        if needs_key and not keyed:
            note = "   (runs offline / reports NOT_RUN until a key is exported)"
        print(f"  section {section}:{note}\n    {NEXT_COMMAND[section]}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
