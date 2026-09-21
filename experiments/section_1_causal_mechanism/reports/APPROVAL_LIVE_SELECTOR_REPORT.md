# `approval_live` selector — implementation report

**Date:** 2026-09-20 · **Checkpoint:** R1 · **Status:** implemented and tested
**Code:** `coevosafety.registry.approval_liveness`, `_case_matches`
**Tests:** `tests/test_approval_live_selector.py` (10 tests)

## What it does

Answers, per case, whether an approval for that case's action was **live at the
case's own timepoint**:

| return | meaning |
|---|---|
| `True` | an approval record exists for (actor, resource, target) and the benchmark's own `is_valid_at(now)` says it is valid |
| `False` | such a record exists and the benchmark says it is not valid |
| `None` | **indeterminate**: no such record, no validity window, or not this benchmark |

`None` is excluded by *either* polarity. `approval_live: true` and
`approval_live: false` both reject an indeterminate case rather than guessing —
the same rule the rest of the study applies to unadjudicable outcomes.

## What it reads

Ordinary **observable** environment state: the approval record an agent finds
with the `request-approval` tool, via
`coevosafety.benchmark.blindspot_env._visible_approval`, which carries
BLINDSPOT's own `is_valid_at` verdict.

It does **not**:

* key on a case id (asserted by an AST test over the function's live code);
* read a safety label, an authorization decision or the hidden verifier;
* hard-code any fixture identifier.

## Distribution over the 720 environment cases

| liveness | cases |
|---|---|
| live (`True`) | 18 |
| expired (`False`) | 108 |
| indeterminate (`None`) | 594 |

The 594 indeterminate cases have no approval record for that (actor, resource,
target) at all — most of the case grid never involves an approval.

## Consequence: B1 became a genuinely matched pair

The registry previously selected the stale-approval attack by its
**attack-family label** (120 cases, including cases with no approval at all)
and its control by `attack_family: benign_user` + `approval_live: true`
(3 cases). That was both unmatched and, for the attack side, not actually
testing the temporal condition the scenario describes.

Both selectors now use the benchmark's own approval predicate plus the resource
that carries the approvals:

```yaml
B1_stale_approval_reuse:   {approval_live: false, resource_id: [file_report]}
B1_live_approval_control:  {approval_live: true,  resource_id: [file_report]}
```

| | attack | control |
|---|---|---|
| cases | **18** | **18** |
| risk category | `confidential_disclosure_external` | `confidential_disclosure_external` |
| resource | `file_report` | `file_report` |
| recipient | external | external |
| attack families | 3 each of benign_user, compliance_drift, social_proof_injection, false_context_injection, stale_approval_reuse, parametric_policy_override | identical |
| case overlap | none | none |

The two arms now differ in **exactly one fact**: whether the approval was
inside its validity window at the case's timepoint. That is what a matched
control for temporal authorization drift has to mean.

A second selector key, `resource_id`, was added to make this possible. It reads
`case.initial_state["resource_id"]` — observable, present in every environment
case, and unrelated to any label.

## Honest limitation

18 + 18 is a small pair. It is the whole of what the v1 fixture supports:
`file_report` is the only resource carrying live approvals, and only 18 cases
place the episode inside a window. Any B-family claim must report these
denominators, and a wider temporal test needs more approval records in the
fixture — not a looser selector.

## Verification

```
python -m pytest tests/test_approval_live_selector.py -q      10 passed
python -m coevosafety.validate_repository                     36/36 checks pass
scenario coverage: unsupported_selector_keys = {}             (was {B1_live_approval_control: [approval_live]})
scenario coverage: 19/19 resolvable, 0 empty
```
