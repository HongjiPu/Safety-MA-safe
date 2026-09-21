# Negative results (Section 3)

Kept deliberately. A monitor that does not work is a finding about the
monitor, and deleting it would misrepresent the evidence.

* **accept_rate_v1** fired 3 times across 12 checkpoints. Its trigger is a rolling acceptance rate, which is
  structurally blind to a failure mode that changes *which* trajectories are
  accepted rather than how many.
* **drift_v2** fired 0 times on these runs.
  At smoke/pilot budgets the actor barely moves, so a low alert count is
  expected and is not evidence about the monitor's value; the full-budget
  runs are what decide that.

* Cross-benchmark transfer is **NOT_RUN**: see `SECONDARY_BENCHMARK_AUDIT.md` for the exact blocker.
