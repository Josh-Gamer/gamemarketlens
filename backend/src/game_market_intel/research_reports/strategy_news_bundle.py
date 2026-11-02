"""Versioned C evidence composition for the subsequent strategic model roles.

This is an inactive data boundary, not a worker route or dispatch permission.
Original/B bytes and the independently saved C outcome remain separately sealed.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    CompetitionScope,
)
from game_market_intel.research_reports.event_evidence import (
    RetainedEventExcerpt,
    event_subject,
)
from game_market_intel.research_reports.gamalytic_semantic_material import (
    GamalyticSemanticMaterial,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import publishable_events
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_event_view import (
    SavedEventResult,
    SavedEventView,
)
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    StrategyBundle,
    StrategyEvidence,
    StrategyMetric,
    StrategyScope,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot


class NewsStrategyBundle(Closed):
    schema_version: Literal[
        "strategy_evidence_v4", "strategy_evidence_v5", "strategy_evidence_v8"
    ] = "strategy_evidence_v4"
    base: StrategyBundle | CompetitionBundle
    news: SavedEventResult
    commercial: CommercialStrategySources | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def exact_graph(self) -> Self:
        if self.news_view.mixed != (self.schema_version == "strategy_evidence_v8") or (
            not self.news_view.mixed
            and (self.commercial is not None)
            != (self.schema_version == "strategy_evidence_v5")
        ):
            raise ValueError(
                "Commercial sources require their versioned evidence graph."
            )
        if self.commercial is not None:
            self.commercial.require_graph(self.base, self.news)
        original = (
            self.base.base if isinstance(self.base, CompetitionBundle) else self.base
        )
        target = original.scope.subjects[0]
        subjects = {row.subject_id for row in self.base.scope.subjects}
        plan = self.news_view.binding.plan
        original_receipt = self.news_view.binding.original
        if (
            target.subject_id != "subject-0"
            or target.original_report_id != original_receipt.report_id
            or target.original_sha256 != original_receipt.content_sha256
            or self.base.scope.as_of > self.news.completed_at
            or (
                plan is not None
                and (
                    plan.cost.synthetic != self.base.synthetic
                    or any(
                        row.request.subject_id not in subjects for row in plan.sources
                    )
                )
            )
            or any(event_subject(row) not in subjects for row in self.records)
        ):
            raise ValueError(
                "News strategy input differs from its original or subjects."
            )
        evidence = self.evidence
        if (
            len(evidence) > 192
            or len({row.evidence_id for row in evidence}) != len(evidence)
            or any(row.retrieved_at > self.scope.as_of for row in evidence)
            or len(self.model_dump_json().encode("utf-8")) > 1_048_576
        ):
            raise ValueError("Combined strategy evidence exceeds its fixed boundary.")
        self.require_retained(self.news.completed_at)
        return self

    @property
    def news_view(self) -> SavedEventView:
        return SavedEventView(self.news)

    @property
    def records(self) -> tuple[RetainedEventExcerpt, ...]:
        return self.news_view.records

    @property
    def scope(self) -> StrategyScope | CompetitionScope:
        # A new composition cutoff does not rewrite the original/B observation
        # window or any source event time.
        return self.base.scope.model_copy(update={"as_of": self.news.completed_at})

    def scope_for(
        self, channel: Literal["model", "reader"]
    ) -> StrategyScope | CompetitionScope:
        scope = (
            self.base.scope_for(channel)
            if isinstance(self.base, CompetitionBundle)
            else self.base.scope
        )
        return scope.model_copy(update={"as_of": self.news.completed_at})

    @property
    def synthetic(self) -> bool:
        return self.base.synthetic

    @property
    def metrics(self) -> tuple[StrategyMetric, ...]:
        return self.base.metrics

    def commercial_materials(
        self, *, now: datetime, check: Callable[[], None]
    ) -> tuple[GamalyticSemanticMaterial, ...]:
        # Reconstruct saved evidence at its original composition time; current
        # dispatch separately checks permission and execution expiry.
        return (
            ()
            if self.commercial is None
            else self.commercial.materials(
                self.base, self.news, channel="model", now=now, check=check
            )
        )

    @property
    def evidence(self) -> tuple[StrategyEvidence, ...]:
        return (
            *self.base.evidence,
            *(
                row.evidence(
                    str(self.news.context.owner_user_id), self.news.completed_at
                )
                for row in self.records
            ),
            *(
                item
                for material in self.commercial_materials(
                    now=self.news.completed_at, check=lambda: None
                )
                for item in material.evidence
            ),
        )

    @property
    def limitations(self) -> tuple[str, ...]:
        return (
            *self.base.limitations,
            "News is a bounded retained excerpt inventory, not exhaustive coverage.",
            "Reviewed events remain source-reported claims; plans are not occurrences.",
            "Publication, stated event and retrieval dates are distinct.",
            *(
                (
                    "Official pages are retained excerpts, not full-page coverage; "
                    "discovery titles, authorship and publication dates "
                    "are unverified.",
                )
                if self.news_view.mixed
                else ()
            ),
            *(
                ()
                if self.commercial is None
                else self.commercial_materials(
                    now=self.news.completed_at, check=lambda: None
                )[0].limitations
            ),
        )

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    def require_retained(self, now: datetime) -> None:
        utc(now)
        if now < self.news.completed_at:
            raise ValueError("News strategy input is in the future.")
        if isinstance(self.base, CompetitionBundle):
            self.base.require_retained(now)
        for row in self.records:
            row.require_retained(str(self.news.context.owner_user_id), now)
        if self.commercial is not None:
            for phase in self.commercial.phases:
                for record in phase.records:
                    until = record.binding.permission.retention_until
                    if (
                        record.snapshot is not None
                        and until is not None
                        and now >= until
                    ):
                        raise ValueError("Saved commercial custody has expired.")

    def model_input(
        self, *, now: datetime, check: Callable[[], None]
    ) -> dict[str, object]:
        """Permission-closed source facts and separately labelled interpretations.

        The caller must recheck current execution/purpose authority. This method
        never substitutes model-authored event text for original source evidence.
        Rejected events and their dependent relations stay outside model input.
        """
        check()
        value = self.model_validate_json(self.model_dump_json())
        value.require_retained(now)
        custody = value.news_view
        artifact = custody.artifact
        events = (
            publishable_events(
                artifact,
                owner_user_id=str(value.news.context.owner_user_id),
                channel="model",
                now=now,
                check=check,
            )
            if artifact is not None
            else ()
        )
        visible = value.base.model_input()
        visible.update(
            scope=value.scope_for("model").model_dump(mode="json"),
            evidence=[
                row.model_dump(mode="json")
                for row in value.evidence
                if row.model_allowed
            ],
            limitations=value.limitations,
            news={
                "outcome": custody.kind,
                "collection_coverage": custody.collection_coverage,
                "review_coverage": (
                    artifact.review.coverage
                    if artifact is not None
                    else "no_substantive_news"
                ),
                "events": [event.model_dump(mode="json") for event in events],
                "publication_dates": [
                    {
                        "evidence_id": row.evidence_id,
                        "record_sha256": row.sha256,
                        "published_at": row.item.published_at.isoformat()
                        if isinstance(row, RetainedNewsExcerpt)
                        else None,
                        "retrieved_at": row.retrieved_at.isoformat(),
                    }
                    for row in value.records
                    if row.use.model_text
                ],
                "source_outcomes": [
                    {
                        "subject_id": source.request.subject_id,
                        "outcome": receipt.outcome.model_dump(mode="json"),
                    }
                    for source, receipt in zip(
                        custody.binding.plan.sources
                        if custody.binding.plan is not None
                        else (),
                        custody.collection,
                        strict=True,
                    )
                    if receipt.outcome is not None
                ],
                "identity_omissions": [
                    row.model_dump(mode="json") for row in custody.binding.omissions
                ],
            },
        )
        if custody.mixed:
            news = visible["news"]
            assert isinstance(news, dict)
            news["web_source_outcomes"] = [
                {
                    "kind": row.kind,
                    "state": row.state,
                    "failure": row.failure,
                    "release_reason": row.release_reason,
                    "candidate_count": row.candidate_count,
                    "pages": [
                        {
                            "url": page.candidate.url,
                            "status": page.status,
                            "locally_truncated": page.locally_truncated,
                        }
                        for page in row.pages
                    ],
                }
                for row in custody.web
            ]
        if value.commercial is not None:
            visible["commercial"] = [
                material.presentation.model_dump(mode="json")
                for material in value.commercial_materials(now=now, check=check)
            ]
        check()
        return visible


def compose_news_strategy(
    base: StrategyBundle | CompetitionBundle,
    snapshot: StoredNewsSnapshot | StoredEventSnapshot,
    canonical: bytes,
    context: ProductExecutionContext,
    *,
    execution_sha256: Hash,
    collection_binding_sha256: Hash,
    now: datetime,
    check: Callable[[], None],
) -> NewsStrategyBundle:
    """Join independently captured custody; do not reconstruct a missing seal."""
    check()
    if snapshot.context != context or snapshot.owner != context.owner_user_id:
        raise ValueError("News strategy capture belongs to another request.")
    saved = snapshot.validate(canonical, now=now)
    custody = SavedEventView(saved)
    if (
        custody.binding.execution_sha256 != execution_sha256
        or custody.binding.collection_binding_sha256 != collection_binding_sha256
    ):
        raise ValueError(
            "News strategy capture differs from its current saved binding."
        )
    result = NewsStrategyBundle.model_validate(
        {
            "schema_version": "strategy_evidence_v8"
            if custody.mixed
            else "strategy_evidence_v4",
            "base": base.model_dump(),
            "news": saved.model_dump(),
        }
    )
    result.require_retained(now)
    check()
    return result
