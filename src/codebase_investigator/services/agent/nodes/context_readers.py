"""Bounded context readers for the knowledge-load node.

Two readers build prompt context from the filesystem:

* :func:`read_source_context` (naive mode) reads Python source under the
  authorized target root. A path that resolves outside the root is not read.
* :func:`read_path_context` (graph mode) reads the caller-selected graph file
  or vault directory. Those are authorized by the caller independently of the
  target, so they are not confined to it; a vault scan is confined to the
  canonical vault directory itself.

Both treat an empty string as "no context" (``Path("")`` would otherwise scan
the working directory) and treat a string that names no existing file or
directory as inline context, returned truncated. Recursive scans skip entries
whose canonical path escapes the scanned root (symlinked files, or files
reached through a symlinked directory), so such contents never reach a prompt.
"""

from __future__ import annotations

import logging
from pathlib import Path

from codebase_investigator.services.agent.path_policy import canonical_root, is_within

logger = logging.getLogger(__name__)

_KIND_FILE = "file"
_KIND_DIR = "dir"


def _path_kind(path: Path) -> str | None:
    """Return ``"file"``, ``"dir"`` or ``None`` when ``path`` names neither.

    An ``OSError`` (for example a name too long to be a path) means the text
    is inline context, not a filesystem location.
    """
    try:
        if path.is_file():
            return _KIND_FILE
        if path.is_dir():
            return _KIND_DIR
    except OSError:
        return None
    return None


def _collect(directory: Path, pattern: str, max_chars: int, root: Path, skip_hidden: bool) -> str:
    """Concatenate matching files under ``directory`` that stay inside ``root``.

    Args:
        directory: Directory to scan recursively.
        pattern: Glob pattern for the files to include (``*.py`` or ``*.md``).
        max_chars: Character budget; scanning stops once chunks reach it.
        root: Canonical root every included file must resolve inside.
        skip_hidden: Skip entries with a dot-prefixed component relative to
            ``directory`` (source scans only, as before).

    Returns:
        ``--- relative ---\\ncontent`` chunks joined by newlines, truncated.
    """
    parts: list[str] = []
    total = 0
    for entry in sorted(directory.rglob(pattern)):
        relative = entry.relative_to(directory)
        if skip_hidden and any(part.startswith(".") for part in relative.parts):
            continue
        if not is_within(root, entry):
            logger.warning("Context scan skipped %s: it resolves outside the scanned root", relative)
            continue
        if not entry.is_file():
            continue
        chunk = f"--- {relative} ---\n{entry.read_text(encoding='utf-8')}"
        parts.append(chunk)
        total += len(chunk)
        if total >= max_chars:
            break
    return "\n".join(parts)[:max_chars]


def read_source_context(path_text: str, max_chars: int, root: Path | str) -> str:
    """Read raw Python source context for naive mode, bounded by ``max_chars``.

    Args:
        path_text: A file or directory inside ``root``, or inline context text.
        max_chars: Maximum number of characters returned.
        root: The authorized target root; nothing outside it is read.

    Returns:
        The bounded context, or ``""`` for empty input or a path outside ``root``.
    """
    if not path_text.strip():
        return ""
    path = Path(path_text)
    kind = _path_kind(path)
    if kind is None:
        return path_text[:max_chars]
    base = canonical_root(root)
    if not is_within(base, path):
        logger.warning("Source context path was not read: it resolves outside the target root")
        return ""
    if kind == _KIND_FILE:
        return path.read_text(encoding="utf-8")[:max_chars]
    return _collect(path, "*.py", max_chars, base, skip_hidden=True)


def read_path_context(path_text: str, max_chars: int) -> str:
    """Read a graph file or a markdown vault directory, bounded by ``max_chars``.

    Args:
        path_text: Caller-selected graph file, vault directory, or inline text.
        max_chars: Maximum number of characters returned.

    Returns:
        The bounded context, or ``""`` for empty input. Vault notes whose
        canonical path escapes the vault directory are skipped.
    """
    if not path_text.strip():
        return ""
    path = Path(path_text)
    kind = _path_kind(path)
    if kind == _KIND_FILE:
        return path.read_text(encoding="utf-8")[:max_chars]
    if kind is None:
        return path_text[:max_chars]
    return _collect(path, "*.md", max_chars, canonical_root(path), skip_hidden=False)
