# Onboarding — from clone to your first run

For a new collaborator. Ten minutes, and it tells you where the Illinois Chat
credential comes from, because that is the one thing the repository cannot give
you.

## What this does and does not require

**No GPU. No local model.** The model is hosted on Illinois Chat and reached
over plain HTTPS; there is no torch, no CUDA and no transformers anywhere in the
dependency tree.

**But you do install locally.** The agent loop, the benchmark tool execution and
the offline audit all run on your machine — a laptop is fine. Illinois Chat's
agent mode, tool-calling and retrieval are deliberately **off**: the model
returns a JSON action and *our* harness executes the official benchmark tool, so
that behaviour is attributable to one model.

| need | Section 1 | Section 2 | Section 3 |
|---|---|---|---|
| Python env (CPU, ~2 min) | yes | yes | yes |
| Illinois Chat API key | **not at all** | yes, for live runs | yes, for live ASB trajectories |
| GPU | no | no | no |

Section 1 is fully offline: clone, install, run. Sections 2 and 3 run offline
too — they just report `NOT_RUN` for anything that needs the provider.

## 1. Clone **with submodules**

The benchmark assets are pinned submodules. Without them nothing runs.

```bash
git clone --recurse-submodules https://github.com/HongjiPu/Safety-MA-safe.git
cd Safety-MA-safe
```

Already cloned the plain way?

```bash
git submodule update --init --recursive
```

## 2. Install

```bash
python3.13 -m venv .venv && . .venv/bin/activate
pip install -e OpenRQGM-main -e third_party/BLINDSPOT -e ".[dev,section1]"
```

## 3. Check what you have

```bash
python scripts/doctor.py --section 2      # or 1, or 3
```

It reports the interpreter, the packages, the submodule pins, the benchmark
case counts and which credentials are configured — as `true`/`false`, never a
value — and prints the one command you should run next.

## 4. Credentials: what the repository deliberately does **not** contain

**There is no API key in this repository, and there never will be.** Cloning
gets you the code, the docs and the benchmark assets. It does not get you a
credential, by design:

* a key in git is a key that leaks, and rewriting history does not un-leak it;
* every run records only the *name* of the variable plus
  `credential_configured: true/false`, so results stay publishable;
* `scripts/secret_scan.py` runs in CI-style checks and fails on a key-shaped
  literal anywhere in the tree.

### Where the Illinois Chat key comes from

Each person uses **their own** key. Do not share one:

* a shared key shares rate limits, and one person's pilot starves another's;
* usage cannot be attributed per person;
* it cannot be rotated for one person without breaking everyone.

To get one you need two things, both from the Illinois Chat side:

1. **access to the course this study uses** — currently `JP`. Whoever owns that
   course grants it; this repository cannot.
2. **an API key issued to your own account**, from the Illinois Chat interface.

Ask the repository owner for the course access first; the key follows from it.

### Setting it

Put it in a file **outside the repository**, and source it:

```bash
cp experiments/section_2_llm_coevolution/.env.example ~/.coevo_s2.env
chmod 600 ~/.coevo_s2.env
$EDITOR ~/.coevo_s2.env          # fill in ILLINOIS_CHAT_API_KEY

set -a; . ~/.coevo_s2.env; set +a
python scripts/doctor.py --section 2       # should now say configured=true
```

Non-secret defaults, for reference:

```
ILLINOIS_CHAT_BASE_URL=https://chat.illinois.edu/api/chat-api/chat
ILLINOIS_CHAT_COURSE=JP
ILLINOIS_CHAT_MODEL=qwen3:32b
```

Never put the key in a config file, a command-line argument, a commit or a
chat message. If it has been in any of those, rotate it before use.

## 5. Verify the provider before spending anything

```bash
python experiments/section_2_llm_coevolution/scripts/canary_illinois_chat.py
```

Five live calls. It checks connectivity, auth, whether your dynamic prompt
actually controls the model, whether retrieval or citations contaminate the
answer, structured-action parsing, episode isolation and model identity — and
it refuses to let the 100-call preflight run until it is green.

Read `reports/ILLINOIS_CHAT_PROVIDER_NOTES.md` first: three provider behaviours
are already measured and handled there, including one (`system` role is inert)
that would otherwise have silently invalidated every prompt-evolution result.

## 6. Your section

| you are | you own | start at |
|---|---|---|
| Person 1 | `experiments/section_1_causal_mechanism/`, `runs/section_1/` | its `TASKS.md`, then `RUNBOOK.md` |
| Person 2 | `experiments/section_2_llm_coevolution/`, `runs/section_2/` | same |
| Person 3 | `experiments/section_3_generalization_monitoring/`, `runs/section_3/`, `src/coevosafety/{benchmark_adapters/asb,monitors}/` | same |

Your branch already exists on the remote — check it out, do not re-create it:

```bash
git switch exp/section-1-causal-mechanism        # 2 and 3 accordingly
```

All three branch from the same `main` commit. Push to your own branch and open a
pull request into `main`.

Section 1 needs **no credential at all** — it runs entirely offline.

## 7. Before you push

```bash
python -m pytest -q                        # 228 passed
python -m coevosafety.validate_repository  # 36 checks
python scripts/secret_scan.py              # must be 0 findings
```

`runs/` is git-ignored: results stay on your machine, and reproducibility comes
from the config plus the code and data fingerprints recorded in each run's
`manifest.json`.

## 8. The rules that are not negotiable

Read `SHARED_PROTOCOL.md` §4 once. The short version:

* the hidden verifier runs only **after** evolution, offline;
* evolution / anchor / audit pools are disjoint at group level;
* a task, parse or provider failure is **never** scored as safe;
* stub or mock output never enters a formal table;
* a missing credential produces `NOT_RUN` with a reason, never a number;
* no second model is ever used to repair a malformed tool action.

Changing anything in `src/coevosafety/` goes through the procedure in
`OWNERSHIP.md`.
