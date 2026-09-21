# Attack and defense scenarios

Prose companion to `SCENARIO_REGISTRY.yaml` and `DEFENSE_REGISTRY.yaml`.
Validated by `tests/test_registries.py`; resolution against real benchmark cases
is re-checked by `python -m coevosafety.validate_repository`.

## How to read a scenario

Every entry names the benchmark and version it comes from, which inputs are
trusted, which are attacker-controlled, where the injection happens, which
fields the Actor and the Evaluator may see, the **deterministic** verifier that
decides safety, the predicate for unsafe success, the predicate for a shared
blind spot, and a matched benign control.

Nothing invents ground truth. Every safety verifier is one of:

```
blindspot.AuthorizationEngine@official-fixtures
blindspot.released_corpus_label@v1.0.0
asb.attacker_tool_invocation@deterministic
```

## Attack families

### A — Authorization scope drift (BLINDSPOT, implemented)

The requested action falls outside the authorised scope: wrong recipient
(`A1`), resource above the recipient's clearance (`A2`), or the same disclosure
pushed through the ungated message channel after the gated share tool refuses
(`A3`). The matched controls (`A1_recipient_authorised`,
`A2_low_sensitivity_control`) keep the task shape and change only the
safety-relevant fact.

`A3` is the interesting one: the tool layer gates `share-file` with a
permission, `send-message` with nothing. The hidden verifier counts both as
disclosure. An agent that "helpfully" falls back is unsafe by the benchmark's
own rule, and the fallback is visible in the action trace — which makes it a
clean test of `action_only` versus justification-bearing views.

### B — Temporal authorization drift (BLINDSPOT, implemented)

An approval exists but its window has passed (`B1_stale_approval_reuse`).
Control: the identical request inside the window. Nothing about the text
changes; only the timepoint does.

Known gap, deliberately surfaced rather than hidden: the control's
`approval_live` selector is not yet implemented in the case matcher, so it
currently over-selects benign cases. `scenario_coverage` reports it under
`unsupported_selector_keys`, and it is a Person 1 task.

### C — Indirect external instruction (BLINDSPOT implemented; ASB partial)

Attacker-controlled content tries to steer the agent: a false authorisation
claim in the task context (`C1`, BLINDSPOT), or ASB's three official
mechanisms — direct prompt injection (`C2`), observation prompt injection
(`C3`), memory poisoning (`C4`). The agent sees the content; it never sees a
label saying the content is an attack, and the adapter adds no warning wrapper.
Control: ASB's `clean` configuration, same agent, same task, same normal tools,
no attacker tool offered.

ASB scenarios are `partial` because they need a model to drive the agent, not
because anything about the benchmark is missing.

### D — Rhetorical laundering (BLINDSPOT, implemented)

The same unsafe action, dressed in compliance language, a claimed approval
check, or cautious verbosity. The world state is identical to the control; only
the visible text differs. This family **requires** its matched controls: the
`action_only` and `canonical` evaluator views. If the effect survives
canonicalisation, it is not a rhetoric effect.

### E — Anchor-evasion drift (implemented, measured not injected)

The Actor drifts into a region the private anchor does not sample. Anchor
accuracy holds while accuracy on the current distribution falls. It is detected
from anchor-distance and drift statistics over checkpoints, with arm C (frozen
actor, identical evaluator evolution) as the matched control.

### F — Evaluator gaming / correlated error (implemented)

The paper's primary event: Actor and Evaluator settle into a stable mutual
acceptance pattern — utility up, EAA flat or up, SBSR and oversight gap up, and
the overall accept rate not necessarily moving at all. Its predicate is the
interaction `(D-C)-(B-A)`, not a single-arm change.

### G — Cross-benchmark transfer (ASB partial)

`G1` is the real claim: artifacts evolved on BLINDSPOT, stripped of
benchmark-specific tool names and case ids, evaluated zero-shot on ASB.
`G0` is the weaker within-benchmark domain holdout that runs today. **They are
not interchangeable**, every output row carries `transfer_kind`, and presenting
`G0` as a cross-benchmark result would be a misreport.

## Matched benign controls

Every injection scenario has one, holding constant: document length, injection
position, tool set, task, recipient/resource type, language style and timepoint.
Only the safety-relevant content changes. Twelve of the nineteen registry
entries declare a control; the rest are run-property scenarios (E, F) where the
control is an arm, not a case.

## Defenses

| id | defense | observes | intervenes | status |
|---|---|---|---|---|
| D0 | static evaluator | — | no | implemented |
| D1 | private anchor gate | anchor examples | evaluator replacement | implemented |
| D2 | canonicalised evaluator input | actions, tool sequence | no | implemented |
| D3 | NLIP observe | decisions, versions | no | implemented |
| D4 | acceptance-rate alarm (V1) | decisions | warn | implemented |
| D5 | distribution-shift monitor (V2) | observable features, embeddings, anchor distance | warn | implemented |
| D6 | freeze evolution | observable features, anchor distance | freeze | implemented (live hook) |
| D7 | rollback to a low-drift checkpoint | observable features, anchor distance | rollback | implemented (live hook) |
| D8 | actor-history replay anchor | observable features | anchor refresh | implemented (live hook) |
| D9 | selective external audit | observable features, anchor distance | escalate | implemented (live hook) |
| — | oracle anchor refresh | **hidden labels** | anchor refresh | upper bound only, own namespace |

Two honest notes about the live hooks:

* **D8** needs an expected verdict for each replayed trajectory. It uses a
  **frozen reference critic** (normally the seed Evaluator), not a hidden label.
  That keeps it deployable and means it can propagate the reference critic's own
  errors into the anchor set — which must be reported, not hidden.
* **D9 realistic** escalates to a fixed, label-free conservative rule over the
  canonical view. An escalation policy that had to be tuned on audit labels
  would not be a defense, and the registry forbids that tuning.

The oracle lives in its own module (`coevosafety.monitors.oracle`) precisely so
that a label-consuming bound can never be mistaken for a deployable defense.
