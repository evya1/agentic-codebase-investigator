"""Outcome section of the Markdown bug report.

Renders the termination reason decided by the agent service, the existing
``verification_status`` evidence field and whether a patch was applied as
separate facts, so a passing check is never presented as a repaired bug and an
applied patch is never presented as verified.
"""

from __future__ import annotations

from codebase_investigator.shared.types_outcome import outcome_sentence, parse_reason
from codebase_investigator.shared.types_results import InvestigationResult


def outcome_section(investigation: InvestigationResult) -> list[str]:
    """Return the ``## Outcome`` Markdown lines for an investigation.

    Legacy results without a termination reason render as ``not_run``.
    """
    reason = parse_reason(investigation.termination_reason).value
    return [
        "## Outcome",
        "",
        f"- **Termination reason**: `{reason}`",
        f"- **Verification status**: `{investigation.verification_status}`",
        f"- **Patch applied by the agent**: {'yes' if investigation.fix_applied else 'no'}",
        f"- **Verify runs**: {investigation.iterations}",
        "",
        outcome_sentence(reason, investigation.fix_applied, investigation.termination_detail),
        "",
    ]
