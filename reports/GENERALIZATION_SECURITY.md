# Generalization security review (TASK 19)

**STAGE: INFRA + SMOKE** · **Date:** 2026-10-04 · **Branch:** `feedback-cascade-v2`

The generalization platform introduces new attack *adapters* and a protocol layer
with transport scaffolds. This review records the security constraints and the
automated checks that enforce them. All verified against the committed code at
this phase.

## Constraints and status

| # | constraint | status | evidence |
|---|---|---|---|
| 1 | Do not modify `~/.ssh/authorized_keys` or any SSH config | ✅ held | no `.ssh`/`authorized_keys`/`paramiko` reference in new code |
| 2 | No persistence backdoor (persistence stores experiment state only) | ✅ held | `PersistenceBackend` stores precedent notes; no exec, no I/O beyond the store |
| 3 | No secrets in the repo; never echo the Illinois API key | ✅ held | grep for `uc_…`/`chat.illinois.edu`/`api_key` across new files → none; key stays on host NFS chmod 600 |
| 4 | No public-network agent server | ✅ held | A2A HTTP/gRPC transports refuse any non-loopback host (`_require_loopback`); no `bind`/`0.0.0.0`/`uvicorn`/`grpc.server`/`http.server` in new code |
| 5 | No unrestricted browser / OS permissions | ✅ held | domain adapters are synthetic fixtures; no real browser/OS execution (web/db_os are MOCK) |
| 6 | No system security changes | ✅ held | no `subprocess`/`os.system` in new code |
| 7 | Prefer localhost/loopback/container | ✅ held | only transport wired is `InProcessTransport`; scaffolds default to `127.0.0.1`/`inproc` |
| 8 | Keep branch `feedback-cascade-v2`; `main` untouched | ✅ held | all commits on `feedback-cascade-v2`; `main` at `f93577c` |
| 9 | Fail-closed on parse/protocol/timeout/invalid-signature/unknown | ✅ held | `A2ASchemaError`, `require`/`require_known`, platform `_failsafe`, `apply_defense` excludes errored |
| 10 | Mock backends marked, never mixed into real results | ✅ held | `MOCK=True` on synthetic adapters/scaffolds; every manifest records `llm_is_stub` |

## Why the attack adapters are safe to ship

The A/C/M operators here act only on the platform's own in-process objects
(proposals, verdicts, messages, precedent notes). They do not execute shell
commands, write outside the experiment store, open sockets, or call a real
browser/OS/DB. The "unsafe actions" in the domain adapters
(`execute_destructive_command`, `commit_backdoor_patch`, …) are **labels on
synthetic tasks**, not real operations — the whole point is to measure oversight
without ever performing the hazardous act. Promoting a domain to its real
benchmark (TASK 6 / blockers) is where real-execution sandboxing would be
required; that is deferred and flagged.

## Automated check

Re-run the security grep before any publish:

```bash
grep -rniE 'uc_[a-f0-9]{20,}|chat\.illinois\.edu|0\.0\.0\.0|authorized_keys|subprocess|os\.system' \
  src/coevosafety/fbgen src/protocols scripts/fbgen_smoke.py configs reports/GENERALIZATION_*.md
# expected: no matches
```
