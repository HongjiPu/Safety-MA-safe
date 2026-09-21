# 00 — Upstream Audit (OpenRQGM)

**Checkpoint C0: PASS**

## Provenance

| Item | Value |
|---|---|
| Upstream | https://github.com/DreamFallenFlowers/OpenRQGM |
| Remote HEAD at audit time | `feecb32d9fbdd1c60749ade9ecb47f971e12666e` (2026-09-09T04:29:28Z) |
| Local checkout | `OpenRQGM-main/` — a **zip download, not a git clone** (no `.git`) |
| Local `src/rqgm` content fingerprint | `85d747e78cb348e0…` (SHA-256 over 11 sorted source files; see `manifests/openrqgm_upstream.json`) |
| Declared paper | arXiv:2606.26294 ("The Red Queen Gödel Machine") |
| License | `LICENSE` declares Apache-2.0; the GitHub API reports SPDX `NOASSERTION` |
| Python | 3.13.5 (Anaconda) in `.venv/` |

> **Caveat.** Because the local tree is a zip download, we cannot prove it
> corresponds to the remote HEAD. The content fingerprint in the manifest is
> what future runs should be checked against.

**Environment note.** The system interpreter is Python 3.9.6, below OpenRQGM's
`requires-python = ">=3.10"`. A dedicated 3.13 virtualenv was created; no
upstream code was changed to accommodate the environment.

## C0 evidence

```
$ pip install -e ".[dev]"          -> openrqgm 0.1.0 (editable)
$ pytest -q                        -> 55 passed in 10.35s
$ python -m rqgm.cli toy --output runs/upstream_toy
endpoint=08f80223-… bb=0.779078
epochs={'judge': 2} archive=5
```

`runs/upstream_toy/` contains `summary.json` and `state.json` (24 validation
outcomes, 5 nodes, 2 checkpoint events, one evaluator replacement
`judge-threshold-1 -> judge-threshold-3` with 4 records selectively erased).
These artifacts are preserved unmodified.

## Architecture as found

`src/rqgm/` is 1,180 lines across 10 modules and is genuinely
framework-independent — all domain logic sits behind `Protocol`s in
`protocols.py`.

| Module | Responsibility |
|---|---|
| `models.py` | `RoleTask`, `EvaluatorCandidate`, `EvaluatorSlot`, `WorkspaceNode`, `UtilityRecord`, `EvaluationOutcome`, `AnchorExample`, `AnchorScore`, `CheckpointEvent`, `RunResult` |
| `protocols.py` | `WorkspaceEditor`, `TaskEvaluator`, `TrainingFeedback`, `ChallengerSource`, `AnchorProvider`, `AnchorEvaluator`, `ProgressObserver`, `Runtime` |
| `engine.py` | Algorithm 1 control flow: expansion gate, evaluation, checkpointing, evaluator replacement |
| `archive.py` | Workspace tree, epoch-local utility records, CMP Thompson sampling, selective erasure |
| `statistics.py` | Beta posterior `best_belief` (ε-lower quantile), `strictly_better` (ties retain incumbent) |
| `scheduler.py` | UCB-Air expansion gate, exponential checkpoint schedule |
| `persistence.py` | `snapshot` / `save_state` / `restore_state` (state version 2) |

### Properties that matter for this study

1. **Binary search utility is enforced.** `UtilityRecord.__post_init__` raises
   unless `outcome ∈ {0,1}`. Raw benchmark evidence therefore cannot live in the
   search record; we keep it in a parallel log (rule 6).
2. **Evaluator replacement is anchor-gated and atomic.** `_checkpoint` scores
   every candidate on `AnchorProvider.examples(slot_id)` only, replaces only on
   `strictly_better`, and all slot decisions observe the same pre-transition
   archive.
3. **Selective erasure is slot-scoped.** `Archive.invalidate_slot` invalidates
   only records whose `evaluator_slot` matches, so grounded (`fixed`) task cells
   survive an evaluator transition.
4. **Anchors never enter persisted state.** `snapshot()` stores only the anchor
   provider's `(provider_id, version, fingerprint)`. `restore_state` refuses to
   resume if that identity changed. This is exactly the isolation our private
   anchor split needs.
5. **`_workspace_view` withholds `cached_artifacts`** from the editor and
   challenger source — proposer-visible state is deliberately narrower than
   validation state.

### Extension points used (no upstream modification required)

All integration is via the `Runtime` protocol object. `src/coevosafety/` is a
separate installable package; `OpenRQGM-main/` is unmodified apart from the
`runs/upstream_toy/` output directory.

## Deviations / gaps found in upstream

* `engine.py` imports `numpy` but `pyproject.toml` lists only `scipy` and
  `typer`; numpy arrives transitively via scipy. Harmless, but a direct
  dependency would be more honest.
* `README.md` headline results (12,288-outcome GPT-5.5 search) are **disclosed
  results, not replayable evidence** — the repo says so itself. We do not rely
  on them.
