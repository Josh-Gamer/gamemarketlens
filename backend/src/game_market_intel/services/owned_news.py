"""Read sealed C results independently of later strategic work."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.joint_contract import JointScope, digest
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.market_event_changes import (
    EventComparison,
    EventSnapshot,
    EventVersionRef,
    compare_event_snapshots,
)
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.saved_event_view import (
    SavedEventResult,
    SavedEventView,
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

    def read(
        self, owner: UUID, report_id: str, *, run_id: UUID | None = None
    ) -> NewsView:
        with self._factory(owner) as uow:
            original = uow.automatic_reports.read_active_snapshot(
                report_id, shared_read=True
            )
            stored = (
                uow.news_outcomes.read_report(report_id, run_id=run_id)
                if run_id is not None
                else uow.news_outcomes.read_report(report_id)
            )
            uow.rollback()
        canonical = original.validate().report_json_bytes
        if stored is None:
            if run_id is not None:
                raise ResearchCostUnavailable()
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
        saved = stored.validate(canonical, now=self._clock())
        return NewsView(canonical, saved)

    def compare_saved_events(
        self,
        owner: UUID,
        baseline: str | EventVersionRef,
        update: str | EventVersionRef,
        *,
        channel: Literal["web", "pdf"],
        check: Callable[[EventVersionRef], None],
        archived_runs: dict[str, UUID | None] | None = None,
    ) -> EventComparison:
        """Check current publication authority for both pins before release."""

        def read_pinned(
            selection: str | EventVersionRef,
        ) -> tuple[EventVersionRef, NewsView]:
            if isinstance(selection, EventVersionRef):
                check(selection)
            report_id = selection if isinstance(selection, str) else selection.report_id
            if archived_runs is None:
                view = self.read(owner, report_id)
            else:
                if not isinstance(selection, EventVersionRef):
                    raise ResearchCostUnavailable()
                run = archived_runs[report_id]
                view = self.read(owner, report_id, run_id=run)
                if run is None and selection.events_sha256 is None:
                    view = NewsView(view.original, None)
                elif run is None and self.supplement is not None:
                    view = NewsView(
                        view.original, self.supplement.version(owner, report_id)
                    )
            ref = EventVersionRef(
                report_id=report_id,
                original_sha256=hashlib.sha256(view.original).hexdigest(),
                events_sha256=view.saved.sha256 if view.saved is not None else None,
            )
            if isinstance(selection, EventVersionRef) and selection != ref:
                raise ResearchCostUnavailable()
            return ref, view

        def read_version(selection: str | EventVersionRef) -> EventSnapshot:
            ref, view = read_pinned(selection)
            saved = view.saved
            original = JointReportExport.model_validate_json(view.original)
            if ref.report_id != original.report.report_id:
                raise ResearchCostUnavailable()
            reader = None
            synthetic = None
            if saved is not None:
                facets = SavedEventView(saved)
                binding = facets.binding.original
                if (
                    binding.report_id != ref.report_id
                    or binding.content_sha256 != ref.original_sha256
                ):
                    raise ResearchCostUnavailable()
                reader = present_events(
                    saved,
                    owner_user_id=owner,
                    channel=channel,
                    now=self._clock(),
                    check=lambda: check(ref),
                )
                artifact = facets.artifact
                synthetic = artifact.synthetic if artifact is not None else None
            return EventSnapshot(
                ref,
                _target_scope(original.descriptor.scope),
                original.report.generated_at,
                channel=channel,
                reader=reader,
                synthetic=synthetic,
            )

        result = compare_event_snapshots(
            read_version(baseline), read_version(update), channel=channel
        )
        # A later review or a deletion can race the second projection.
        pins = (result.baseline.version, result.update.version)
        current = [read_pinned(ref)[1].saved for ref in pins]
        for ref in pins:
            check(ref)
        release_at = self._clock()
        for value in current:
            if value is not None:
                for record in SavedEventView(value).records:
                    record.require_retained(str(owner), release_at)
        return result


def _target_scope(scope: JointScope) -> str:
    target = scope.research_object
    edition = scope.steam_edition
    base = scope.edition_base
    purchase = scope.purchase_selection
    return digest(
        {
            "target": (target.canonical_source, target.canonical_source_id),
            "steam_edition": (edition.igdb_id, edition.steam_app_id)
            if edition
            else None,
            "edition_base": (
                base.selected_igdb_id,
                base.igdb_id,
                sorted(base.inherited_streams),
                sorted(member.igdb_id for member in base.bundle_members),
            )
            if base
            else None,
            "purchase": (
                purchase.base_app_id,
                purchase.product.model_dump(),
                sorted(purchase.included_app_ids),
                sorted(purchase.own_addon_app_ids),
            )
            if purchase
            else None,
            "steam_apps": sorted(
                {
                    b.provider_id
                    for b in scope.bindings
                    if b.stream in ("steam_store", "steam_reviews")
                }
            ),
        }
    )
