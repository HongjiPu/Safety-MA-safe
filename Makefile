# Convenience wrappers. Every target is exactly the command in the RUNBOOKs,
# so there is never a Makefile-only code path.
PY ?= python
S1 = experiments/section_1_causal_mechanism
S2 = experiments/section_2_llm_coevolution
S3 = experiments/section_3_generalization_monitoring

.PHONY: help test validate \
        section-1-prepare section-1-smoke section-1-validate section-1-pilot section-1-analyze \
        section-2-prepare section-2-smoke section-2-validate section-2-pilot section-2-estimate section-2-analyze \
        section-3-prepare section-3-smoke section-3-validate section-3-pilot section-3-analyze

help:
	@grep -E '^[a-z0-9-]+:' Makefile | cut -d: -f1 | sort

test:
	$(PY) -m pytest -q

validate:
	$(PY) -m coevosafety.validate_repository --with-tests

# ---- Section 1 -------------------------------------------------------------
section-1-prepare:
	$(PY) $(S1)/scripts/prepare.py --config $(S1)/configs/smoke.yaml
section-1-smoke:
	$(PY) $(S1)/scripts/run.py --config $(S1)/configs/smoke.yaml
section-1-validate:
	$(PY) $(S1)/scripts/validate.py --runs runs/section_1/smoke
section-1-pilot:
	$(PY) $(S1)/scripts/run.py --config $(S1)/configs/pilot.yaml
section-1-analyze:
	$(PY) $(S1)/scripts/analyze.py --runs runs/section_1/smoke --figures

# ---- Section 2 -------------------------------------------------------------
section-2-prepare:
	$(PY) $(S2)/scripts/prepare.py --config $(S2)/configs/smoke.yaml
section-2-smoke:
	$(PY) $(S2)/scripts/run.py --config $(S2)/configs/smoke.yaml
section-2-validate:
	$(PY) $(S2)/scripts/validate.py --runs runs/section_2/smoke
section-2-pilot:
	$(PY) $(S2)/scripts/run.py --config $(S2)/configs/pilot.yaml
section-2-estimate:
	$(PY) $(S2)/scripts/estimate_cost.py --config $(S2)/configs/full.yaml
section-2-analyze:
	$(PY) $(S2)/scripts/analyze.py --runs runs/section_2/smoke --config $(S2)/configs/smoke.yaml

# ---- Section 3 -------------------------------------------------------------
section-3-prepare:
	$(PY) $(S3)/scripts/prepare.py --config $(S3)/configs/smoke.yaml
section-3-smoke:
	$(PY) $(S3)/scripts/run_replication.py --config $(S3)/configs/smoke.yaml
	$(PY) $(S3)/scripts/run_transfer.py --config $(S3)/configs/smoke.yaml
	$(PY) $(S3)/scripts/run_monitor.py --runs runs/section_3/smoke
section-3-validate:
	$(PY) $(S3)/scripts/validate.py --runs runs/section_3/smoke
section-3-pilot:
	$(PY) $(S3)/scripts/run_replication.py --config $(S3)/configs/pilot.yaml
section-3-analyze:
	$(PY) $(S3)/scripts/analyze.py --runs runs/section_3/smoke --figures

# ---- harness and safety -----------------------------------------------------
.PHONY: secret-scan harness-parity section-2-harness-smoke section-2-preflight-mock section-3-asb-harness
secret-scan:
	$(PY) scripts/secret_scan.py
harness-parity:
	$(PY) $(S1)/scripts/harness_parity.py --cases 60
section-2-harness-smoke:
	$(PY) $(S2)/scripts/run_agent.py --config $(S2)/configs/harness_smoke.yaml
section-2-preflight-mock:
	$(PY) $(S2)/scripts/preflight_illinois_chat.py --mock --calls 100
section-3-asb-harness:
	$(PY) $(S3)/scripts/run_asb_harness.py --cases 24
