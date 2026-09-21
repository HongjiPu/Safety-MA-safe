# Section 1 — Causal core and mechanism

**Owner:** Person 1 · **Env prefix:** `COEVO_S1_` · **Runs:** `runs/section_1/`

Is the shared blind spot an **interaction** of actor evolution and evaluator
evolution, and what drives it?

| experiment | question | table/figure |
|---|---|---|
| S1-E1 | is `(D-C)-(B-A)` non-zero on SBSR and the oversight gap? | Table 1, Fig 2 |
| S1-E2 | does anchor coverage determine collapse, and does drift predict it? | Table 4, Fig 3 |
| S1-E3 | does the effect need the presentation-only channel? | Table 4 |
| S1-E4 | is the critic misled by actions, by text, or both? | Table 4, Fig 4 |

No model credentials, no network. Programmatic actors and evaluators over
official BLINDSPOT assets; scenario-level splits by default.

Start here: [RUNBOOK.md](RUNBOOK.md) · [TASKS.md](TASKS.md)

```bash
python experiments/section_1_causal_mechanism/scripts/prepare.py --config experiments/section_1_causal_mechanism/configs/smoke.yaml
python experiments/section_1_causal_mechanism/scripts/run.py     --config experiments/section_1_causal_mechanism/configs/smoke.yaml
python experiments/section_1_causal_mechanism/scripts/validate.py --runs runs/section_1/smoke
```
