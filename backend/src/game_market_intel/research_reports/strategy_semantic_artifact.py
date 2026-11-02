"""Versioned saved boundary for independently reviewed semantic units.

The existing v3 boundary remains A/B-only. C v4 construction is inactive until
runtime ownership, saved-reader dispatch and catalog adoption are integrated.
Legacy saved v1/v2 documents and their readers remain unchanged.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    Key,
    StrategyBundle,
    fingerprint,
)
from game_market_intel.research_reports.strategy_figures import StrategyFigure, figures
from game_market_intel.research_reports.strategy_history_figures import (
    HistoryFigure,
    history_figure,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.research_reports.strategy_semantic_units import (
    BoundFinding,
    PreparedReview,
    PreparedSynthesis,
    validate_prepared,
)
from game_market_intel.sources.itad_projection import Closed


def semantic_input(
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle, *, now: datetime
) -> dict[str, object]:
    """One permission-closed catalog; no free model-proposed numeric values."""
    catalog = build_numeric_catalog(bundle, now=now)
    # Pure input reconstruction also runs during saved-proof validation. The
    # execution owner must independently fence current authority before dispatch.
    visible = (
        bundle.model_input(now=now, check=lambda: None)
        if isinstance(bundle, NewsStrategyBundle)
        else bundle.model_input()
    )
    return {
        **visible,
        "wording_protocol": "semantic-numeric-wording-v1",
        "numeric_catalog": {
            "version": catalog.version,
            "facts": [
                {
                    **fact.model_dump(mode="json"),
                    "reference": fact.reference,
                    "marker": fact.marker,
                }
                for fact in catalog.facts
            ],
            "subject_names": [
                {**name.model_dump(mode="json"), "marker": name.marker}
                for name in catalog.subject_names
            ],
        },
    }


def review_draft(synthesis: PreparedSynthesis) -> dict[str, object]:
    """Review readable, validated wording without repeating per-field proofs."""
    data = synthesis.model_dump(mode="json")
    data.pop("provider_output_sha256")
    # Invalid content is never forwarded; reviewers see only omitted identities.
    data["excluded"] = [row.unit_id for row in synthesis.excluded]
    for row in data["findings"]:
        for name in (
            "text",
            "rationale",
            "limitations",
            "condition",
            "validation_metric",
            "stop_condition",
        ):
            if (word := row[name]) is not None:
                row[name] = {key: word[key] for key in ("en", "zh_cn", "zh_tw")}
    return data


class SemanticRoleReceipt(Closed):
    role: Literal["strategy_synthesizer", "evidence_reviewer"]
    version: Literal["strategy-agents-v2"] = "strategy-agents-v2"
    input_sha256: Hash
    provider_output_sha256: Hash
    prepared_output_sha256: Hash
    evidence_ids: tuple[Key, ...] = Field(max_length=192)
    status: Literal["completed"] = "completed"


class SemanticArtifact(Closed):
    schema_version: Literal[
        "strategic_research_v3",
        "strategic_research_v4",
        "strategic_research_v5",
        "strategic_research_v6",
    ] = "strategic_research_v3"
    analysis_id: Key
    generated_at: datetime
    bundle: StrategyBundle | CompetitionBundle | NewsStrategyBundle
    synthesis: PreparedSynthesis
    review: PreparedReview
    roles: tuple[SemanticRoleReceipt, SemanticRoleReceipt]
    _utc = field_validator("generated_at")(utc)

    @model_validator(mode="after")
    def validated_support(self) -> Self:
        if (
            isinstance(self.bundle, NewsStrategyBundle)
            and self.bundle.news_view.mixed
            and self.bundle.commercial is None
        ):
            raise ValueError(
                "Mixed events require independently saved commercial custody."
            )
        expected = (
            "strategic_research_v6"
            if isinstance(self.bundle, NewsStrategyBundle)
            and self.bundle.news_view.mixed
            else "strategic_research_v5"
            if isinstance(self.bundle, NewsStrategyBundle)
            and self.bundle.commercial is not None
            else "strategic_research_v4"
            if isinstance(self.bundle, NewsStrategyBundle)
            else "strategic_research_v3"
        )
        if self.schema_version != expected:
            raise ValueError("Evidence requires its exact versioned artifact.")
        validate_prepared(
            self.synthesis, self.review, self.bundle, now=self.generated_at
        )
        if not self.synthesis.findings:
            raise ValueError("No validated synthesis supports an independent review.")
        visible = semantic_input(self.bundle, now=self.generated_at)
        expected_inputs = (
            fingerprint(visible),
            fingerprint({**visible, "draft": review_draft(self.synthesis)}),
        )
        eligible = tuple(
            row.evidence_id for row in self.bundle.evidence if row.model_allowed
        )
        if (
            tuple(row.role for row in self.roles)
            != ("strategy_synthesizer", "evidence_reviewer")
            or tuple(row.input_sha256 for row in self.roles) != expected_inputs
            or tuple(row.provider_output_sha256 for row in self.roles)
            != (
                self.synthesis.provider_output_sha256,
                self.review.provider_output_sha256,
            )
            or tuple(row.prepared_output_sha256 for row in self.roles)
            != (
                fingerprint(self.synthesis.model_dump(mode="json")),
                fingerprint(self.review.model_dump(mode="json")),
            )
            or any(row.evidence_ids != eligible for row in self.roles)
        ):
            raise ValueError("Semantic role inputs, outputs or evidence differ.")
        return self

    @property
    def accepted(self) -> tuple[BoundFinding, ...]:
        accepted_ids = {row.finding_id for row in self.review.decisions}
        return tuple(
            row for row in self.synthesis.findings if row.finding_id in accepted_ids
        )

    @property
    def executive(self) -> tuple[BoundFinding, ...]:
        return tuple(
            row
            for row in self.accepted
            if row.finding_id in self.review.executive_finding_ids
        )

    @property
    def partial(self) -> bool:
        return self.review.partial


def semantic_histories(artifact: SemanticArtifact) -> tuple[HistoryFigure, ...]:
    bundle = artifact.bundle
    if isinstance(bundle, NewsStrategyBundle):
        bundle = bundle.base
    if not isinstance(bundle, CompetitionBundle):
        return ()
    return tuple(
        figure
        for row in bundle.histories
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


class SavedSemanticResearch(Closed):
    schema_version: Literal[
        "saved_strategic_research_v3",
        "saved_strategic_research_v4",
        "saved_strategic_research_v5",
        "saved_strategic_research_v6",
    ] = "saved_strategic_research_v3"
    artifact: SemanticArtifact
    figures: tuple[StrategyFigure, ...] = Field(max_length=2)
    history_figures: tuple[HistoryFigure, ...] = Field(max_length=6)
    language_version: Literal[
        "strategy-presentation-v3",
        "strategy-presentation-v4",
        "strategy-presentation-v5",
        "strategy-presentation-v6",
    ] = "strategy-presentation-v3"
    analysis_sha256: Hash

    @model_validator(mode="after")
    def deterministic(self) -> Self:
        versions = {
            "strategic_research_v3": (
                "saved_strategic_research_v3",
                "strategy-presentation-v3",
            ),
            "strategic_research_v4": (
                "saved_strategic_research_v4",
                "strategy-presentation-v4",
            ),
            "strategic_research_v5": (
                "saved_strategic_research_v5",
                "strategy-presentation-v5",
            ),
            "strategic_research_v6": (
                "saved_strategic_research_v6",
                "strategy-presentation-v6",
            ),
        }
        if (self.schema_version, self.language_version) != versions[
            self.artifact.schema_version
        ]:
            raise ValueError(
                "Saved semantic versions differ from their evidence graph."
            )
        if (
            self.figures != figures(self.artifact.bundle)
            or self.history_figures != semantic_histories(self.artifact)
            or self.analysis_sha256
            != fingerprint(self.artifact.model_dump(mode="json"))
        ):
            raise ValueError("Saved semantic analysis or figure fingerprint mismatch.")
        return self

    def require_readable(self, now: datetime) -> None:
        """Execution expiry never renews or replaces retained-source custody."""
        utc(now)
        if now < self.artifact.generated_at:
            raise ValueError("Saved semantic analysis is in the future.")
        if isinstance(self.artifact.bundle, (CompetitionBundle, NewsStrategyBundle)):
            self.artifact.bundle.require_retained(now)
