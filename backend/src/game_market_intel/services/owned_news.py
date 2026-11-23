"""Read sealed C results independently of later strategic work."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.saved_event_view import (
    SavedEventResult,
)
from game_market_intel.services.saved_event_review import OwnedSavedEventReview
from game_market_intel.storage.postgresql.news_outcome import (
    PostgresqlNewsOutcomeRepository,
)
from game_market_intel.storage.report_history_ports import (
    AuthenticatedAutomaticReportRepository,
)


class NewsReadUnitOfWork(Protocol):
    @property
    def automatic_reports(self) -> AuthenticatedAutomaticReportRepository: ...
    @property
    def news_outcomes(self) -> PostgresqlNewsOutcomeRepository: ...
    def __enter__(self) -> NewsReadUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def rollback(self) -> None: ...


@dataclass(frozen=True, slots=True, repr=False)
class NewsView:
    original: bytes
    saved: SavedEventResult | SavedEventReviewVersion | None
    review_status: str | None = None


class OwnedNewsService:
    def __init__(
        self,
        factory: Callable[[UUID], NewsReadUnitOfWork],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        supplement: OwnedSavedEventReview | None = None,
    ) -> None:
        self.supplement = supplement
        self._factory, self._clock = factory, clock

    def read(self, owner: UUID, report_id: str) -> NewsView:
        with self._factory(owner) as uow:
            original = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            stored = uow.news_outcomes.read_report(report_id)
            uow.rollback()
        canonical = original.validate().report_json_bytes
        if stored is None:
            if self.supplement is not None:
                status = self.supplement.status(owner, report_id)
                if status is not None:
                    version = (
                        self.supplement.version(owner, report_id)
                        if status == "published"
                        else None
                    )
                    if status == "published" and (
                        version is None
                        or version.grant.original_sha256
                        != hashlib.sha256(canonical).hexdigest()
                    ):
                        raise ResearchCostUnavailable()
                    return NewsView(canonical, version, status)
            return NewsView(canonical, saved=None)
        if stored.owner != owner or stored.report_id != report_id:
            raise ResearchCostUnavailable()
        return NewsView(canonical, stored.validate(canonical, now=self._clock()))
