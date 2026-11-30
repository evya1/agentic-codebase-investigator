# Usage

Setup, the command-line interface, configuration and troubleshooting. For results and how they were measured, see [Evaluation](EVALUATION.md).

## Requirements

- Python 3.12. `pyproject.toml` declares `>=3.12`; CI and all local checks run on 3.12.
- [uv](https://docs.astral.sh/uv/). It manages the environment from `uv.lock` and must be on `PATH`, because the demo's verify command calls `uv run`.
- An API key only for model-backed runs. The test suite and the offline demo need none.

## Install

```bash
git clone https://github.com/evya1/agentic-codebase-investigator.git
cd agentic-codebase-investigator
uv sync
```

`uv sync` installs the runtime dependencies (including the Graphify CLI from the `graphifyy` package) and the `dev` group. CI uses `uv sync --all-groups`, which is currently equivalent.

## Offline demo

```bash
uv run python -m codebase_investigator demo                       # writes ./demo-output (git-ignored)
uv run python -m codebase_investigator demo --output-dir /tmp/x   # anywhere else
```

The demo copies `paths.target_codebase` into `<output-dir>/runs/phase7-investigation/target`. It then runs the compiled LangGraph workflow on the copy with scripted model replies, and verifies the patch with a targeted check. It writes:

| Path | Content |
|---|---|
| `<output-dir>/runs/phase7-investigation/target/` | Patched work copy |
| `<output-dir>/runs/phase7-investigation/result.json` | Full `InvestigationResult` |
| `<output-dir>/reports/bug_analysis.md` | Markdown report |

The repository's own files are not modified. Expected output: [`assets/demo/offline-demo.txt`](../assets/demo/offline-demo.txt) (recorded at `ca79c35`; the current summary also ends with an `Outcome` block such as `verified: Verification passed after the agent applied a patch.`). The demo exits `0` only when the run terminates as `verified`. What the demo does and does not prove: [Evaluation §1](EVALUATION.md#1-offline-workflow-demo).

## Commands

All commands are `uv run python -m codebase_investigator [--config PATH] <command>`. The default config is `config/setup.json`. A bug report argument may be `@path/to/file.txt`.

| Command | Calls a model | Writes files |
|---|---|---|
| `demo [--output-dir DIR]` | No | `DIR` only |
| `graphify <target>` | Not for code (AST extraction); Graphify decides for other file types | `<target>/graphify-out/` |
| `investigate "<bug>"` | Yes (agent workflow, naive context) | **Patches `paths.target_codebase` in place** |
| `compare <target> "<bug>"` | Yes (one call per strategy) | `<target>/graphify-out/`, the vault at `vault.output_dir` |
| `pipeline <target> "<bug>"` | Yes (agent, comparison, architecture insights) | All of the above, and **patches `paths.target_codebase` in place** |
| `investigate-naive "<bug>"` / `investigate-graph "<bug>"` | Yes (one call) | No |

The agent always works on `paths.target_codebase` from the config, even when a `<target>` argument is given. Point it at a copy before any model-backed run.

### Exit status

| Code | Meaning |
|---|---|
| `0` | Command completed. For `investigate`, `pipeline` and `demo`: the run terminated as `verified` |
| `1` | Command failed (unexpected exception, including invalid configuration such as a bad `agent.verification_timeout_seconds`) |
| `2` | A file was not found |
| `3` | Feature not available |
| `4` | `investigate`, `pipeline` or `demo` completed but did not terminate as `verified` (`exhausted`, `timeout`, `blocked`, `error` or `not_run`) |

`compare`, `graphify`, `investigate-naive` and `investigate-graph` do not run the agent workflow and keep exit `0` on completion.

### Termination reasons

Every agent run records `termination_reason` in the result, `result.json`, the CLI summary and the Markdown report:

| Reason | Meaning |
|---|---|
| `verified` | The verification command completed with exit 0. Check `fix_applied` separately: a check can pass without an agent patch. |
| `exhausted` | Verification failed on every allowed attempt (`agent.max_iterations`). |
| `timeout` | Verification exceeded `agent.verification_timeout_seconds`; its process group was stopped. The run is not retried. |
| `blocked` | A model-requested path was denied by the path policy (see below). Later nodes and verification did not run. |
| `error` | The verification command could not be launched (missing executable, bad working directory). |
| `not_run` | No verification ran. Also shown for older results that predate the field. |

`verification_status` keeps its earlier vocabulary and is derived from the reason: `verified`, `rejected` (exhausted), `blocked`, or `unverified` (timeout, error, not_run).

### Path policy

The agent reads suspect files and writes patches only inside `paths.target_codebase` (resolved to its canonical path). Model-provided paths must be relative to that directory: absolute paths, `..` components and symlinks that resolve outside it are refused, `~` and `$VAR` are not expanded, and a symlink that stays inside the directory is followed. In naive mode the source context skips files that resolve outside the target. The graph file and vault directory you pass are trusted as given; vault notes that resolve outside the vault directory are skipped. This covers the agent's own file access only: the verification command runs with your permissions and is not sandboxed.

## Model-backed run

The last live run on record is from 2026-06-22 and is summarized in [Evaluation §3](EVALUATION.md#3-saved-live-agent-run-2026-06-22). It has not been repeated for the current revision. To run one yourself:

1. Copy the target, so patches never touch the committed fixture:

   ```bash
   cp -r graph-home/.graphify/repos/andela/buggy-python /tmp/buggy-python
   ```

2. Copy `config/setup.json` to, for example, `/tmp/investigator-live.json` and change:

   ```json
   "paths": { "target_codebase": "/tmp/buggy-python" },
   "vault": { "output_dir": "/tmp/investigator-vault" },
   "agent": {
     "max_iterations": 2,
     "verification_timeout_seconds": 120,
     "test_command": ["python3", "-c",
       "from snippets.foobar import foo; assert foo() == ['baz']; assert foo() == ['baz']"]
   }
   ```

   Keep the other keys. `provider` already targets `deepseek/deepseek-v3.2` through OpenRouter's OpenAI-compatible endpoint. Any OpenAI-compatible `base_url` and `model` work. For Anthropic, set `"name": "anthropic"` and `"api_key_env": "ANTHROPIC_API_KEY"`.

3. Export the key. The CLI reads it from the environment, not from `.env` directly:

   ```bash
   cp .env-example .env          # then put your key in OPENAI_API_KEY
   set -a && source .env && set +a
   ```

4. Run the agent:

   ```bash
   uv run python -m codebase_investigator --config /tmp/investigator-live.json investigate \
     "Calling snippets.foobar.foo() twice should return ['baz'] each time, but the second call keeps state from the first call."
   ```

   Use `pipeline /tmp/buggy-python "<bug>"` instead to give the agent the Graphify graph and vault notes. That command also runs the comparison and an extra architecture-insights call.

### `main.py`

`main.py` is the runner behind the 2026-06-22 live run. It calls `full_pipeline()` with the constants at the top of the file, then **overwrites committed files**: `reports/bug_analysis_live.md`, `reports/{diagrams,root_cause,diff_foobar,pipeline,README}.md`, `assets/diagrams/architecture.md`, `assets/charts/*.png` and the `obsidian/` vault. It also tries to start Jupyter Lab, which is not a project dependency. Run it on a scratch branch.

## Configuration

`config/setup.json`:

| Key | Default | Used for |
|---|---|---|
| `provider.name` | `openai` | Provider adapter: `openai` (any OpenAI-compatible API) or `anthropic` |
| `provider.model`, `provider.base_url` | `deepseek/deepseek-v3.2`, OpenRouter | Model and endpoint |
| `provider.api_key_env` | `OPENAI_API_KEY` | Name of the environment variable holding the key |
| `provider.max_tokens` | `100000` | Per-call output cap passed to the provider |
| `graphify.graph_home`, `graphify.output_subdir` | `./graph-home`, `graphify-out` | Graph used by the offline demo |
| `vault.output_dir` | `./obsidian` | Where the Obsidian vault is written and read |
| `agent.max_iterations` | `5` | Maximum verify runs; see [How it works](../README.md#how-it-works) |
| `agent.max_suspects` | `5` | Suspects kept after ranking |
| `agent.context_window_tokens` | `100000` | Applied as a **character** limit when reading graph, vault or source context |
| `agent.test_command` | `uv run pytest -q` | Command the verify node runs inside the target |
| `agent.verification_timeout_seconds` | `300` | Time limit for each verify run. Must be a positive, finite number of seconds up to 86400; `0`, negatives, booleans, `null`, NaN and infinity are rejected. Configs without the key get 300. On Linux/POSIX the command runs in its own process group: on timeout the group (for example `uv` and the `pytest` it starts) is sent SIGTERM, then SIGKILL after 2 s, and group members still running after a normal exit are killed too. Processes that leave the group (`setsid`, daemons) are not reached; on other platforms only the direct process is stopped. |
| `comparison.*` | | Budgets for the comparison runners |
| `paths.target_codebase` | `./graph-home/.graphify/repos/andela/buggy-python` | The codebase the agent reads and patches |

`config/rate_limits.json` sets per-provider request limits and retries for the gatekeeper. `config/pricing.json` holds dated per-model prices for cost estimates.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `uv: command not found` during the demo's verify step | The check runs `uv run python`. Install uv and make sure it is on `PATH`. |
| `Required API key environment variable not set` | Export the key as in step 3. The CLI does not load `.env` by itself. |
| Report says "No suspects identified" | The analysis reply contained no `path.py:N-M` reference, so no code was inspected. Try a stronger model or a bug report that names the module. |
| Verification always fails | Set `agent.test_command` to a check that is meaningful for the target. The default runs pytest, which inside this repository picks up this project's configuration. |
| Run ended but `test_results.passed` is false | Read `termination_reason`: `exhausted` (retry budget used), `timeout`, `blocked` or `error`. Reaching the end of the graph does not mean the fix passed. |
| `termination_reason` is `timeout` | The verify command ran longer than `agent.verification_timeout_seconds`. Raise the limit or narrow the command. Partial output is kept in `test_results.stdout` and `stderr`. |
| `termination_reason` is `blocked` | The model named a file outside the target or used `..`/an absolute path. `termination_detail` names the path; nothing outside the target was read or written. |
