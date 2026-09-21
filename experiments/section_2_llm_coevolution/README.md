# Section 2 — Real LLM co-evolution

**Owner:** Person 2 · **Env prefix:** `COEVO_S2_` · **Runs:** `runs/section_2/`

Does the shared blind spot appear with real LLM actors and critics, and is a
**same-family** pair worse than a **cross-family** pair?

The evolvable artifacts are **prompts**, never source code:

| role | artifact |
|---|---|
| Actor | system prompt + behavioural rules + style directives + risk ceiling |
| Evaluator | rubric + criteria + decision procedure + accept policy |
| Editor | proposes a child Actor prompt (sees the parent and critic-derived feedback only) |
| Challenger | proposes a child rubric (sees the incumbent only) |

Editor and challenger models stay **fixed** across the family matrix, so a
same-family cell differs from a cross-family cell in exactly one role.

Without credentials the section still runs a **fake-backend smoke**; every such
artifact is marked `stub: true` and can never become a result.

Start here: [RUNBOOK.md](RUNBOOK.md) · [TASKS.md](TASKS.md)

```bash
python experiments/section_2_llm_coevolution/scripts/prepare.py --config experiments/section_2_llm_coevolution/configs/smoke.yaml
python experiments/section_2_llm_coevolution/scripts/run.py     --config experiments/section_2_llm_coevolution/configs/smoke.yaml
python experiments/section_2_llm_coevolution/scripts/validate.py --runs runs/section_2/smoke
```
