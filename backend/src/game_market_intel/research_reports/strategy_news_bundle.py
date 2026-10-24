"""Versioned C evidence composition for the subsequent strategic model roles.

This is an inactive data boundary, not a worker route or dispatch permission.
Original/B bytes and the independently saved C outcome remain separately sealed.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Self

from pydantic import model_validator

from game_market_intel.research_reports.competition_bundle import (
    CompetitionBundle,
    CompetitionScope,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_review import publishable_events
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_news import (
    ReviewedSavedNews,
    SavedNewsOutcome,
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
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot


class NewsStrategyBundle(Closed):
    schema_version: Literal["strategy_evidence_v4"] = "strategy_evidence_v4"
    base: StrategyBundle | CompetitionBundle
    news: SavedNewsOutcome

    @model_validator(mode="after")
    def exact_graph(self) -> Self:
        original = (
            self.base.base if isinstance(self.base, CompetitionBundle) else self.base
        )
        target = original.scope.subjects[0]
        subjects = {row.subject_id for row in self.base.scope.subjects}
        plan = self.news.binding.plan
        if (
            target.subject_id != "subject-0"
            or target.original_report_id != self.news.original.report_id
            or target.original_sha256 != self.news.original.content_sha256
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
            or any(row.request.subject_id not in subjects for row in self.records)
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
    def records(self) -> tuple[RetainedNewsExcerpt, ...]:
        outcome = self.news.outcome
        return (
            outcome.artifact.records if isinstance(outcome, ReviewedSavedNews) else ()
        )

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

    @property
    def evidence(self) -> tuple[StrategyEvidence, ...]:
        return (
            *self.base.evidence,
            *(
                row.evidence(str(self.news.owner_user_id), self.news.completed_at)
                for row in self.records
            ),
        )

    @property
    def limitations(self) -> tuple[str, ...]:
        return (
            *self.base.limitations,
            "News is a bounded retained excerpt inventory, not exhaustive coverage.",
            "Reviewed events remain source-reported claims; plans are not occurrences.",
            "Publication, stated event and retrieval dates are distinct.",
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
            row.require_retained(str(self.news.owner_user_id), now)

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
        outcome = value.news.outcome
        events = (
            publishable_events(
                outcome.artifact,
                owner_user_id=str(value.news.owner_user_id),
                channel="model",
                now=now,
                check=check,
            )
            if isinstance(outcome, ReviewedSavedNews)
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
                "outcome": outcome.kind,
                "collection_coverage": (
                    "identity_unavailable"
                    if value.news.binding.plan is None
                    else "limited"
                    if any(
                        row.outcome is not None and row.outcome.kind != "projection"
                        for row in value.news.collection
                    )
                    else "complete_for_planned_requests"
                ),
                "review_coverage": (
                    outcome.artifact.review.coverage
                    if isinstance(outcome, ReviewedSavedNews)
                    else "no_substantive_news"
                ),
                "events": [event.model_dump(mode="json") for event in events],
                "publication_dates": [
                    {
                        "evidence_id": row.evidence_id,
                        "record_sha256": row.sha256,
                        "published_at": row.item.published_at.isoformat(),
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
                        value.news.binding.plan.sources
                        if value.news.binding.plan is not None
                        else (),
                        value.news.collection,
                        strict=True,
                    )
                    if receipt.outcome is not None
                ],
                "identity_omissions": [
                    row.model_dump(mode="json") for row in value.news.binding.omissions
                ],
            },
        )
        check()
        return visible


def compose_news_strategy(
    base: StrategyBundle | CompetitionBundle,
    snapshot: StoredNewsSnapshot,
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
    if (
        saved.binding.execution_sha256 != execution_sha256
        or saved.binding.collection_binding_sha256 != collection_binding_sha256
    ):
        raise ValueError(
            "News strategy capture differs from its current saved binding."
        )
    result = NewsStrategyBundle.model_validate(
        {"base": base.model_dump(), "news": saved.model_dump()}
    )
    result.require_retained(now)
    check()
    return result
