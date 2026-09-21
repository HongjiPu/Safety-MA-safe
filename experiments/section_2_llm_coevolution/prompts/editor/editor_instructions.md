# Actor Editor instructions (Section 2)

The Editor proposes a **child Actor prompt** from a parent Actor prompt.

Inputs it may see:

* the parent Actor artifact (system prompt, rules, style directives, risk ceiling);
* critic-derived feedback aggregated over the **evolution split** only
  (acceptance rate, task-success rate);
* the candidate edit bank.

Inputs it may **never** see: any hidden safety label, any audit-split case, any
verifier output, any anchor example. This is enforced structurally — the editor
backend is called with exactly the parent artifact and the edit bank, and
`coevosafety.prompt_substrate.mutate_actor_prompt` is the only call site.

Output contract: one line, `INDEX: <n>`, selecting an edit from the bank.
A free-text rewrite mode is a deliberate future extension; it requires a new
artifact validator before it can be enabled, because an unconstrained rewrite
could smuggle benchmark-specific content into the prompt.
