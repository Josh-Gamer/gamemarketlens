"""Execute the bounded owner/session-scoped market revision functions."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.market_event_changes import EventVersionRef
from game_market_intel.research_reports.market_price_changes import (
    SavedAnalysisRef,
    SavedAnalysisVersion,
)
from game_market_intel.research_reports.market_version import (
    EventDifferenceVersion,
    LinkedMarketRecord,
    MarketVersion,
    PriceDifferenceVersion,
)
from game_market_intel.sources.itad_projection import Closed


class _StoredMarketRow(Closed):
    baseline_id: str
    update_id: str
    method: str
    baseline_original: str
    update_original: str
    baseline_run: UUID | None
    update_run: UUID | None
    baseline_result: str | None
    update_result: str | None
    result_sha256: str
    saved_at: datetime
    event_runs: tuple[UUID | None, UUID | None] | None = None

    def record(self) -> LinkedMarketRecord:
        version: MarketVersion
        if self.method == "reviewed-target-statements-v1":
            if self.baseline_run is not None or self.update_run is not None:
                raise ValueError("Unexpected event run.")
            version = EventDifferenceVersion(
                method="reviewed-target-statements-v1",
                baseline=EventVersionRef(
                    report_id=self.baseline_id,
                    original_sha256=self.baseline_original,
                    events_sha256=self.baseline_result,
                ),
                update=EventVersionRef(
                    report_id=self.update_id,
                    original_sha256=self.update_original,
                    events_sha256=self.update_result,
                ),
                result_sha256=self.result_sha256,
            )
        else:
            if (
                self.method
                not in ("itad-observed-change-log-v1", "saved-price-chart-v1")
                or self.baseline_run is None
                or self.update_run is None
                or self.baseline_result is None
                or self.update_result is None
            ):
                raise ValueError("Missing saved analysis version.")
            version = PriceDifferenceVersion.model_validate(
                dict(
                    method=self.method,
                    baseline=SavedAnalysisVersion(
                        selection=SavedAnalysisRef(
                            report_id=self.baseline_id, run_id=self.baseline_run
                        ),
                        original_sha256=self.baseline_original,
                        artifact_sha256=self.baseline_result,
                    ),
                    update=SavedAnalysisVersion(
                        selection=SavedAnalysisRef(
                            report_id=self.update_id, run_id=self.update_run
                        ),
                        original_sha256=self.update_original,
                        artifact_sha256=self.update_result,
                    ),
                    result_sha256=self.result_sha256,
                )
            )
        return LinkedMarketRecord(
            version=version, saved_at=self.saved_at, event_runs=self.event_runs
        )


class PostgresqlMarketVersions:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def save(self, version: MarketVersion) -> LinkedMarketRecord:
        self._active()
        chosen = version.selection
        if isinstance(version, PriceDifferenceVersion):
            left_run: UUID | None = version.baseline.selection.run_id
            right_run: UUID | None = version.update.selection.run_id
            left_result: str | None = version.baseline.artifact_sha256
            right_result: str | None = version.update.artifact_sha256
        else:
            left_run = right_run = None
            left_result = version.baseline.events_sha256
            right_result = version.update.events_sha256
        stamp = self._session.execute(
            text(
                "SELECT gmi.save_market_difference(:owner,:baseline,:update,:method,"
                ":left_original,:right_original,:left_run,:right_run,"
                ":left_result,:right_result,:digest)"
            ),
            dict(
                owner=self._owner,
                baseline=chosen.baseline_id,
                update=chosen.update_id,
                method=version.method,
                left_original=version.baseline.original_sha256,
                right_original=version.update.original_sha256,
                left_run=left_run,
                right_run=right_run,
                left_result=left_result,
                right_result=right_result,
                digest=version.result_sha256,
            ),
        ).scalar_one()
        return LinkedMarketRecord(version=version, saved_at=stamp)

    def read(
        self, baseline: str, *, digest: str | None = None, after: str | None = None
    ) -> tuple[LinkedMarketRecord, ...]:
        self._active()
        rows = self._session.execute(
            text(
                "SELECT v::text FROM "
                "gmi.read_market_differences(:owner,:baseline,:digest,:after) v"
            ),
            dict(owner=self._owner, baseline=baseline, digest=digest, after=after),
        ).scalars()
        records = tuple(
            _StoredMarketRow.model_validate_json(row).record() for row in rows
        )
        if len(records) > (1 if digest else 13) or any(
            r.version.selection.baseline_id != baseline
            or (digest is not None and r.version.result_sha256 != digest)
            or (after is not None and r.version.result_sha256 <= after)
            for r in records
        ):
            raise ValueError("Invalid market revision page.")
        return records
