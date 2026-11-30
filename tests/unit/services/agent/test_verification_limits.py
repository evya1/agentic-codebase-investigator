"""Tests for the verification-timeout validator and its shared default."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from codebase_investigator.services.agent.deps import NodeDeps
from codebase_investigator.services.agent.limits import (
    DEFAULT_VERIFICATION_TIMEOUT_SECONDS,
    MAX_VERIFICATION_TIMEOUT_SECONDS,
    validate_timeout_seconds,
)


@pytest.mark.parametrize("value", [0.05, 1, 30.5, MAX_VERIFICATION_TIMEOUT_SECONDS])
def test_accepts_positive_finite_numbers(value: float) -> None:
    assert validate_timeout_seconds(value) == float(value)


@pytest.mark.parametrize(
    "value",
    [0, 0.0, -1, -0.5, math.nan, math.inf, -math.inf, True, False, None, "30", [30],
     MAX_VERIFICATION_TIMEOUT_SECONDS + 1, 10**400],
)
def test_rejects_values_that_would_disable_or_break_the_limit(value: object) -> None:
    with pytest.raises(ValueError, match="verification_timeout_seconds"):
        validate_timeout_seconds(value)


def test_error_names_the_setting() -> None:
    with pytest.raises(ValueError, match="custom.key"):
        validate_timeout_seconds(-1, name="custom.key")


def test_default_is_finite_and_valid() -> None:
    assert validate_timeout_seconds(DEFAULT_VERIFICATION_TIMEOUT_SECONDS) > 0
    assert NodeDeps().verification_timeout_seconds == DEFAULT_VERIFICATION_TIMEOUT_SECONDS


def test_shipped_config_matches_code_default() -> None:
    config = json.loads(Path("config/setup.json").read_text(encoding="utf-8"))
    configured = config["agent"]["verification_timeout_seconds"]
    assert validate_timeout_seconds(configured) == DEFAULT_VERIFICATION_TIMEOUT_SECONDS
