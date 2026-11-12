"""Independent C reading keeps valid work without strategic success."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_news import read_news
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.owned_news import NewsView, OwnedNewsService
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

if TYPE_CHECKING:
    from test_news_snapshot import capture
    from test_saved_news import Fixture, fixture
else:
    from tests.unit.test_news_snapshot import capture
    from tests.unit.test_saved_news import Fixture, fixture


def unit(case: Fixture, *, absent: bool = False) -> MagicMock:
    uow = MagicMock()
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.news_outcomes.read_report.return_value = None if absent else capture(case)

    def validate() -> SimpleNamespace:
        uow.rollback.assert_called_once()
        uow.__exit__.assert_called_once()
        return SimpleNamespace(report_json_bytes=case.canonical)

    uow.automatic_reports.read_active_snapshot.return_value = Mock(
        validate=Mock(side_effect=validate)
    )
    uow.strategy.command.side_effect = AssertionError("Must not require strategy.")
    return uow


@pytest.mark.parametrize("kind", ["reviewed", "empty", "identity"])
def test_saved_c_survives_missing_strategy_and_expired_execution(
    kind: Literal["reviewed", "empty", "identity"],
) -> None:
    case = fixture(kind, source_failure=kind == "reviewed")
    uow = unit(case)
    factory = Mock(return_value=uow)
    before = case.evidence.after.model_dump_json()
    view = OwnedNewsService(
        factory, clock=lambda: case.evidence.execution.deadline_at + timedelta(days=30)
    ).read(case.value.owner_user_id, case.value.original.report_id)
    assert view == NewsView(case.canonical, case.value)
    factory.assert_called_once_with(case.value.owner_user_id)
    uow.news_outcomes.read_report.assert_called_once_with(case.value.original.report_id)
    uow.strategy.command.assert_not_called()
    uow.commit.assert_not_called()
    assert case.evidence.after.model_dump_json() == before


def test_historical_owned_report_without_c_is_distinct_from_saved_absence() -> None:
    case = fixture("empty")
    uow = unit(case, absent=True)
    view = OwnedNewsService(Mock(return_value=uow)).read(
        case.value.owner_user_id, case.value.original.report_id
    )
    assert view.original == case.canonical
    assert view.saved is None
    uow.commit.assert_not_called()


@pytest.mark.parametrize(
    "change",
    ["owner", "report", "original", "bytes", "retention", "deleted", "cleanup"],
)
def test_read_rejects_foreign_changed_deleted_or_expired_c(change: str) -> None:
    case = fixture(ongoing=False)
    uow = unit(case)
    owner, report, now = (
        case.value.owner_user_id,
        case.value.original.report_id,
        case.value.completed_at,
    )
    expected: type[Exception] = ValueError
    if change == "owner":
        owner, expected = UUID(int=909), ResearchCostUnavailable
    elif change == "report":
        report, expected = "report-000000000099", ResearchCostUnavailable
    elif change == "original":
        snapshot = uow.automatic_reports.read_active_snapshot.return_value
        snapshot.validate.side_effect = None
        snapshot.validate.return_value = SimpleNamespace(report_json_bytes=b"changed")
    elif change == "bytes":
        stored = capture(case)
        uow.news_outcomes.read_report.return_value = replace(
            stored, payload=stored.payload + b" "
        )
    elif change == "retention":
        now += timedelta(days=2)
    elif change == "deleted":
        expected = PersistenceNotFoundError
        uow.automatic_reports.read_active_snapshot.side_effect = expected()
    else:
        expected = RuntimeError
        uow.rollback.side_effect = expected("Synthetic cleanup failure.")
    with pytest.raises(expected):
        OwnedNewsService(Mock(return_value=uow), clock=lambda: now).read(owner, report)
    uow.commit.assert_not_called()


def context(case: Fixture) -> SafeAuthenticatedSessionContext:
    return SafeAuthenticatedSessionContext(
        user_id=case.value.owner_user_id,
        user_role="user",
        session_id=UUID(int=455),
        created_at=case.value.completed_at,
        last_seen_at=case.value.completed_at,
        idle_expires_at=case.value.completed_at + timedelta(minutes=5),
        absolute_expires_at=case.value.completed_at + timedelta(hours=1),
        credential_digest=b"s" * 32,
    )


def runtime(case: Fixture) -> Mock:
    result = Mock(spec=BffReportHistoryRuntime)
    result.authentication.session.current_session.resolve.return_value = (
        CurrentSessionResolution("authenticated", "retain_cookie", context(case))
    )
    result.strategy.news = OwnedNewsService(
        lambda _: unit(case), clock=lambda: case.value.completed_at
    )
    result.strategy.service.read.side_effect = AssertionError("No strategy dependency.")
    result.pdf_clock.return_value = case.value.completed_at
    return result


def test_bff_reads_sealed_survivor_with_no_provider_or_strategic_execution() -> None:
    case = fixture(source_failure=True)
    owner = runtime(case)
    with authorization_scope(None):
        response = read_news(owner, Mock(), case.value.original.report_id)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = json.loads(bytes(response.body))["data"]
    assert data["news"]["version"] == "news-reader-v1"
    assert data["news"]["events"]
    assert [row["state"] for row in data["news"]["collection"]] == [
        "failed",
        "received",
    ]
    assert data["news"]["collection"][0]["reason"] == "news_upstream"
    owner.strategy.service.read.assert_not_called()
    owner.strategy.execute.assert_not_called()
    owner.strategy.client_factory.assert_not_called()
    calls = owner.authentication.session.current_session.resolve.call_args_list
    assert [call.kwargs["business_activity"] for call in calls] == [True, False, False]


@pytest.mark.parametrize(
    "change",
    [
        "session",
        "denied",
        "unavailable",
        "unavailable_final",
        "disabled",
        "retention",
        "delete",
        "changed",
    ],
)
def test_bff_revalidates_before_releasing_projection(change: str) -> None:
    case = fixture(ongoing=False)
    owner = runtime(case)
    expected = 401
    first = CurrentSessionResolution("authenticated", "retain_cookie", context(case))
    if change in ("session", "denied"):
        second = (
            CurrentSessionResolution("invalid_session", "clear_cookie", None)
            if change == "denied"
            else CurrentSessionResolution(
                "authenticated",
                "retain_cookie",
                replace(context(case), session_id=UUID(int=456)),
            )
        )
        owner.authentication.session.current_session.resolve.side_effect = [
            first,
            second,
        ]
    elif change in ("unavailable", "unavailable_final", "disabled"):
        expected = 401 if change == "disabled" else 503
        second = CurrentSessionResolution(
            "account_unavailable" if change == "disabled" else "service_unavailable",
            "clear_cookie" if change == "disabled" else "retain_cookie",
            None,
        )
        owner.authentication.session.current_session.resolve.side_effect = (
            [first, first, second] if change == "unavailable_final" else [first, second]
        )
    elif change == "retention":
        expected = 503
        owner.pdf_clock.return_value = case.value.completed_at + timedelta(days=2)
    else:
        expected = 404 if change == "delete" else 503
        owner.strategy.news = Mock()
        owner.strategy.news.read.side_effect = [
            NewsView(case.canonical, case.value),
            PersistenceNotFoundError()
            if change == "delete"
            else NewsView(case.canonical, None),
        ]
    with authorization_scope(None):
        response = read_news(owner, Mock(), case.value.original.report_id)
    assert response.status_code == expected
    assert b"news-reader-v1" not in bytes(response.body)
    assert response.headers["cache-control"] == "no-store"
    if change in ("unavailable", "unavailable_final"):
        assert "set-cookie" not in response.headers
        owner.authentication.session.current_session.resolve.side_effect = None
        with authorization_scope(None):
            recovered = read_news(owner, Mock(), case.value.original.report_id)
        assert recovered.status_code == 200
        assert b"news-reader-v1" in bytes(recovered.body)
    elif change in ("session", "denied", "disabled"):
        assert "Max-Age=0" in response.headers["set-cookie"]
    owner.strategy.execute.assert_not_called()
    owner.strategy.client_factory.assert_not_called()


@pytest.mark.parametrize("strategy_present", [True, False])
def test_pre_c_runtime_only_reads_the_owned_original(strategy_present: bool) -> None:
    case = fixture("empty")
    owner = runtime(case)
    owner.reports.read.return_value = SimpleNamespace(report_json_bytes=case.canonical)
    if strategy_present:
        owner.strategy.news = None
    else:
        owner.strategy = None
    with authorization_scope(None):
        response = read_news(owner, Mock(), case.value.original.report_id)
    assert response.status_code == 200
    assert json.loads(bytes(response.body))["data"]["news"] is None
    assert owner.reports.read.call_count == 2
