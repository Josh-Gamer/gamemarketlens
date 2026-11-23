"""Read-only facets of independently validated legacy or mixed event custody.

The original typed envelope remains authoritative and serializes unchanged.
This view neither validates a database seal nor grants collection or publication.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.event_absence import SavedEventAbsence
from game_market_intel.research_reports.event_evidence import RetainedEventExcerpt
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.saved_events import (
    SavedEventOutcome,
    SavedEventWeb,
)
from game_market_intel.research_reports.saved_news import (
    ReviewedSavedNews,
    SavedNewsOutcome,
)

type SavedEventResult = SavedNewsOutcome | SavedEventOutcome | SavedEventAbsence


@dataclass(frozen=True, slots=True, repr=False)
class SavedEventView:
    saved: SavedEventResult | SavedEventReviewVersion

    @property
    def mixed(self) -> bool:
        return not isinstance(self.saved, SavedNewsOutcome)

    @property
    def binding(self) -> AutomaticNewsBinding:
        if isinstance(self.saved, SavedNewsOutcome):
            return self.saved.binding
        return self.saved.collection.binding

    @property
    def kind(self) -> Literal["reviewed", "no_evidence"]:
        if isinstance(self.saved, SavedNewsOutcome):
            return self.saved.outcome.kind
        return self.saved.kind

    @property
    def artifact(self) -> NewsEventArtifact | None:
        value = self.saved
        if isinstance(value, SavedNewsOutcome):
            outcome = value.outcome
            return outcome.artifact if isinstance(outcome, ReviewedSavedNews) else None
        if isinstance(value, (SavedEventOutcome, SavedEventReviewVersion)):
            return value.artifact
        return None

    @property
    def records(self) -> tuple[RetainedEventExcerpt, ...]:
        artifact = self.artifact
        return artifact.records if artifact is not None else ()

    @property
    def collection(self) -> tuple[NewsCollectionReceipt, ...]:
        if isinstance(self.saved, SavedNewsOutcome):
            return self.saved.collection
        return self.saved.collection.collection_receipts

    @property
    def web(self) -> tuple[SavedEventWeb, ...]:
        return () if isinstance(self.saved, SavedNewsOutcome) else self.saved.web

    @property
    def collection_coverage(self) -> str:
        steam = self.binding.plan is not None
        steam_complete = steam and all(
            row.outcome is not None and row.outcome.kind == "projection"
            for row in self.collection
        )
        if not self.mixed:
            return (
                "identity_unavailable"
                if not steam
                else "complete_for_planned_requests"
                if steam_complete
                else "limited"
            )
        # Missing Steam identity does not erase independently bound web evidence.
        # No saved web journal means no asserted reason for the missing coverage.
        web_complete = (
            tuple(row.kind for row in self.web) == ("search", "extract")
            and all(row.state == "finished" and row.failure is None for row in self.web)
            and bool(self.web[-1].pages)
            and all(page.status == "extracted" for page in self.web[-1].pages)
        )
        return (
            "complete_for_planned_requests"
            if steam_complete and web_complete
            else "limited"
        )
