"""Build a schema-validated JSON export from explicit safe fields."""

import re
from datetime import datetime

from game_market_intel.analysis.evidence_audit import (
    EvidenceCitationAuditRow,
    build_evidence_citation_audit,
)
from game_market_intel.models import (
    AnalysisExport,
    CompetitorSummary,
    EvidenceAuditExportRow,
    ExecutiveSnapshot,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
    ProviderMetadata,
    RecommendationCandidate,
)

_EVIDENCE_ID_PATTERN = re.compile(r"^(cmp|fb)-[0-9a-f]{12}$")


def _validate_evidence_audit_rows(
    project: NormalizedProject,
    rows: tuple[EvidenceCitationAuditRow, ...],
) -> None:
    available = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    invalid = {
        evidence_id
        for row in rows
        for evidence_id in row.evidence_ids
        if _EVIDENCE_ID_PATTERN.fullmatch(evidence_id) is None
    }
    if invalid:
        raise ValueError(
            "Evidence audit contained invalid evidence IDs: "
            + ", ".join(sorted(invalid))
        )

    unknown = {
        evidence_id
        for row in rows
        for evidence_id in row.evidence_ids
        if evidence_id not in available
    }
    if unknown:
        raise ValueError(
            "Evidence audit contained unknown evidence IDs: "
            + ", ".join(sorted(unknown))
        )


def _build_evidence_audit_export_rows(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...],
    executive_snapshot: ExecutiveSnapshot,
) -> tuple[EvidenceAuditExportRow, ...]:
    rows = build_evidence_citation_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )
    _validate_evidence_audit_rows(project, rows)
    return tuple(
        EvidenceAuditExportRow(
            analysis_output=row.analysis_output,
            item=row.item,
            evidence_scope=row.evidence_scope,
            resolved_evidence_ids=row.evidence_ids,
        )
        for row in rows
    )


def render_json_export(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...],
    executive_snapshot: ExecutiveSnapshot,
    generated_at: datetime,
    markdown: str,
) -> str:
    """Serialize the validated Phase 2L contract without reading environment."""

    evidence_audit = _build_evidence_audit_export_rows(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )

    export = AnalysisExport(
        normalized_inputs=project,
        competitor_summary=summary,
        player_feedback_themes=themes,
        opportunities_and_risks=opportunities_and_risks,
        recommendation_candidates=recommendation_candidates,
        executive_snapshot=executive_snapshot,
        evidence_audit=evidence_audit,
        provider_metadata=ProviderMetadata(
            provider=summary.provider,
            model=summary.model,
            prompt_version=summary.prompt_version,
            mode="offline" if summary.provider == "mock" else "online",
        ),
        generated_at=generated_at,
        markdown=markdown,
    )
    return export.model_dump_json(indent=2)
