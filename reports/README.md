# Reports

| Report | Produced by | Run type |
|---|---|---|
| [Bug analysis](bug_analysis.md) | Phase 7 offline investigation (`666865f`; reproduce with `python -m codebase_investigator demo`) | Scripted model replies; "tokens" are word counts |
| [Root cause](root_cause.md) | Same run | Scripted model replies |
| [Before/after diff](diff_foobar.md) | Same run | Scripted model replies |
| [Live bug analysis](bug_analysis_live.md) | `main.py` with `deepseek/deepseek-v3.2`, 2026-06-22 (`4300d0b`) | Live; no suspects parsed, no patch applied, verification failed ([why](../docs/EVALUATION.md#3-saved-live-agent-run-2026-06-22)) |
| [Architecture diagrams](diagrams.md) | Same live run (Graphify graph plus model insights) | Live |
| [Pipeline](pipeline.md) | `main.py` | Static diagram |
| [Blocked operations](blocked_operations.md) | Phase 6–8 finalization, 2026-06-20 | Historical record |
| [Clean-clone verification](clean_clone_verification.md) | Phase 8 verification, 2026-06-21 | Historical record |

Running `main.py` rewrites several of these files; see [Usage](../docs/USAGE.md#mainpy).
