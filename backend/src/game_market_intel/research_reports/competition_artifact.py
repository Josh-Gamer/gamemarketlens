"""Retained competitive analysis and deterministically recomputed chart originals."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyFinding,
    StrategyReviewContent,
    StrategyRoleReceipt,
    StrategySynthesisContent,
    fingerprint,
)
from game_market_intel.research_reports.strategy_figures import StrategyFigure, figures
from game_market_intel.research_reports.strategy_history_figures import (
    HistoryFigure,
    history_figure,
)
from game_market_intel.research_reports.strategy_review_validation import (
    validate_review,
)
from game_market_intel.sources.itad_projection import Closed


class CompetitionArtifact(Closed):
    schema_version: Literal["strategic_research_v2"] = "strategic_research_v2"
    analysis_id: Key
    generated_at: datetime
    bundle: CompetitionBundle
    synthesis: StrategySynthesisContent
    review: StrategyReviewContent
    roles: tuple[StrategyRoleReceipt, StrategyRoleReceipt]
    _utc = field_validator("generated_at")(utc)

    @model_validator(mode="after")
    def validated_support(self) -> Self:
        self.bundle.require_retained(self.generated_at)
        validate_review(
            bundle=self.bundle,
            generated_at=self.generated_at,
            synthesis=self.synthesis,
            review=self.review,
            roles=self.roles,
        )
        return self

    @property
    def accepted(self) -> tuple[StrategyFinding, ...]:
        decisions = {row.finding_id: row for row in self.review.decisions}
        return tuple(
            row
            for row in self.synthesis.findings
            if decisions[row.finding_id].status != "reject"
        )

    @property
    def executive(self) -> tuple[StrategyFinding, ...]:
        return tuple(
            row
            for row in self.accepted
            if row.finding_id in self.synthesis.executive_finding_ids
        )


def histories(artifact: CompetitionArtifact) -> tuple[HistoryFigure, ...]:
    return tuple(
        figure
        for row in artifact.bundle.histories
        if (
            figure := history_figure(
                row.snapshot,
                subject_id=row.subject_id,
                evidence_id=row.evidence_id,
                now=artifact.generated_at,
            )
        )
        is not None
    )


class SavedCompetition(Closed):
    schema_version: Literal["saved_strategic_research_v2"] = (
        "saved_strategic_research_v2"
    )
    artifact: CompetitionArtifact
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    history_figures: tuple[HistoryFigure, ...] = Field(max_length=6)
    language_version: Literal["strategy-presentation-v2"] = "strategy-presentation-v2"
    analysis_sha256: Hash

    @model_validator(mode="after")
    def deterministic(self) -> Self:
        if (
            self.figures != figures(self.artifact.bundle)
            or self.history_figures != histories(self.artifact)
            or self.analysis_sha256
            != fingerprint(self.artifact.model_dump(mode="json"))
        ):
            raise ValueError(
                "Competitive analysis, dataset or figure fingerprint mismatch."
            )
        return self
