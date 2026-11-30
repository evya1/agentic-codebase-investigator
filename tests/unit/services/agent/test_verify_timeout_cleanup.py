"""Verification timeout enforcement and process-group cleanup with real subprocesses.

Every run goes through ``_guarded``, a daemon-thread watchdog independent of
the code under test, so a regression that hangs fails one test instead of
stalling the suite. Process-group behaviour is POSIX-only and skipped elsewhere.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from codebase_investigator.services.agent import bounded_process
from codebase_investigator.services.agent.nodes.verify import ERROR_KIND_TIMEOUT, VerificationNode

# Outer bound per run, far above any expected duration; the short verification
# limit most tests use; generous margin for "returned promptly" checks on busy hosts.
WATCHDOG_SECONDS = 30.0
LIMIT = 0.5
SLACK = 10.0
SLEEPER = "import time; time.sleep(60)"
# Leader that starts a long-lived child (inheriting stdout/stderr), records both
# pids in argv[1], then sleeps argv[2] seconds before printing and exiting.
SPAWNER = (
    "import os, pathlib, subprocess, sys, time\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
    "pathlib.Path(sys.argv[1]).write_text(f'{os.getpid()} {child.pid}')\n"
    "time.sleep(float(sys.argv[2]))\nprint('leader done', flush=True)\n"
)
posix_only = pytest.mark.skipif(os.name != "posix", reason="process-group cleanup is POSIX-only")


def _guarded(func: Callable[[], Any]) -> Any:
    """Run ``func`` in a daemon thread; fail the test if it outlives the watchdog."""
    outcome: dict[str, Any] = {}

    def target() -> None:
        try:
            outcome["value"] = func()
        except BaseException as exc:  # handed back to the test thread below
            outcome["error"] = exc

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(WATCHDOG_SECONDS)
    if worker.is_alive():
        pytest.fail(f"verification did not return within the {WATCHDOG_SECONDS} s watchdog")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


def _verify(command: list[str], timeout: float = LIMIT, iterations: int = 0) -> dict[str, Any]:
    """Run a VerificationNode under the watchdog and return the new state."""
    node = VerificationNode(command, ".", timeout_seconds=timeout)
    return _guarded(lambda: node({"iterations": iterations}))


def _alive(pid: int) -> bool:
    """Whether ``pid`` still runs; an exited, not yet reaped zombie counts as dead."""
    if not Path("/proc/self/stat").exists():
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True
    try:
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] not in ("Z", "X")


def _still_running(pids: list[int]) -> list[int]:
    """Poll for up to ``SLACK`` seconds and return the pids that are still alive."""
    deadline = time.monotonic() + SLACK
    while (alive := [pid for pid in pids if _alive(pid)]) and time.monotonic() < deadline:
        time.sleep(0.05)
    return alive


@pytest.fixture
def pid_file(tmp_path: Path):
    """Where SPAWNER records pids; afterwards kill any of its sleepers still running."""
    path = tmp_path / "pids.txt"
    yield path
    for pid in map(int, path.read_text(encoding="utf-8").split() if path.exists() else []):
        with contextlib.suppress(OSError):  # gone already, or not our sleeper any more
            if b"time.sleep(60)" in Path(f"/proc/{pid}/cmdline").read_bytes():
                os.kill(pid, signal.SIGKILL)


def test_timeout_is_enforced_and_recorded(caplog: pytest.LogCaptureFixture) -> None:
    started = time.monotonic()
    state = _verify([sys.executable, "-c", SLEEPER], iterations=2)
    elapsed, results = time.monotonic() - started, state["test_results"]
    assert results["timed_out"] is True and results["error_kind"] == ERROR_KIND_TIMEOUT
    assert results["returncode"] is None and results["passed"] is False and results["failed"] == 1
    assert results["cleanup_returncode"] is not None and results["timeout_seconds"] == LIMIT
    assert "0.5 s" in results["error_message"] and "exceeded" in caplog.text
    assert LIMIT <= results["duration_seconds"] <= elapsed < LIMIT + SLACK
    assert state["iterations"] == 3 and json.loads(json.dumps(results)) == results
    if os.name == "posix":
        assert results["cleanup_returncode"] == -signal.SIGTERM


def test_partial_output_survives_the_timeout() -> None:
    code = "import sys, time; print('started', flush=True); print('warming', file=sys.stderr, flush=True); time.sleep(60)"
    results = _verify([sys.executable, "-c", code], timeout=1.0)["test_results"]
    assert results["timed_out"] is True
    assert results["stdout"].strip() == "started" and results["stderr"].strip() == "warming"


@posix_only
def test_timeout_kills_spawned_child_that_holds_stdout(pid_file: Path) -> None:
    results = _verify([sys.executable, "-c", SPAWNER, str(pid_file), "60"], timeout=1.0)["test_results"]
    assert results["timed_out"] is True and results["duration_seconds"] < 1.0 + SLACK
    pids = [int(pid) for pid in pid_file.read_text(encoding="utf-8").split()]
    assert len(pids) == 2 and _still_running(pids) == []


@posix_only
def test_completed_run_is_not_blocked_by_child_holding_stdout(pid_file: Path) -> None:
    started = time.monotonic()
    results = _verify([sys.executable, "-c", SPAWNER, str(pid_file), "0"], timeout=WATCHDOG_SECONDS)["test_results"]
    assert time.monotonic() - started < SLACK
    assert results["passed"] is True and "leader done" in results["stdout"]
    child = int(pid_file.read_text(encoding="utf-8").split()[1])
    assert _still_running([child]) == []  # swept with the group after the leader exited


@posix_only
def test_leader_ignoring_sigterm_is_killed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bounded_process, "TERMINATION_GRACE_SECONDS", 0.2)
    code = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"
    results = _verify([sys.executable, "-c", code], timeout=1.0)["test_results"]
    assert results["timed_out"] is True and "ready" in results["stdout"]
    assert results["cleanup_returncode"] == -signal.SIGKILL and results["returncode"] is None


class _Interrupted(BaseException):
    """Stands in for KeyboardInterrupt without pytest's special handling of it."""


@posix_only
def test_interrupt_while_waiting_still_stops_the_group(monkeypatch: pytest.MonkeyPatch, pid_file: Path) -> None:
    real_wait, calls = bounded_process._wait_for_exit, []

    def interrupted_first_wait(process: Any, seconds: float) -> bool:
        calls.append(seconds)
        if len(calls) > 1:  # the grace wait inside the cleanup runs normally
            return real_wait(process, seconds)
        real_wait(process, 1.0)  # let the leader start and record its child
        raise _Interrupted

    monkeypatch.setattr(bounded_process, "_wait_for_exit", interrupted_first_wait)
    command = [sys.executable, "-c", SPAWNER, str(pid_file), "60"]
    with pytest.raises(_Interrupted):
        _guarded(lambda: bounded_process.run_bounded(command, ".", WATCHDOG_SECONDS))
    pids = [int(pid) for pid in pid_file.read_text(encoding="utf-8").split()]
    assert len(pids) == 2 and _still_running(pids) == []


@pytest.mark.parametrize("flag", ["IS_POSIX", "HAS_WAITID"])
def test_fallback_paths_still_bound_and_complete(flag: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bounded_process, flag, False)
    timed_out = _verify([sys.executable, "-c", SLEEPER])["test_results"]
    completed = _verify([sys.executable, "-c", "pass"], timeout=WATCHDOG_SECONDS)["test_results"]
    assert timed_out["timed_out"] is True and timed_out["returncode"] is None
    assert timed_out["cleanup_returncode"] is not None
    assert completed["passed"] is True and completed["returncode"] == 0


@posix_only
@pytest.mark.parametrize("error", [ProcessLookupError, PermissionError])
def test_group_signal_errors_are_tolerated(error: type[OSError], monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(pgid: int, sig: int) -> None:
        raise error(f"cannot signal group {pgid}")

    monkeypatch.setattr(bounded_process.os, "killpg", refuse)
    results = _verify([sys.executable, "-c", "pass"], timeout=WATCHDOG_SECONDS)["test_results"]
    assert results["passed"] is True and results["returncode"] == 0


def test_unreapable_leader_does_not_block_the_node(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    real_wait, stuck = subprocess.Popen.wait, []

    def wait(self: subprocess.Popen, timeout: float | None = None) -> int:
        if timeout == bounded_process.REAP_TIMEOUT_SECONDS and not stuck:  # simulate a D-state leader
            stuck.append(self)
            raise subprocess.TimeoutExpired(self.args, timeout)
        return real_wait(self, timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", wait)
    results = _verify([sys.executable, "-c", SLEEPER])["test_results"]
    assert results["timed_out"] is True and results["cleanup_returncode"] is None
    assert results["returncode"] is None and "not reaped" in caplog.text
    real_wait(stuck[0], timeout=SLACK)  # reap it here so no zombie outlives the test
