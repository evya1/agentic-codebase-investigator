"""Regression tests for import cycles between ``codebase_investigator.providers`` and ``codebase_investigator.shared``.

Each package is imported first in a fresh interpreter, because a cycle only
shows up when the package that closes it is the first one loaded. Inside a
single pytest process, earlier imports hide the failure.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SRC_ROOT = Path(__file__).resolve().parents[2] / "src"


@pytest.mark.parametrize(
    "module",
    ["codebase_investigator.providers", "codebase_investigator.phase7"],
)
def test_package_imports_cleanly_in_fresh_interpreter(module: str) -> None:
    """Importing a package first must not hit a partially initialized module."""
    completed = subprocess.run(
        [sys.executable, "-c", f"import {module}"],
        capture_output=True,
        text=True,
        check=False,
        env={"PYTHONPATH": str(SRC_ROOT), "PATH": ""},
    )
    assert completed.returncode == 0, completed.stderr
