"""Deterministic analysis and export assembly."""

from game_market_intel.analysis.competitors import (
    CompetitorComparisonMatrixRow,
    build_competitor_comparison_matrix,
)
from game_market_intel.analysis.export import render_json_export
from game_market_intel.analysis.feedback import analyze_player_feedback
from game_market_intel.analysis.opportunities import (
    OPPORTUNITY_RISK_ANALYZER_VERSION,
    analyze_opportunities_and_risks,
)
from game_market_intel.analysis.report import render_markdown_report

__all__ = [
    "CompetitorComparisonMatrixRow",
    "OPPORTUNITY_RISK_ANALYZER_VERSION",
    "analyze_opportunities_and_risks",
    "analyze_player_feedback",
    "build_competitor_comparison_matrix",
    "render_json_export",
    "render_markdown_report",
]
