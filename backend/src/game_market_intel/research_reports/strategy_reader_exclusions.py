"""Saved exclusion metadata for readers, without rejected provider wording.

The caller validates the immutable artifact and read permissions first. These
notes describe omissions; they are never findings, evidence or success credits.
"""

from __future__ import annotations

from typing import Literal

from game_market_intel.research_reports.joint_contract import JointSectionId
from game_market_intel.research_reports.strategy_contract import Key
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SemanticArtifact,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    ExclusionReason,
)
from game_market_intel.sources.itad_projection import Closed

type ReaderExclusionReason = ExclusionReason | Literal["evidence_not_permitted"]


class ReaderExclusion(Closed):
    kind: Literal["finding", "summary", "review_notes"]
    unit_id: Key | None
    section: JointSectionId | None
    reason: ReaderExclusionReason


def reader_exclusions(
    artifact: SemanticArtifact, visible_findings: frozenset[str]
) -> tuple[ReaderExclusion, ...]:
    """Project only persisted reasons and known, validated chapter identities."""
    findings = {row.finding_id: row for row in artifact.synthesis.findings}
    accepted = {row.finding_id for row in artifact.accepted}
    if not visible_findings <= accepted:
        raise ValueError("Visible findings exceed independently accepted findings.")
    notes: list[ReaderExclusion] = []
    for row in artifact.synthesis.excluded:
        summary = row.reason == "summary_reference_invalid"
        notes.append(
            ReaderExclusion(
                kind="summary" if summary else "finding",
                unit_id=row.unit_id,
                # Invalid synthesis units retain no validated chapter.
                section="executive_summary" if summary else None,
                reason=row.reason,
            )
        )
    for row in artifact.review.excluded:
        finding = findings.get(row.unit_id) if row.unit_id is not None else None
        notes.append(
            ReaderExclusion(
                kind="review_notes" if row.unit_id is None else "finding",
                unit_id=row.unit_id,
                section=finding.section if finding is not None else None,
                reason=row.reason,
            )
        )
    notes.extend(
        ReaderExclusion(
            kind="finding",
            unit_id=row.finding_id,
            section=row.section,
            reason="evidence_not_permitted",
        )
        for row in artifact.accepted
        if row.finding_id not in visible_findings
    )
    return tuple(notes)
