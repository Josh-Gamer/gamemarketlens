"""Detached Library/capacity captures; no SQL or transaction authority."""

from __future__ import annotations

from typing import Protocol

from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.storage.report_history_page import (
    REPORT_PAGE_SIZE,
    OwnedReportCapacity,
    OwnedReportPage,
    ReportHistoryCursor,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    OwnedAutomaticReportSummary,
)
from game_market_intel.storage.report_history_snapshot import (
    StoredAutomaticReportSnapshot,
)


class ReportQuerySnapshot[T](Protocol):
    def validate(self) -> T: ...


class StoredReportListSnapshot:
    __slots__ = ("_originals",)

    def __init__(
        self, originals: tuple[StoredAutomaticReportSnapshot, ...], *, maximum: int = 5
    ) -> None:
        if maximum not in (5, 6) or len(originals) > maximum:
            raise AutomaticReportIntegrityError()
        self._originals = tuple(originals)

    def __repr__(self) -> str:
        return "StoredReportListSnapshot()"

    def validate(self) -> tuple[OwnedAutomaticReportSummary, ...]:
        reports = tuple(item.validate().report for item in self._originals)
        if len({item.report_id for item in reports}) != len(reports):
            raise AutomaticReportIntegrityError()
        return reports


class StoredReportCapacitySnapshot:
    __slots__ = ("_capacity", "_originals")

    def __init__(
        self,
        policy: AccountProductPolicy,
        active_count: int,
        originals: StoredReportListSnapshot | None,
    ) -> None:
        self._capacity = OwnedReportCapacity(policy, active_count)
        if (originals is None) != policy.may_have_exempt_reports:
            raise AutomaticReportIntegrityError()
        self._originals = originals

    def __repr__(self) -> str:
        return "StoredReportCapacitySnapshot()"

    def validate(self) -> OwnedReportCapacity:
        if self._originals is not None:
            reports = self._originals.validate()
            if len(reports) != self._capacity.active_count or any(
                report.owner_user_id != self._capacity.policy.owner_user_id
                for report in reports
            ):
                raise AutomaticReportIntegrityError()
        return self._capacity


class StoredReportPageSnapshot:
    __slots__ = ("_capacity", "_page")

    def __init__(
        self, capacity: StoredReportCapacitySnapshot, page: StoredReportListSnapshot
    ) -> None:
        self._capacity, self._page = capacity, page

    def __repr__(self) -> str:
        return "StoredReportPageSnapshot()"

    def validate(self) -> OwnedReportPage:
        capacity = self._capacity.validate()
        all_reports = self._page.validate()
        if any(
            report.owner_user_id != capacity.policy.owner_user_id
            for report in all_reports
        ):
            raise AutomaticReportIntegrityError()
        reports = all_reports[:REPORT_PAGE_SIZE]
        cursor = (
            ReportHistoryCursor(reports[-1].saved_at, reports[-1].report_id)
            if len(all_reports) > REPORT_PAGE_SIZE
            else None
        )
        return OwnedReportPage(reports, capacity, cursor)
