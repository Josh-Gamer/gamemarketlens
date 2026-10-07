"""Strict bounded paging positions, owner boundaries and current capacity."""

from __future__ import annotations

import base64
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.api.bff_report_cursor import decode_cursor, encode_cursor
from game_market_intel.api.bff_report_history_models import (
    BffReportRetention,
    report_capacity,
    report_page,
)
from game_market_intel.product_policy import AccountProductPolicy, PublicProductRule
from game_market_intel.services.owned_report_history import (
    OwnedAutomaticReportHistoryService,
)
from game_market_intel.storage.report_history_page import (
    OwnedReportCapacity,
    OwnedReportPage,
    ReportHistoryCursor,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
)

if TYPE_CHECKING:
    from test_bff_report_history_api import OWNER, REPORT, fixture_detail
else:
    from tests.integration.test_bff_report_history_api import (
        OWNER,
        REPORT,
        fixture_detail,
    )


def test_revocation_restores_all_rules_but_keeps_legitimate_report_history() -> None:
    former = AccountProductPolicy(OWNER, False, True)
    future = PublicProductRule("future_plan")
    assert former.may_have_exempt_reports
    assert not former.allows(future, False)
    assert former.limit(future, 5) == 5
    capacity = OwnedReportCapacity(former, 12)
    assert not capacity.can_create
    assert report_capacity(capacity, OWNER).active_count == 12
    with pytest.raises(AutomaticReportIntegrityError):
        OwnedReportCapacity(AccountProductPolicy(OWNER, False), 12)


@pytest.mark.parametrize("count", [True, -1, 1.5, "5", 9_007_199_254_740_992])
def test_invalid_counts_fail_for_exempt_accounts_too(count: Any) -> None:
    with pytest.raises(AutomaticReportIntegrityError):
        OwnedReportCapacity(AccountProductPolicy(OWNER, True), count)


@pytest.mark.parametrize("member", [False, True])
def test_capacity_projection_is_current_and_owner_bound(member: bool) -> None:
    capacity = OwnedReportCapacity(AccountProductPolicy(OWNER, member), 5)
    projected = report_capacity(capacity, OWNER)
    assert projected.retention.retention_limit == (None if member else 5)
    assert capacity.can_create is member
    with pytest.raises(ValueError):
        report_capacity(capacity, UUID(int=1))
    assert str(OWNER) not in repr(capacity)


def test_cursor_preserves_microseconds_and_has_one_canonical_encoding() -> None:
    position = ReportHistoryCursor(datetime(2026, 10, 3, 1, 2, 3, 456789, UTC), REPORT)
    token = encode_cursor(position)
    assert len(token) <= 80 and token.isascii() and "=" not in token
    assert decode_cursor(token) == position
    with pytest.raises(ValueError):
        decode_cursor(token + "=")
    assert REPORT not in repr(position)


@pytest.mark.parametrize(
    "value", ["", "a" * 81, "abc=", "a&after=b", "../", "é", "a\n", 1, None]
)
def test_cursor_rejects_malformed_outer_values(value: Any) -> None:
    with pytest.raises(ValueError, match="Report cursor is invalid"):
        decode_cursor(value)


@pytest.mark.parametrize(
    "raw",
    [
        "2|2026-10-03T01:02:03.000000+00:00|report-0123456789ab",
        "1|2026-10-03T01:02:03+00:00|report-0123456789ab",
        "1|2026-10-03T01:02:03.000000Z|report-0123456789ab",
        "1|2026-10-03T01:02:03.000000|report-0123456789ab",
        "1|2026-10-03T01:02:03.000000+01:00|report-0123456789ab",
        "1|2026-10-03T01:02:03.000000+00:00|../private",
        "1|2026-10-03T01:02:03.000000+00:00|report-0123456789ab|extra",
    ],
)
def test_cursor_rejects_alternate_or_invalid_inner_values(raw: str) -> None:
    token = base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")
    with pytest.raises(ValueError, match="Report cursor is invalid"):
        decode_cursor(token)


def test_page_projects_count_independently_of_five_loaded_reports() -> None:
    sample = fixture_detail().report
    reports = tuple(
        replace(
            sample,
            report_id=f"report-{index:012x}",
            root_report_id=f"report-{index:012x}",
            saved_at=sample.saved_at + timedelta(microseconds=5 - index),
        )
        for index in range(5)
    )
    cursor = ReportHistoryCursor(reports[-1].saved_at, reports[-1].report_id)
    page = OwnedReportPage(
        reports, OwnedReportCapacity(AccountProductPolicy(OWNER, True), 12), cursor
    )
    projected = report_page(page, OWNER)
    assert projected.active_count == 12
    assert len(projected.reports) == 5
    assert projected.next_cursor == encode_cursor(cursor)
    assert projected.retention.retention_limit is None
    with pytest.raises(ValueError):
        report_page(page, UUID(int=1))
    assert str(OWNER) not in repr(page)


@pytest.mark.parametrize(
    "case", ["six", "duplicate", "unordered", "wrong_owner", "list", "count", "cursor"]
)
def test_invalid_pages_are_not_repaired(case: str) -> None:
    a = fixture_detail().report
    b = replace(
        a, report_id="report-abcdef012345", saved_at=a.saved_at + timedelta(seconds=1)
    )
    capacity = OwnedReportCapacity(AccountProductPolicy(OWNER, True), 12)
    values: dict[str, tuple[Any, OwnedReportCapacity, Any]] = {
        "six": ((a,) * 6, capacity, None),
        "duplicate": ((a, a), capacity, None),
        "unordered": ((a, b), capacity, None),
        "wrong_owner": ((replace(a, owner_user_id=UUID(int=1)),), capacity, None),
        "list": ([a], capacity, None),
        "count": ((a,), replace(capacity, active_count=0), None),
        "cursor": ((a,), capacity, ReportHistoryCursor(a.saved_at, a.report_id)),
    }
    with pytest.raises(AutomaticReportIntegrityError):
        OwnedReportPage(*values[case])


@pytest.mark.parametrize("method", ["capacity", "page"])
def test_service_rejects_cross_owner_repository_result(method: str) -> None:
    capacity = OwnedReportCapacity(AccountProductPolicy(UUID(int=1), True), 0)
    value = capacity if method == "capacity" else OwnedReportPage((), capacity, None)
    service = OwnedAutomaticReportHistoryService(
        MagicMock(), clock=lambda: datetime.now(UTC)
    )
    snapshot = MagicMock()
    snapshot.validate.return_value = value
    with patch.object(service, "_execute", return_value=snapshot):
        with pytest.raises(AutomaticReportIntegrityError):
            getattr(service, method)(OWNER)


@pytest.mark.parametrize(
    "values",
    [
        {"policy": "per_user_five_explicit_delete", "retention_limit": None},
        {"policy": "designated_test_account_explicit_delete", "retention_limit": 5},
        {"retention_limit": 6},
    ],
)
def test_wire_policy_and_limit_cannot_disagree(values: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        BffReportRetention(**values)
