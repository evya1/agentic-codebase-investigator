"""Execution limits for the agent workflow: the verification timeout.

The verify node runs a configurable command (by default ``uv run pytest -q``)
inside the target. Without a bound, a hanging test suite would hang the whole
investigation. ``agent.verification_timeout_seconds`` in ``config/setup.json``
sets the bound; this module holds the single code-level fallback used when a
legacy config or a direct constructor call does not supply one, plus the one
validator every construction path uses.

Implementation: verification-timeout hardening (PRD NFR-12).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

# Fallback for configs written before the key existed and for direct
# constructor calls. Five minutes covers ``uv run`` environment setup plus a
# small-to-medium test suite; ``config/setup.json`` carries the same value.
DEFAULT_VERIFICATION_TIMEOUT_SECONDS = 300.0

# Upper bound: a larger value would effectively disable the limit (and very
# large floats overflow the OS wait primitives), so it is rejected.
MAX_VERIFICATION_TIMEOUT_SECONDS = 86_400.0

CONFIG_KEY = "agent.verification_timeout_seconds"


def validate_timeout_seconds(value: object, name: str = CONFIG_KEY) -> float:
    """Return ``value`` as a positive, finite number of seconds.

    Args:
        value: Candidate timeout. Only ``int`` and ``float`` are accepted;
            ``bool`` is rejected even though it subclasses ``int``.
        name: Setting name used in the error message.

    Returns:
        The timeout as a float, ``0 < seconds <= MAX_VERIFICATION_TIMEOUT_SECONDS``.

    Raises:
        ValueError: For any other value, including zero, negatives, NaN,
            infinity, booleans, strings, ``None`` and values above the maximum.
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{name} must be a number of seconds, got {value!r}")
    try:
        seconds = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is too large: {value!r}") from exc
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError(f"{name} must be positive and finite, got {value!r}")
    if seconds > MAX_VERIFICATION_TIMEOUT_SECONDS:
        raise ValueError(
            f"{name} must be at most {MAX_VERIFICATION_TIMEOUT_SECONDS:g} seconds, got {value!r}"
        )
    return seconds


def verification_timeout_from_config(agent_config: Mapping[str, Any]) -> float:
    """Read and validate ``verification_timeout_seconds`` from the ``agent`` config section.

    A config written before the key existed gets
    :data:`DEFAULT_VERIFICATION_TIMEOUT_SECONDS`; a present but invalid value
    (including ``null``) raises ``ValueError`` naming the key.
    """
    value = agent_config.get("verification_timeout_seconds", DEFAULT_VERIFICATION_TIMEOUT_SECONDS)
    return validate_timeout_seconds(value, CONFIG_KEY)
