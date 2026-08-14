"""Deterministic analysis and export assembly."""

from game_market_intel.analysis.competitors import (
    CompetitorComparisonMatrixRow,
    build_competitor_comparison_matrix,
)
from game_market_intel.analysis.evidence_audit import (
    EvidenceCitationAuditRow,
    build_evidence_citation_audit,
)
from game_market_intel.analysis.executive_snapshot import (
    EXECUTIVE_SNAPSHOT_ANALYZER_VERSION,
    build_executive_snapshot,
)
from game_market_intel.analysis.export import render_json_export
from game_market_intel.analysis.feedback import (
    FEEDBACK_ANALYZER_VERSION,
    analyze_player_feedback,
)
from game_market_intel.analysis.opportunities import (
    OPPORTUNITY_RISK_ANALYZER_VERSION,
    analyze_opportunities_and_risks,
)
from game_market_intel.analysis.recommendations import (
    RECOMMENDATION_CANDIDATE_ANALYZER_VERSION,
    analyze_recommendation_candidates,
)
from game_market_intel.analysis.report import render_markdown_report
from game_market_intel.analysis.source_register import build_source_register

__all__ = [
    "CompetitorComparisonMatrixRow",
    "EvidenceCitationAuditRow",
    "FEEDBACK_ANALYZER_VERSION",
    "EXECUTIVE_SNAPSHOT_ANALYZER_VERSION",
    "OPPORTUNITY_RISK_ANALYZER_VERSION",
    "RECOMMENDATION_CANDIDATE_ANALYZER_VERSION",
    "analyze_opportunities_and_risks",
    "analyze_player_feedback",
    "analyze_recommendation_candidates",
    "build_competitor_comparison_matrix",
    "build_evidence_citation_audit",
    "build_executive_snapshot",
    "build_source_register",
    "render_json_export",
    "render_markdown_report",
]
