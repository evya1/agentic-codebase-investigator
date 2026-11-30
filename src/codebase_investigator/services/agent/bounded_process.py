"""Bounded subprocess execution with process-group cleanup.

``run_bounded`` runs an argv command (no shell, stdin closed) under a wall-clock
limit. Output goes to anonymous temporary files read after the command was
stopped and reaped, so descendants holding the output handles cannot block it.

POSIX (implemented and tested on Linux): the command gets its own session and
process group. On timeout: SIGTERM to the group, ``TERMINATION_GRACE_SECONDS``
for the leader, SIGKILL to the group (also when the leader already exited, so
lingering members die), then reap. A normal exit gets the same SIGKILL sweep.
Processes that leave the group (``setsid``, ``setpgid``) are out of reach. With
``os.waitid`` (Linux) the leader stays unreaped until after the SIGKILL, keeping
its group ID reserved; elsewhere it is reaped while polling.

Other platforms: only the direct process is terminated and killed; process-tree
cleanup is neither implemented nor tested there.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from typing import IO

logger = logging.getLogger(__name__)

IS_POSIX = os.name == "posix"
# ``os.waitid`` with WNOWAIT reports an exit without reaping; absent on macOS and Windows.
HAS_WAITID = hasattr(os, "waitid")

# Internal cleanup bounds, not user settings: they only limit how long stopping a
# timed-out command may run past the configured limit. Two seconds lets tools
# such as pytest and uv run SIGTERM handlers and flush output before SIGKILL.
TERMINATION_GRACE_SECONDS = 2.0
# Reaping after SIGKILL is normally immediate; this bound covers a leader stuck
# in uninterruptible kernel sleep so the caller still returns.
REAP_TIMEOUT_SECONDS = 5.0
# Exit polling backs off from fast (quick commands) to a ceiling (few wake-ups).
_FIRST_POLL_SECONDS = 0.001
_MAX_POLL_SECONDS = 0.05


@dataclass(frozen=True)
class BoundedRun:
    """Outcome of one bounded command run.

    Attributes:
        returncode: The command's own exit status; ``None`` when it timed out.
        stdout: Captured standard output (UTF-8, undecodable bytes replaced).
        stderr: Captured standard error, decoded the same way.
        timed_out: Whether the limit expired before the command exited.
        cleanup_returncode: Status seen when reaping a timed-out command (e.g.
            ``-15``); ``None`` after a normal exit or if reaping timed out.
    """

    returncode: int | None
    stdout: str
    stderr: str
    timed_out: bool
    cleanup_returncode: int | None


def run_bounded(command: list[str], cwd: str | os.PathLike[str], timeout_seconds: float) -> BoundedRun:
    """Run ``command`` in ``cwd``; stop it and its process group after ``timeout_seconds``.

    Args:
        command: Executable and arguments; executed directly, without a shell.
        cwd: Working directory for the command.
        timeout_seconds: Positive wall-clock limit (validated by the caller).

    Raises:
        ValueError: If ``command`` is empty or contains an embedded NUL byte.
        OSError: If the command cannot start (missing executable, missing or
            invalid ``cwd``, permission denied, temporary files unavailable).
    """
    if not command:
        raise ValueError("verification command is empty")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
            start_new_session=IS_POSIX,
        )
        try:
            exited = _wait_for_exit(process, timeout_seconds)
        except BaseException:  # e.g. KeyboardInterrupt: the detached group would outlive us
            _stop(process, exited=False)
            raise
        status = _stop(process, exited)
        return BoundedRun(
            returncode=status if exited else None, stdout=_read(out), stderr=_read(err),
            timed_out=not exited, cleanup_returncode=None if exited else status,
        )


def _wait_for_exit(process: subprocess.Popen[bytes], seconds: float) -> bool:
    """Poll until the leader exits or ``seconds`` pass; return whether it exited."""
    deadline = time.monotonic() + seconds
    delay = _FIRST_POLL_SECONDS
    while not _leader_exited(process):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(delay, remaining))
        delay = min(delay * 2, _MAX_POLL_SECONDS)
    return True


def _leader_exited(process: subprocess.Popen[bytes]) -> bool:
    """Whether the leader exited; left unreaped where possible so its group ID stays reserved."""
    if not HAS_WAITID:
        return process.poll() is not None
    try:
        return os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    except ChildProcessError:  # already reaped elsewhere, e.g. SIGCHLD set to SIG_IGN
        return True


def _stop(process: subprocess.Popen[bytes], exited: bool) -> int | None:
    """Stop what is left of the command, reap the leader and return its status."""
    if not exited:
        _signal(process, force=False)
        _wait_for_exit(process, TERMINATION_GRACE_SECONDS)
    _signal(process, force=True)
    try:
        return process.wait(timeout=REAP_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        logger.warning("Process %d not reaped within %.1f s", process.pid, REAP_TIMEOUT_SECONDS)
        return None


def _signal(process: subprocess.Popen[bytes], force: bool) -> None:
    """SIGTERM (SIGKILL if ``force``) the command's process group; off POSIX only the process."""
    if not IS_POSIX:
        (process.kill if force else process.terminate)()
        return
    try:
        os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
    except (ProcessLookupError, PermissionError) as exc:  # group gone, or only zombies left
        logger.debug("Process group %d not signalled: %s", process.pid, exc)


def _read(capture: IO[bytes]) -> str:
    """Return everything written to ``capture`` as text (UTF-8, errors replaced)."""
    capture.seek(0)
    return capture.read().decode("utf-8", errors="replace")
