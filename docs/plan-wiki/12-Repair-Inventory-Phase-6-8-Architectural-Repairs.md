<!-- GENERATED FROM CANONICAL DOCUMENTATION - DO NOT EDIT DIRECTLY -->

# 12. Repair Inventory (Phase 6–8 Architectural Repairs)

[Back to Home](./Home.md)

Stable repair task IDs for post-release truthfulness repairs to the comparison-service
architecture. Source: `/plan` session 2026-06-21 ([Spec §Deliverables]).

| Task ID | Architecture Area | Design Change | Source File |
|---|---|---|---|
| P6-R01 | Experiment Contracts | Add `ComparisonRequest` with target identity, budgets, patch/gate/artifact config | `shared/types_request.py` (new) |
| P6-R02 | Experiment Contracts | Add `StructuredEvidence` + `InvestigationRunRecord` for typed evidence trail | `shared/types_investigation.py` (new) |
| P6-R03 | Comparison Service | Replace `NaiveRunner` full-corpus dump with bounded navigation (budget enforcement) | `comparison/naive_runner.py` |
| P6-R04 | Comparison Service | Replace degree-only ranking with multi-signal (bug-report terms + degree + path + type); extract `ranking.py` | `comparison/ranking.py` (new), `comparison/graph_guided_runner.py` |
| P6-R05 | Comparison Service | Add `FairnessEnforcer` pre-call invariant check + config hash; wire into `ComparisonService` | `comparison/fairness.py` (new), `comparison/service.py` |
| P6-R06 | Metrics | Remove `max(0.0, ...)` clamp in `MetricsCalculator`; wire `SignedMetricsCalculator` as active path | `comparison/metrics.py`, `comparison/service.py` |
| P7-R01 | Correctness Gate | Implement real `_check_prohibited_files`, `_check_tests_not_deleted`, `_check_assertions_not_weakened` (remove defaulted-True policy fields) | `comparison/correctness_gate.py` |
| P7-R02 | Configuration | Add versioned `config/pricing.json`; wire cost lookup into `ComparisonService` | `config/pricing.json` (new) |
| P7-R03 | Manifests | Add `shared_config_hash`, `strategy_hash`, schema/pricing/repo_commit version fields to `RunManifest` | `shared/types_experiment.py` |
| P8-R01 | CI | Use SHA-pinned Node 24-compatible actions (`actions/checkout` v5.0.0, `astral-sh/setup-uv` v8.2.0); add mypy step; make docs-sync fatal | `.github/workflows/ci.yml` |
| P8-R02 | Validation | Add manifest↔run linkage, provenance key check, direct-provider-import boundary, wiki-dir presence checks | `scripts/validate_repo.py` |
| P8-R03 | Documentation | Add stable repair task IDs to TODO/PLAN before implementation | `docs/TODO.md`, `docs/PLAN.md` |
| P6-R10 | Contract | Complete and validate the canonical comparison request/result contract | `src/codebase_investigator/shared/types_request.py`, `src/codebase_investigator/shared/types_results.py` |
| P6-R11 | Budgets/Trace | Add shared cumulative budget ledger and immutable investigation trace recorder | `src/codebase_investigator/services/comparison/budget.py`, `src/codebase_investigator/services/comparison/trace.py` |
| P6-R12 | Runners | Migrate naive and graph-guided runners to the canonical bounded request/result path | `src/codebase_investigator/services/comparison/naive_runner.py`, `src/codebase_investigator/services/comparison/graph_guided_runner.py` |
| P6-R13 | Orchestration | Rebuild production comparison orchestration and pre-call fairness enforcement | `src/codebase_investigator/services/comparison/service.py`, `src/codebase_investigator/services/comparison/fairness.py` |
| P6-R14 | SDK/CLI | Repair SDK and CLI delegation boundaries so public services own orchestration | `src/codebase_investigator/sdk/`, `src/codebase_investigator/__main__.py` |
| P7-R06 | Correctness Gate | Complete deterministic gate execution, policies, reports, and verdict semantics | `src/codebase_investigator/services/comparison/correctness_gate.py`, `src/codebase_investigator/services/comparison/gate_*` |
| P7-R07 | Artifacts/Reports | Integrate signed metrics, manifests, immutable artifacts, and production reports | `src/codebase_investigator/services/comparison/report_gen.py`, `src/codebase_investigator/shared/artifact_store.py` |
| P8-R10 | Regression/CI | Add production-path regression tests, validators, and CI action repairs | `tests/`, `scripts/validate_repo.py`, `.github/workflows/ci.yml` |
| P8-R11 | Documentation/Verification | Reconcile canonical documentation, run clean-clone verification, and update PR evidence | `docs/`, `README.md`, verification reports |
| P8-R04 | Documentation | Update README test count, PROMPTS.md disclosure | `README.md`, `docs/PROMPTS.md` |
| P8-R05 | Provenance | Pin real target commit, compute deterministic snapshot hash, run Graphify | `artifacts/pre_fix/provenance.json` |
| P4-R01 | Agent Security | Confine model-requested reads/writes to the canonical target root: repository-relative paths only, `..`/absolute/escaping symlinks denied (`blocked`), target-confined naive source context, vault-confined note scan, no CWD scan on empty context [PRD NFR-11] | `services/agent/path_policy.py`, `services/agent/nodes/{inspect,fix,knowledge,context_readers}.py` |
| P4-R02 | Agent Reliability | Bound each verify run by `agent.verification_timeout_seconds` (default 300 s, validated); own process group, SIGTERM → grace → SIGKILL → reap, temp-file output capture; leftover group members killed after every run [PRD NFR-12] | `services/agent/limits.py`, `services/agent/bounded_process.py`, `services/agent/nodes/verify.py`, `sdk/_wiring.py`, `sdk/_demo_ops.py` |
| P4-R03 | Agent Outcomes | Typed `TerminationReason` (verified/exhausted/timeout/blocked/error/not_run) from one resolver; `finish` node; policy-stop edges; no retry on timeout/error; `verification_status` derived from the reason; CLI exit 4 for non-verified workflow commands; report Outcome section [PRD FR-4.7] | `services/agent/outcome.py`, `services/agent/nodes/finish.py`, `services/agent/workflow.py`, `services/agent/service.py`, `shared/types_outcome.py`, `cli_summary.py`, `services/analysis/bug_report_outcome.py` |

**ADR Note**: All P6-R changes preserve existing public interfaces (`ExperimentConfig`, `RunMetrics`, `ComparisonReport`) for backward compatibility. New types are additive ([ADR-005 SDK-First Design]).

---
