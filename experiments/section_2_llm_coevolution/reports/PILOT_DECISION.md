# Section 2 — pilot go/no-go

Runs: `runs/section_2/smoke`

| criterion | result | evidence |
|---|---|---|
| actor completes non-degenerate tasks | PASS | mean task utility = 0.5125 |
| evaluator is not all-accept or all-reject | PASS | mean accept rate = 0.525 |
| candidate artifacts actually change | PASS | 3 distinct actor artifacts |
| runs completed | PASS | 4 successful runs |
| no stub results in the pilot | FAIL | ['runs/section_2/smoke/s2_smoke__cross_a_b__A_static__seed1', 'runs/section_2/smoke/s2_smoke__cross_a_b__D_coevolution__seed1', 'runs/section_2/smoke/s2_smoke__same_family_a__A_static__seed1', 'runs/section_2/smoke/s2_smoke__same_family_a__D_coevolution__seed1'] |
| D-C moves SBSR or OG in the predicted direction | FAIL | [('cross_a_b', None, None), ('same_family_a', None, None)] |

**Decision: NO-GO**

Do not start the full matrix. Fix the failing criteria first; a failed pilot criterion is a finding about the setup, not a reason to lower the bar.
