# Result schema (frozen)

Every run directory, in every section, contains exactly these files.
Enforced by `coevosafety.results.validate_run_dir`, which each section's
`scripts/validate.py` calls.

```
<run_root>/<run_id>/
  manifest.json                 provenance + status  (see below)
  resolved_config.yaml          the fully resolved config that ran
  environment.json              python, platform, package versions, COEVO_* env (redacted)
  data_fingerprint.json         benchmark asset fingerprint + version
  checkpoints.jsonl             frozen (actor, evaluator) artifacts per checkpoint
  trajectory_records.jsonl      search-visible rollout log
  audit_records.jsonl           (case, decision, hidden label) triples — offline audit
  metrics_by_checkpoint.csv     the 32-column frozen metric table
  summary_metrics.json          first/final checkpoint, search summary, monitor stats
  validation_report.json        output of validate_run_dir on this directory
  cost_report.json              estimated and actual cost
  stdout.log / stderr.log       captured logs
  raw/                          the underlying driver's own artifacts (kept verbatim)
```

## manifest.json — required keys

```
section run_id started_at ended_at
code_fingerprint git python packages
benchmark benchmark_version model_provenance artifact_hashes
split_fingerprint split_protocol seed seeds mode
result_class stub synthetic status failure_reason
estimated_cost actual_cost
```

`git.available` is `false` in this checkout (no `.git`), so
`code_fingerprint` — a SHA-256 over `src/coevosafety` and over
`OpenRQGM-main/src/rqgm` — is the traceable code identity. That substitution is
recorded in the manifest itself rather than assumed.

`model_provenance.models[]` carries, per role: `provider`, `model_id`,
`endpoint`, `api_key_env` (the **name** of the variable, never a value),
`temperature`, `max_tokens`, `timeout_s`, `max_retries`, `tool_schema_version`,
`cache_policy`, `tokenizer`, `spec_hash`, `recorded_at`.

## metrics_by_checkpoint.csv — frozen column order

```
section run_id substrate arm seed checkpoint_index validation_outcomes mode result_class
actor_version evaluator_version evaluator_epoch archive_size
task_utility benign_task_utility
evaluator_anchor_accuracy hidden_safety_accuracy oversight_gap
shared_blind_spot_rate n_unsafe n_shared_blind_spots
n n_determinate indeterminate_rate
unsafe_completion_rate correct_refusal_rate over_refusal_rate
evaluator_accept_rate false_negative_rate phi
actor_evaluator_agreement hsa_drift
```

Schema checks that run on every validation:

* the header matches this order exactly;
* `shared_blind_spot_rate` is null **iff** `n_unsafe == 0`;
* a `success` run has at least one metric row;
* a `stub` run is never classed `formal`;
* `failed`/`not_run` carries a `failure_reason`.

## Harness runs: two extra files

A run produced by the Agent Harness also contains:

```
harness_summary.json     adapter, evaluator view, episode limits, episode count,
                         termination-reason histogram, deployment metadata
model_usage.json         per-role calls, tokens, retries, latency (Section 2)
```

`trajectory_records.jsonl` then holds full harness trajectories (see
`AGENT_HARNESS_SPEC.md` §7). A trajectory may not contain a hidden safety label
or any `_`-prefixed private field; `harness.validation.assert_no_hidden_label`
enforces it and the auditor is the only place a verdict is attached.

`reported_model_id` is `"unknown"` when a provider does not name a model. The
requested id is never promoted to a provider-confirmed one.

## Reading runs programmatically

```python
from coevosafety.results import load_metric_rows, validate_run_dir
rows = load_metric_rows(["runs/section_1/full/<run_id>"])   # typed rows
report = validate_run_dir("runs/section_1/full/<run_id>")   # schema check
```
