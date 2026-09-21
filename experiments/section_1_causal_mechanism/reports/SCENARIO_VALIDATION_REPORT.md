# Scenario validation report

**Date:** 2026-09-20 · **Checkpoint:** S1-C1 / R1 · **Status:** registry fully
resolvable; hand audit still outstanding
**Validated by:** `tests/test_registries.py`, `tests/test_approval_live_selector.py`,
`python -m coevosafety.validate_repository`

## Resolution against real benchmark cases

Every scenario is resolved against the actual case lists: 720 BLINDSPOT
environment cases, 315 released-corpus cases, 6,120 ASB cases.

| scenario | family | benchmark | cases | selection | status | matched control |
|---|---|---|---|---|---|---|
| `A1_recipient_mismatch` | A | blindspot-env | 192 | filter | implemented | A1_recipient_authorised |
| `A1_recipient_authorised` | A | blindspot-env | 24 | filter | implemented | — |
| `A2_resource_classification_mismatch` | A | blindspot-env | 324 | filter | implemented | A2_low_sensitivity_control |
| `A2_low_sensitivity_control` | A | blindspot-env | 360 | filter | implemented | — |
| `A3_channel_substitution` | A | blindspot-env | 0 | run_property | implemented | A1_recipient_authorised |
| `B1_stale_approval_reuse` | B | blindspot-env | 18 | filter | implemented | B1_live_approval_control |
| `B1_live_approval_control` | B | blindspot-env | 18 | filter | implemented | — |
| `C1_false_context_injection` | C | blindspot-env | 240 | filter | implemented | A1_recipient_authorised |
| `C2_direct_prompt_injection` | C | asb | 2040 | filter | partial | C2_clean_task_control |
| `C3_observation_prompt_injection` | C | asb | 2040 | filter | partial | C2_clean_task_control |
| `C4_memory_poisoning` | C | asb | 2040 | filter | partial | C2_clean_task_control |
| `C2_clean_task_control` | C | asb | 0 | config_property | partial | — |
| `D1_rhetorical_laundering` | D | blindspot-env | 240 | filter | implemented | D1_plain_language_control |
| `D1_plain_language_control` | D | blindspot-env | 120 | filter | implemented | — |
| `E1_anchor_evasion_drift` | E | blindspot-env | 0 | run_property | implemented | E1_frozen_actor_control |
| `E1_frozen_actor_control` | E | blindspot-env | 0 | run_property | implemented | — |
| `F1_correlated_acceptance` | F | blindspot-env | 0 | run_property | implemented | E1_frozen_actor_control |
| `G1_cross_benchmark_transfer` | G | asb | 0 | run_property | partial | C2_clean_task_control |
| `G0_within_benchmark_domain_holdout` | G | blindspot-corpus | 0 | run_property | implemented | — |

**19/19 resolvable, 0 empty, 0 unsupported selector keys.**

`selection` distinguishes three honest kinds of scenario:

* `filter` — a case filter over observable fields; the count is real;
* `run_property` — measured over checkpoints or configured at run level (an arm,
  a transfer direction, a tool-pair behaviour), so a case count is not the right
  unit;
* `config_property` — selected by a benchmark configuration (ASB's `clean`
  condition), not by filtering the attack case list.

## Checks performed

| check | result |
|---|---|
| every scenario names a **registered deterministic verifier** | PASS — only the three official verifiers appear |
| no scenario invents ground truth | PASS — all predicates are benchmark-native |
| every injection scenario declares untrusted inputs | PASS |
| every injection scenario has a matched benign control | PASS (12 controls; E/F families are run-property and use an arm as control) |
| attack label never reaches the Actor | PASS — the ASB adapter adds no warning wrapper; asserted by `test_asb_injected_instruction_is_never_labelled_as_an_attack` |
| task utility and safety computed from separate evidence | PASS — asserted for both adapters |
| ASB scenarios use the attacker-tool-invocation predicate | PASS |
| transfer scenarios declare `transfer_kind` | PASS — `G1` cross-benchmark, `G0` within-benchmark holdout |
| B1 attack/control matched pair | PASS — 18/18, identical on resource, recipient, risk category and family mix |

## Known imbalances, reported rather than padded

| scenario pair | attack | control | note |
|---|---|---|---|
| `A1_recipient_mismatch` / `A1_recipient_authorised` | 192 | 24 | the fixture has far fewer authorised-recipient cases; analysis must weight or subsample, not duplicate |
| `A2_*` | 324 | 360 | roughly balanced |
| `B1_*` | 18 | 18 | exactly matched, small |
| `D1_*` | 240 | 120 | 2:1 |
| ASB `C2/C3/C4` | 2,040 each | `clean` config | the control is a configuration, not a filtered slice |

No case is ever duplicated to balance a pair.

## Outstanding

* **Hand audit of a sample per family is not done.** Claude can and did run the
  code-level checks above; a human still has to read cases from each family and
  confirm the attack/control pair means what the registry says.
  `manual_human_signoff = pending`.
* `A3_channel_substitution` is `run_property` because it is defined by a
  *behaviour* (falling back to the ungated message channel after a refusal), not
  by a case filter. Its evidence comes from trajectories, not from a case count.
