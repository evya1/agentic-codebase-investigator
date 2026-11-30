"""Verification Node — runs tests to confirm fix.

Executes the verification command on the fixed code under a hard wall-clock
limit and records a JSON-serializable outcome in ``test_results``. The limit
comes from the constructor only, never from state, so no state value can
disable it. Process handling (process group, cleanup, output capture) lives in
``services/agent/bounded_process.py``.

Implementation: **Phase 4** (T4.15); verification-timeout hardening (PRD NFR-12).
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any

from codebase_investigator.services.agent.bounded_process import BoundedRun, run_bounded
from codebase_investigator.services.agent.limits import (
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    validate_timeout_seconds,
)
from codebase_investigator.services.agent.state import AgentState

logger = logging.getLogger(__name__)

# ``test_results["error_kind"]`` values; a completed run (pass or fail) has ``None``.
ERROR_KIND_TIMEOUT = "timeout"
ERROR_KIND_LAUNCH = "launch_error"

# Stand-in outcome for a command that never started: no status and no output.
_NOT_STARTED = BoundedRun(returncode=None, stdout="", stderr="", timed_out=False, cleanup_returncode=None)


class VerificationNode:
    """Runs the verification command under a hard limit and records the outcome.

    ``test_results`` keys: ``command``; ``returncode`` (the command's own exit
    status, ``None`` after a timeout or launch failure); ``passed`` (finished
    within the limit with status 0); ``failed`` (``0`` if passed, else ``1``);
    ``stdout``/``stderr`` (text, partial after a timeout); ``timed_out``;
    ``error_kind`` (``None``, ``"timeout"`` or ``"launch_error"``);
    ``error_message``; ``timeout_seconds``; ``duration_seconds``;
    ``cleanup_returncode`` (status seen while reaping a timed-out command,
    otherwise ``None``).

    Attributes:
        command: Default command; ``state["test_command"]`` overrides it per run.
        cwd: Default working directory; ``state["test_cwd"]`` overrides it.
        timeout_seconds: Validated wall-clock limit; not overridable from state.
    """

    def __init__(
        self,
        command: list[str] | None = None,
        cwd: Path | str = ".",
        timeout_seconds: float | None = None,
    ) -> None:
        """Initialize with a command, working directory and wall-clock limit.

        Args:
            command: Verification command; defaults to ``uv run pytest -q``.
            cwd: Directory the command runs in.
            timeout_seconds: Limit in seconds; ``None`` selects
                ``DEFAULT_VERIFICATION_TIMEOUT_SECONDS``.

        Raises:
            ValueError: If ``timeout_seconds`` is not a positive, finite number
                within ``MAX_VERIFICATION_TIMEOUT_SECONDS`` (booleans rejected).
        """
        self.command = command or ["uv", "run", "pytest", "-q"]
        self.cwd = Path(cwd)
        self.timeout_seconds = (
            DEFAULT_VERIFICATION_TIMEOUT_SECONDS
            if timeout_seconds is None
            else validate_timeout_seconds(timeout_seconds, name="VerificationNode.timeout_seconds")
        )

    def __call__(self, state: AgentState) -> AgentState:
        """Run verification and count the attempt, whatever its outcome.

        Incrementing ``iterations`` on every run (pass, failure, timeout or
        launch error) lets the workflow's conditional edge bound the
        verify→suspect retry loop by ``max_iterations``.

        Args:
            state: Current agent state.

        Returns:
            State with ``test_results`` populated and the iteration counter bumped.
        """
        logger.info("VerificationNode: running tests (limit %g s)", self.timeout_seconds)
        command: list[str] = list(state.get("test_command", self.command))
        cwd: os.PathLike[str] | str = state.get("test_cwd", self.cwd)
        started = time.monotonic()
        launch_error = ""
        try:
            run = run_bounded(command, cwd, self.timeout_seconds)
        except (OSError, ValueError) as exc:  # missing executable/cwd, no permission, bad argv
            run, launch_error = _NOT_STARTED, str(exc) or type(exc).__name__
        results = self._results(command, run, launch_error, time.monotonic() - started)
        return {**state, "test_results": results, "iterations": state.get("iterations", 0) + 1}

    def _results(self, command: list[str], run: BoundedRun, launch_error: str, elapsed: float) -> dict[str, Any]:
        """Build the ``test_results`` dict and log abnormal outcomes."""
        passed = run.returncode == 0 and not run.timed_out
        error_kind, error_message = self._classify(command, run, launch_error)
        return {
            "command": command,
            "returncode": run.returncode,
            "passed": passed,
            "failed": 0 if passed else 1,
            "stdout": run.stdout,
            "stderr": run.stderr,
            "timed_out": run.timed_out,
            "error_kind": error_kind,
            "error_message": error_message,
            "timeout_seconds": self.timeout_seconds,
            "duration_seconds": elapsed,
            "cleanup_returncode": run.cleanup_returncode,
        }

    def _classify(self, command: list[str], run: BoundedRun, launch_error: str) -> tuple[str | None, str]:
        """Return ``(error_kind, error_message)``, logging a warning for abnormal runs."""
        if run.timed_out:
            message = f"verification command exceeded the {self.timeout_seconds:g} s limit and was stopped"
            logger.warning("%s: %s (cleanup status %s)", message, command, run.cleanup_returncode)
            return ERROR_KIND_TIMEOUT, message
        if launch_error:
            logger.warning("Verification command %s could not start: %s", command, launch_error)
            return ERROR_KIND_LAUNCH, launch_error
        return None, ""
