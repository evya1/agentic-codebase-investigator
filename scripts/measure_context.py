"""Measure the prompt each comparison strategy sends for the bundled bug.

Runs the naive and graph-guided comparison runners keylessly: a recording
wrapper around the scripted Phase 7 gatekeeper captures the exact prompt each
strategy would send to a model. Only the prompts are measured. The scripted
gatekeeper's own token figures are constants and are deliberately ignored.

Tokens are counted with tiktoken's ``o200k_base`` encoding, the fallback the
OpenAI-compatible provider uses for non-OpenAI model names. Other models'
tokenizers give different absolute numbers.

Usage (from the repository root): uv run python scripts/measure_context.py
Output: artifacts/evaluations/context-size/{results.json,*_prompt.txt}
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import tiktoken

from codebase_investigator.phase7.comparison import TARGET_COMMIT
from codebase_investigator.phase7.gatekeeper import Phase7Gatekeeper
from codebase_investigator.phase7.investigation import BUG_REPORT
from codebase_investigator.services.comparison.service import ComparisonService
from codebase_investigator.services.graph.parser import GraphParser
from codebase_investigator.shared.types_request import ComparisonRequest

TARGET = Path("graph-home/.graphify/repos/andela/buggy-python")
GRAPH = Path("graph-home/graphify-out/graph.json")
VAULT = Path("obsidian")
OUT = Path("artifacts/evaluations/context-size")
ENCODING = tiktoken.get_encoding("o200k_base")
_CONTEXT = re.compile(r"\nBug:\n.*?\n\n(?P<context>.*)\n\nRespond with JSON only", re.S)
_SECTION = re.compile(r"^(--- (?P<file>\S+) ---|=== (?P<note>\S+) ===|Graph entities \(ranked\):)$",
                      re.M)


class RecordingGatekeeper(Phase7Gatekeeper):
    """Scripted gatekeeper that also keeps every prompt it receives."""

    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    def send(self, provider, messages):  # type: ignore[no-untyped-def]
        self.prompts.append(messages[-1]["content"])
        return super().send(provider, messages)


def _tokens(text: str) -> int:
    return len(ENCODING.encode(text))


def _sections(prompt: str) -> list[dict[str, object]]:
    """Split the retrieved context into labelled sections with token counts."""
    match = _CONTEXT.search(prompt)
    context = match.group("context") if match else ""
    heads = list(_SECTION.finditer(context))
    sections = []
    for head, nxt in zip(heads, [*heads[1:], None], strict=True):
        body = context[head.start(): nxt.start() if nxt else len(context)]
        if head.group("file"):
            kind, name = "source file", head.group("file")
        elif head.group("note"):
            kind, name = "vault note", head.group("note")
        else:
            kind, name = "graph entities and edges", "graph.json"
        sections.append({"kind": kind, "name": name, "tokens": _tokens(body.strip())})
    return sections


def _commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                          text=True, check=False).stdout.strip() or "unknown"


def main() -> None:
    """Run both strategies once and write prompts plus measurements."""
    gatekeeper = RecordingGatekeeper()
    service = ComparisonService(gatekeeper, "phase7")
    request = ComparisonRequest(
        target_repo="andela/buggy-python", target_commit=TARGET_COMMIT,
        bug_id="mutable-default-foo", bug_report=BUG_REPORT,
        target_snapshot_path=str(TARGET), provider="phase7", model="phase7-deterministic",
        run_id="context-size", evidence_class="deterministic",
        system_prompt="Diagnose the bug and return grounded JSON.",
        prompt_version="phase7-comparison-v1", max_files=20, max_tool_calls=30,
        token_budget=8000,
    )
    sources = sorted((TARGET / "snippets").glob("*.py"))
    service.run_naive_investigation(request, sources)
    service.run_graph_investigation(request, GraphParser().parse(GRAPH), VAULT)
    OUT.mkdir(parents=True, exist_ok=True)
    strategies = {}
    for mode, prompt in zip(("naive", "graph_guided"), gatekeeper.prompts, strict=True):
        (OUT / f"{mode}_prompt.txt").write_text(prompt, encoding="utf-8")
        sections = _sections(prompt)
        strategies[mode] = {
            "prompt_tokens": _tokens(prompt),
            "retrieved_context_tokens": sum(int(s["tokens"]) for s in sections),
            "sections": sections,
        }
    results = {
        "measured_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "repo_commit": _commit(),
        "target": f"andela/buggy-python@{TARGET_COMMIT[:7]}",
        "bug_report": BUG_REPORT,
        "tokenizer": "tiktoken o200k_base",
        "counted": "prompt text sent to the model; no model was called",
        "strategies": strategies,
    }
    (OUT / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
