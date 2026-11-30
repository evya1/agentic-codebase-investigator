"""Scripted gatekeeper for keyless end-to-end workflow tests.

Answers each agent node by the first words of its prompt, records every
prompt it receives, and never calls a provider.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from codebase_investigator.shared.gatekeeper import GatekeeperInterface
from codebase_investigator.shared.types_results import ProviderResponse

PREFIXES = {
    "analysis": "Identify suspect Python locations",
    "inspect": "You are a code reviewer",
    "rootcause": "Explain the root cause",
    "fix": "Propose a fix",
}

PATCH = "FILE:\napp.py\nFIND:\n    return 1\nREPLACE:\n    return 2"


class ScriptedGatekeeper(GatekeeperInterface):
    """Return canned text per node and keep the prompts for assertions."""

    def __init__(self, **responses: str) -> None:
        self.responses = {"analysis": "app.py:1-2", "inspect": "looks off", "rootcause": "returns 1",
                          "fix": PATCH, **responses}
        self.prompts: list[str] = []

    def send(self, provider: str, messages: list[Any]) -> ProviderResponse:
        """Answer the node whose prompt prefix matches."""
        prompt = messages[-1]["content"]
        self.prompts.append(prompt)
        node = next((name for name, prefix in PREFIXES.items() if prompt.startswith(prefix)), "")
        return ProviderResponse(text=self.responses.get(node, ""), input_tokens=1, output_tokens=1,
                                provider=provider, model="scripted")

    def calls(self, node: str) -> int:
        """Return how many prompts the given node sent."""
        return sum(prompt.startswith(PREFIXES[node]) for prompt in self.prompts)

    def get_call_log(self) -> list[dict[str, Any]]:
        """Unused by these tests."""
        return []

    def get_queue_status(self) -> dict[str, Any]:
        """Idle queue."""
        return {"queue_size": 0}


def make_target(root: Path) -> Path:
    """Create a tiny target whose bug is ``value()`` returning 1 instead of 2."""
    target = root / "project"
    target.mkdir()
    (target / "app.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    return target


def python_check(code: str) -> list[str]:
    """Build a verify command that runs ``code`` with this interpreter."""
    return [sys.executable, "-c", code]


CHECK_FIXED = python_check("import app; assert app.value() == 2")


def fail_then_pass(counter: Path, failures: int) -> list[str]:
    """Verify command that fails ``failures`` times, then passes (state kept in ``counter``)."""
    return python_check(
        "import pathlib, sys; p = pathlib.Path(sys.argv[1]); "
        "n = int(p.read_text()) if p.exists() else 0; p.write_text(str(n + 1)); "
        f"sys.exit(1 if n < {failures} else 0)"
    ) + [str(counter)]
