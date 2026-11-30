"""Path policy: confine model-requested paths to the authorized target root.

The agent reads and patches files named by model output (suspect locations,
``FILE:`` sections). Those names are untrusted, so every such path goes
through :func:`confine` before any filesystem read or write.

Accepted form: a non-empty, **repository-relative** path. Surrounding
whitespace is stripped. ``~`` and ``$VARS`` are never expanded; they stay
literal names under the root. Every absolute path is rejected, even one that
points inside the root: graph ``source_file`` entries and the scripted demo
responses are relative, and a single accepted form keeps the rule auditable.

Containment is decided on canonical paths: the root is canonicalized once
(:func:`canonical_root`), the candidate is resolved with symlinks followed,
and ``Path.is_relative_to`` decides (never a string-prefix test, so a sibling
``project-backup`` is not inside ``project``). An in-root symlink whose
canonical target stays inside the root is allowed, and the canonical target
is what callers read or write. Existence is not required; callers check
``is_file()``. When containment cannot be established the request is denied
(fail closed). A new authorized root is never derived from model output.

Reason codes carried by :class:`PathPolicyError` (and ``PolicyViolation``):

| Code | Meaning |
|---|---|
| ``"empty"`` | The path is empty or whitespace only. |
| ``"absolute"`` | The path is absolute (all absolute paths are refused). |
| ``"traversal"`` | The path has a ``..`` component (refused before resolving). |
| ``"outside_root"`` | The canonical path escapes the root (for example via a symlink). |
| ``"unresolvable"`` | Resolution failed: symlink loop, NUL byte, other OS error. |

This confines the agent's own path-based reads and writes; it is not a
sandbox. A path swapped for a symlink between the check and the use (TOCTOU)
or a hard link to a file outside the root is not detected.
"""

from __future__ import annotations

from pathlib import Path, PurePath

from codebase_investigator.services.agent.state import PolicyViolation

REASON_EMPTY = "empty"
REASON_ABSOLUTE = "absolute"
REASON_TRAVERSAL = "traversal"
REASON_OUTSIDE_ROOT = "outside_root"
REASON_UNRESOLVABLE = "unresolvable"

_REASON_TEXT = {
    REASON_EMPTY: "the path is empty",
    REASON_ABSOLUTE: "absolute paths are not accepted; use a repository-relative path",
    REASON_TRAVERSAL: "'..' components are not accepted",
    REASON_OUTSIDE_ROOT: "the path resolves outside the target root",
    REASON_UNRESOLVABLE: "the path could not be resolved safely",
}

# Python 3.12 raises RuntimeError on symlink loops, later versions OSError;
# NUL bytes raise ValueError. All of them mean "containment unknown".
_RESOLUTION_ERRORS = (OSError, RuntimeError, ValueError)
# A strict resolve fails with these when the path (or a parent) simply does
# not exist; the lenient resolve then canonicalizes the existing prefix.
_MISSING_ERRORS = (FileNotFoundError, NotADirectoryError)


class PathPolicyError(Exception):
    """A model-requested path was refused by the path policy.

    Attributes:
        requested: The path exactly as it was requested (before stripping).
        reason: One of the reason codes listed in the module docstring.
        root: The authorized root the request was checked against.
    """

    def __init__(self, requested: str, reason: str, root: Path) -> None:
        """Store the denial details; the message never includes file contents."""
        self.requested = requested
        self.reason = reason
        self.root = root
        super().__init__(f"Path {requested!r} denied ({reason}): {_REASON_TEXT[reason]}")

    def violation(self, node: str) -> PolicyViolation:
        """Return the state record for this denial, attributed to ``node``."""
        return PolicyViolation(node=node, path=self.requested, reason=self.reason, message=str(self))


def canonical_root(root: Path | str) -> Path:
    """Return the canonical (absolute, symlink-free) form of an authorized root."""
    return Path(root).resolve()


def _canonical(path: Path) -> Path:
    """Resolve ``path`` following symlinks, tolerating a missing final part.

    Raises:
        OSError, RuntimeError, ValueError: When the path cannot be resolved,
            for example on a symlink loop or a NUL byte.
    """
    try:
        return path.resolve(strict=True)
    except _MISSING_ERRORS:
        return path.resolve(strict=False)


def confine(root: Path | str, requested: str) -> Path:
    """Return the canonical path for ``requested`` if it stays inside ``root``.

    Args:
        root: The caller-authorized root directory.
        requested: Untrusted repository-relative path, typically from model text.

    Returns:
        The canonical path inside the canonical root. It may not exist.

    Raises:
        PathPolicyError: When the path is empty, absolute, has a ``..``
            component, escapes the root, or cannot be resolved.
    """
    text = requested.strip()
    if not text:
        raise PathPolicyError(requested, REASON_EMPTY, Path(root))
    relative = PurePath(text)
    if relative.is_absolute():
        raise PathPolicyError(requested, REASON_ABSOLUTE, Path(root))
    if ".." in relative.parts:
        raise PathPolicyError(requested, REASON_TRAVERSAL, Path(root))
    try:
        base = canonical_root(root)
        resolved = _canonical(base / relative)
    except _RESOLUTION_ERRORS as exc:
        raise PathPolicyError(requested, REASON_UNRESOLVABLE, Path(root)) from exc
    if not resolved.is_relative_to(base):
        raise PathPolicyError(requested, REASON_OUTSIDE_ROOT, base)
    return resolved


def is_within(root: Path, candidate: Path) -> bool:
    """Return whether ``candidate``'s canonical path lies inside canonical ``root``.

    Used for recursive discovery, where entries come from the filesystem
    rather than from model text. Any resolution failure returns ``False``.
    """
    try:
        return _canonical(candidate).is_relative_to(canonical_root(root))
    except _RESOLUTION_ERRORS:
        return False
