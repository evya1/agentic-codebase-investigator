"""Termination outcomes of an investigation run.

Three different things are kept apart on purpose:

1. The outcome of one verification subprocess (``test_results``: ``passed``,
   ``timed_out``, ``error_kind`` …), recorded by the verify node.
2. Why the workflow stopped: ``InvestigationResult.termination_reason``, one
   of :class:`TerminationReason`. Reaching the end of the graph is not success.
3. The existing evidence status ``InvestigationResult.verification_status``
   (``unverified``/``verified``/``rejected``/``blocked``), derived from (2)
   through :data:`VERIFICATION_STATUS_BY_REASON` so every consumer agrees.

The single resolver that turns workflow state into a reason lives in
``services/agent/outcome.py``; this module holds the shared vocabulary and the
plain-language sentence used by the CLI summary and the Markdown report.
"""

from __future__ import annotations

from enum import StrEnum


class TerminationReason(StrEnum):
    """Why an investigation workflow stopped.

    Members:
        NOT_RUN: The workflow did not run verification (also the default for
            new objects, legacy records and results from other services).
        VERIFIED: A verification command actually completed successfully.
        EXHAUSTED: Verification failed and the attempt budget was consumed.
        TIMEOUT: Verification exceeded its time limit and was stopped.
        BLOCKED: A model-requested path was denied by the path policy.
        ERROR: An expected execution or setup failure (for example, the
            verify command could not be launched) prevented completion.
    """

    NOT_RUN = "not_run"
    VERIFIED = "verified"
    EXHAUSTED = "exhausted"
    TIMEOUT = "timeout"
    BLOCKED = "blocked"
    ERROR = "error"


# Maps a termination reason onto the pre-existing evidence status vocabulary.
# Timeout and error reach no verdict, so they stay "unverified" rather than
# being reported as a generic rejection.
VERIFICATION_STATUS_BY_REASON: dict[TerminationReason, str] = {
    TerminationReason.NOT_RUN: "unverified",
    TerminationReason.VERIFIED: "verified",
    TerminationReason.EXHAUSTED: "rejected",
    TerminationReason.TIMEOUT: "unverified",
    TerminationReason.BLOCKED: "blocked",
    TerminationReason.ERROR: "unverified",
}


def parse_reason(value: object) -> TerminationReason:
    """Return the reason named by ``value``; anything unknown is ``NOT_RUN``.

    Legacy artifacts and mocks carry no reason or an unexpected value; they
    must never be read as success.
    """
    try:
        return TerminationReason(str(value))
    except ValueError:
        return TerminationReason.NOT_RUN


def outcome_sentence(reason: object, fix_applied: bool, detail: str = "") -> str:
    """Describe an outcome in one sentence, keeping "tests passed" and "patched" apart.

    Args:
        reason: A :class:`TerminationReason` or its string value.
        fix_applied: Whether the agent applied a patch during the run.
        detail: Optional diagnostic appended after the sentence.

    Returns:
        A plain-language sentence suitable for the CLI and the report.
    """
    parsed = parse_reason(reason)
    patch = "the agent applied a patch" if fix_applied else "the agent applied no patch"
    sentences = {
        TerminationReason.VERIFIED: (
            "Verification passed after the agent applied a patch."
            if fix_applied
            else "Verification passed, but the agent applied no patch, so this run "
            "does not show that the agent repaired the bug."
        ),
        TerminationReason.EXHAUSTED: f"Verification kept failing until the attempt budget ran out; {patch}.",
        TerminationReason.TIMEOUT: f"Verification exceeded its time limit and was stopped; {patch}.",
        TerminationReason.BLOCKED: f"A model-requested file path was denied by the path policy; {patch}.",
        TerminationReason.ERROR: f"Verification could not complete because of an execution error; {patch}.",
        TerminationReason.NOT_RUN: f"Verification did not run; {patch}.",
    }
    sentence = sentences[parsed]
    return f"{sentence} {detail}".strip() if detail else sentence
