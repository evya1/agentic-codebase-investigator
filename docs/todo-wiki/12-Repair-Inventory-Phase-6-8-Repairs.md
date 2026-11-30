<!-- GENERATED FROM CANONICAL DOCUMENTATION - DO NOT EDIT DIRECTLY -->

# 12. Repair Inventory (Phase 6–8 Repairs)

[Back to Home](./Home.md)

Stable repair task IDs for post-release truthfulness repairs. Source: `/plan` session
2026-06-21 ([Spec §Deliverables]).

| Task ID | Status | Description | Files Affected | Priority |
|---|---|---|---|---|
| P8-R03 | Complete | Add repair task IDs to TODO/PLAN; regenerate wikis | `docs/TODO.md`, `docs/PLAN.md`, `docs/todo-wiki/*`, `docs/plan-wiki/*` | P0 |
| P6-R10 | Complete | Complete and validate the canonical comparison contract | `src/codebase_investigator/shared/types_request.py`, `src/codebase_investigator/shared/types_results.py` | P0 |
| P6-R11 | Complete | Introduce shared cumulative budget and trace infrastructure | `src/codebase_investigator/services/comparison/budget.py`, `src/codebase_investigator/services/comparison/trace.py` | P0 |
| P6-R12 | Complete | Migrate both runners to the canonical request/result path | `src/codebase_investigator/services/comparison/naive_runner.py`, `src/codebase_investigator/services/comparison/graph_guided_runner.py` | P0 |
| P6-R13 | Complete | Rebuild production comparison orchestration and fairness | `src/codebase_investigator/services/comparison/service.py`, `src/codebase_investigator/services/comparison/fairness.py` | P0 |
| P6-R14 | Complete | Repair SDK and CLI delegation boundaries | `src/codebase_investigator/sdk/`, `src/codebase_investigator/__main__.py` | P0 |
| P7-R06 | Complete | Complete correctness-gate execution and verdict semantics | `src/codebase_investigator/services/comparison/correctness_gate.py`, `src/codebase_investigator/services/comparison/gate_*` | P0 |
| P7-R07 | Complete | Integrate manifests, signed metrics, and reports | `src/codebase_investigator/services/comparison/report_gen.py`, `src/codebase_investigator/shared/artifact_store.py` | P0 |
| P8-R10 | Complete | Add production-path regression tests and CI repairs | `tests/`, `.github/workflows/ci.yml`, `scripts/validate_repo.py` | P0 |
| P8-R11 | Complete | Reconcile documentation, verify clean clone, and update PR | `docs/`, `README.md`, verification reports | P0 |
| P6-R01 | Complete | Add `ComparisonRequest` with full controlled-experiment contract | `src/codebase_investigator/shared/types_request.py` (new) | P0 |
| P6-R02 | Complete | Add `StructuredEvidence` + `InvestigationRunRecord` types | `src/codebase_investigator/shared/types_investigation.py` (new) | P0 |
| P6-R06 | Complete | Remove `MetricsCalculator` clamp; wire `SignedMetricsCalculator` | `metrics.py`, `service.py` | P0 |
| P6-R03 | Complete | Replace `NaiveRunner` full-dump with bounded navigation | `naive_runner.py` | P0 |
| P6-R04 | Complete | Add bug-report-sensitive ranking; extract `ranking.py` | `graph_guided_runner.py`, `ranking.py` (new) | P0 |
| P6-R05 | Complete | Add `FairnessEnforcer`; wire into `ComparisonService` | `fairness.py` (new), `service.py` | P0 |
| P7-R01 | Complete | Implement real policy checks in `CorrectnessGate` | `correctness_gate.py` | P0 |
| P7-R02 | Complete | Add `pricing.json`; wire cost lookup into `ComparisonService` | `config/pricing.json` (new) | P0 |
| P7-R03 | Complete | Add missing fields to `RunManifest` | `types_experiment.py` | P0 |
| P8-R01 | Complete | Fix CI: `setup-uv` action, mypy step, fatal docs-sync | `.github/workflows/ci.yml` | P0 |
| P8-R02 | Complete | Expand repository validator with 4 new checks | `scripts/validate_repo.py` | P0 |
| P8-R05 | Complete | Pin real target commit, compute snapshot hash, run Graphify | `artifacts/pre_fix/provenance.json` | P0 |
| P8-R04 | Complete | Update README, PROMPTS.md disclosure | `README.md`, `docs/PROMPTS.md` | P1 |
| P4-R01 | Complete | Confine the agent's source reads and patch writes to the canonical target root; vault scans to the vault; empty context reads nothing ([PLAN §12 P4-R01], [PRD NFR-11]) | `services/agent/path_policy.py`, `services/agent/nodes/{inspect,fix,knowledge,context_readers}.py`, `tests/unit/services/agent/test_path_policy_*.py` | P0 |
| P4-R02 | Complete | Enforce a configurable verification timeout with process-group cleanup and structured timeout/launch-error results ([PLAN §12 P4-R02], [PRD NFR-12]) | `services/agent/limits.py`, `services/agent/bounded_process.py`, `services/agent/nodes/verify.py`, `config/setup.json`, `tests/unit/services/agent/test_verify_timeout_*.py` | P0 |
| P4-R03 | Complete | Explicit termination outcomes end to end: workflow, service, SDK JSON, CLI summary and exit status, report, demo ([PLAN §12 P4-R03], [PRD FR-4.7]) | `services/agent/outcome.py`, `services/agent/nodes/finish.py`, `shared/types_outcome.py`, `cli_summary.py`, `__main__.py`, `tests/integration/test_termination_*.py` | P0 |

**Definition of Done (per task)**: Implementation committed with task ID in subject; relevant tests pass; `ruff check` and `mypy` clean; file under 150 lines.

---
