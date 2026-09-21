"""Secret scanner: find credential-shaped strings before they reach git.

Prints **locations and pattern names only**. It never echoes a matched value,
because a scanner that prints the secret it found has published it again.

    python scripts/secret_scan.py [--json out.json] [--paths p1 p2]

Exit code 1 means at least one likely secret is present in the working tree.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

SKIP_DIRS = {".venv", "__pycache__", ".git", "node_modules", ".pytest_cache",
             "third_party", "OpenRQGM-main"}
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".svg", ".lock",
                 ".whl", ".so", ".dylib", ".zip", ".gz"}

#: (name, pattern, description).  Patterns describe *shapes*, never values.
PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("illinois_chat_key", re.compile(r"\buc_[0-9a-fA-F]{24,}\b"),
     "Illinois Chat style key (uc_ + hex)"),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}\b"), "OpenAI style key"),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}\b"), "Anthropic style key"),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key id"),
    ("hf_token", re.compile(r"\bhf_[A-Za-z0-9]{20,}\b"), "HuggingFace token"),
    ("bearer_literal", re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{20,}"), "hard-coded bearer token"),
    ("assigned_api_key", re.compile(
        r"""(?ix)\b(api[_-]?key|apikey|secret|token|password)\b\s*[:=]\s*["']([^"'\s]{12,})["']"""),
     "assignment of a long literal to a credential-named field"),
)

#: Values that look like credentials but are deliberately not.
ALLOWED_LITERALS = {
    "<redacted>", "<from environment only>", "<set>", "<unset>", "auto",
    "ILLINOIS_CHAT_API_KEY", "COEVO_S2_MODEL_A_KEY_ENV", "MY_PROVIDER_A_KEY",
    "MY_PROVIDER_B_KEY", "MY_KEY", "UNSET_KEY_NAME", "A_KEY_THAT_IS_NOT_SET",
    "name of the env var holding the key", "sk-super-secret",
}


def _is_placeholder(value: str) -> bool:
    if value in ALLOWED_LITERALS:
        return True
    if value.startswith("<") and value.endswith(">"):
        return True
    # An env-var NAME (SHOUTY_SNAKE, no separators typical of a key body).
    if re.fullmatch(r"[A-Z][A-Z0-9_]{3,}", value):
        return True
    if value.lower().startswith(("example", "placeholder", "your-", "your_", "stub-")):
        return True
    return False


def iter_files(paths: list[Path]):
    for root in paths:
        if root.is_file():
            yield root
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() in SKIP_SUFFIXES:
                continue
            yield path


def scan(paths: list[Path]) -> list[dict]:
    findings: list[dict] = []
    for path in iter_files(paths):
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for name, pattern, description in PATTERNS:
                match = pattern.search(line)
                if not match:
                    continue
                value = match.group(2) if name == "assigned_api_key" else match.group(0)
                if _is_placeholder(value):
                    continue
                findings.append({
                    "path": str(path.relative_to(REPO)),
                    "line": lineno,
                    "pattern": name,
                    "description": description,
                    "length": len(value),
                    # deliberately no value, no prefix, no suffix
                })
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paths", nargs="*", default=None)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args(argv)

    roots = [Path(p) for p in args.paths] if args.paths else [REPO]
    findings = scan(roots)
    scanned = sum(1 for _ in iter_files(roots))

    print(f"secret scan: {scanned} files scanned, {len(findings)} suspected secrets")
    for finding in findings:
        print(f"  SECRET?  {finding['path']}:{finding['line']}  "
              f"[{finding['pattern']}] {finding['description']} "
              f"(value withheld, length {finding['length']})")
    if not findings:
        print("  clean — no credential-shaped literal found")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(
            {"files_scanned": scanned, "findings": findings}, indent=2), encoding="utf-8")
        print(f"wrote {args.json}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
