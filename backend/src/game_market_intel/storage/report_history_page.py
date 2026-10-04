"""Bounded report pages and current product capacity, never historical rewrites."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from game_market_intel.product_policy import SAVED_REPORT_CAPACITY, AccountProductPolicy
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    OwnedAutomaticReportSummary,
)

REPORT_PAGE_SIZE = 5


@dataclass(frozen=True, slots=True, repr=False)
class ReportHistoryCursor:
    saved_at: datetime
    report_id: str

    def __post_init__(self) -> None:
        if (
            type(self.saved_at) is not datetime
            or self.saved_at.tzinfo is None
            or self.saved_at.utcoffset() != UTC.utcoffset(self.saved_at)
        ):
            raise ValueError("Report cursor is invalid.")
        require_report_id(self.report_id)

    def __repr__(self) -> str:
        return "ReportHistoryCursor()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedReportCapacity:
    policy: AccountProductPolicy
    active_count: int

    def __post_init__(self) -> None:
        if (
            type(self.policy) is not AccountProductPolicy
            or type(self.active_count) is not int
            or not 0 <= self.active_count <= 9_007_199_254_740_991
            or (self.active_count > 5 and not self.policy.may_have_exempt_reports)
        ):
            raise AutomaticReportIntegrityError()

    @property
    def limit(self) -> int | None:
        return self.policy.limit(SAVED_REPORT_CAPACITY, 5)

    @property
    def can_create(self) -> bool:
        return self.limit is None or self.active_count < self.limit

    def __repr__(self) -> str:
        return "OwnedReportCapacity()"


@dataclass(frozen=True, slots=True, repr=False)
class OwnedReportPage:
    reports: tuple[OwnedAutomaticReportSummary, ...]
    capacity: OwnedReportCapacity
    next_cursor: ReportHistoryCursor | None

    def __post_init__(self) -> None:
        if (
            type(self.capacity) is not OwnedReportCapacity
            or type(self.reports) is not tuple
            or len(self.reports) > REPORT_PAGE_SIZE
            or len(self.reports) > self.capacity.active_count
            or any(
                type(report) is not OwnedAutomaticReportSummary
                or report.owner_user_id != self.capacity.policy.owner_user_id
                for report in self.reports
            )
            or len({report.report_id for report in self.reports}) != len(self.reports)
        ):
            raise AutomaticReportIntegrityError()
        ordered = sorted(self.reports, key=lambda report: report.report_id)
        ordered.sort(key=lambda report: report.saved_at, reverse=True)
        if tuple(ordered) != self.reports:
            raise AutomaticReportIntegrityError()
        if self.next_cursor is not None and (
            type(self.next_cursor) is not ReportHistoryCursor
            or len(self.reports) != REPORT_PAGE_SIZE
            or self.capacity.active_count <= REPORT_PAGE_SIZE
            or self.next_cursor.saved_at != self.reports[-1].saved_at
            or self.next_cursor.report_id != self.reports[-1].report_id
        ):
            raise AutomaticReportIntegrityError()

    def __repr__(self) -> str:
        return "OwnedReportPage()"
