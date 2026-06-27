"""Deterministic competitor comparison helpers."""

from dataclasses import dataclass

from game_market_intel.models import NormalizedProject


@dataclass(frozen=True, slots=True)
class CompetitorComparisonMatrixRow:
    """A display-ready row derived from one normalized competitor record."""

    name: str
    genre: str
    platforms: tuple[str, ...]
    positioning: str
    differentiators: tuple[str, ...]
    evidence_id: str

    def as_display_record(self) -> dict[str, str]:
        return {
            "Competitor": self.name,
            "Genre": self.genre,
            "Platforms": ", ".join(self.platforms),
            "Positioning": self.positioning,
            "Differentiators": ", ".join(self.differentiators),
            "Evidence ID": self.evidence_id,
        }


def build_competitor_comparison_matrix(
    project: NormalizedProject,
) -> tuple[CompetitorComparisonMatrixRow, ...]:
    """Return stable matrix rows from the project's normalized competitors."""

    return tuple(
        CompetitorComparisonMatrixRow(
            name=competitor.name,
            genre=competitor.genre,
            platforms=competitor.platforms,
            positioning=competitor.positioning,
            differentiators=competitor.differentiators,
            evidence_id=competitor.evidence_id,
        )
        for competitor in project.competitors
    )
