"""Build deterministic citation coverage rows from validated analysis outputs."""

from dataclasses import dataclass

from game_market_intel.analysis.competitors import (
    build_competitor_comparison_matrix,
)
from game_market_intel.models import (
    CompetitorSummary,
    ExecutiveSnapshot,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
    RecommendationCandidate,
)


@dataclass(frozen=True, slots=True)
class EvidenceCitationAuditRow:
    """A display-ready mapping from one analysis output to resolved evidence."""

    analysis_output: str
    item: str
    evidence_scope: str
    evidence_ids: tuple[str, ...]

    def as_display_record(self) -> dict[str, str]:
        return {
            "Analysis output": self.analysis_output,
            "Item": self.item,
            "Evidence scope": self.evidence_scope,
            "Resolved evidence IDs": ", ".join(self.evidence_ids),
        }


def _evidence_scope(evidence_ids: tuple[str, ...]) -> str:
    has_competitor = any(evidence_id.startswith("cmp-") for evidence_id in evidence_ids)
    has_feedback = any(evidence_id.startswith("fb-") for evidence_id in evidence_ids)
    if has_competitor and has_feedback:
        return "competitor + player-feedback evidence"
    if has_competitor:
        return "competitor evidence"
    if has_feedback:
        return "player-feedback evidence"
    return "unknown evidence"


def build_evidence_citation_audit(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...] = (),
    executive_snapshot: ExecutiveSnapshot | None = None,
) -> tuple[EvidenceCitationAuditRow, ...]:
    """Return a stable coverage map from validated outputs to evidence IDs."""

    rows: list[EvidenceCitationAuditRow] = []

    for matrix_row in build_competitor_comparison_matrix(project):
        evidence_ids = (matrix_row.evidence_id,)
        rows.append(
            EvidenceCitationAuditRow(
                analysis_output="Competitor matrix row",
                item=matrix_row.name,
                evidence_scope=_evidence_scope(evidence_ids),
                evidence_ids=evidence_ids,
            )
        )

    for index, claim in enumerate(summary.claims, start=1):
        rows.append(
            EvidenceCitationAuditRow(
                analysis_output="Competitor summary claim",
                item=f"Claim {index}: {claim.text}",
                evidence_scope=_evidence_scope(claim.evidence_ids),
                evidence_ids=claim.evidence_ids,
            )
        )

    for theme in themes:
        rows.append(
            EvidenceCitationAuditRow(
                analysis_output="Player-feedback theme",
                item=theme.title,
                evidence_scope=_evidence_scope(theme.evidence_ids),
                evidence_ids=theme.evidence_ids,
            )
        )

    for finding in opportunities_and_risks:
        rows.append(
            EvidenceCitationAuditRow(
                analysis_output=f"{finding.kind.capitalize()} finding",
                item=finding.title,
                evidence_scope=_evidence_scope(finding.evidence_ids),
                evidence_ids=finding.evidence_ids,
            )
        )

    for candidate in recommendation_candidates:
        rows.append(
            EvidenceCitationAuditRow(
                analysis_output="Recommendation candidate",
                item=candidate.title,
                evidence_scope=_evidence_scope(candidate.supporting_evidence_ids),
                evidence_ids=candidate.supporting_evidence_ids,
            )
        )

    if executive_snapshot is not None:
        item_labels = {
            "opportunity_signal": "Primary opportunity signal",
            "risk_signal": "Primary risk signal",
            "recommendation_candidate_signal": "Candidate follow-up signal",
        }
        for item in executive_snapshot.items:
            rows.append(
                EvidenceCitationAuditRow(
                    analysis_output="Executive snapshot",
                    item=f"{item_labels[item.item_type]}: {item.label}",
                    evidence_scope=_evidence_scope(item.evidence_ids),
                    evidence_ids=item.evidence_ids,
                )
            )

    return tuple(rows)
