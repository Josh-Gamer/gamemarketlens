"""Mixed saved reading dispatches by sealed version without new execution."""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock, Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.api.bff_news import read_news
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_presentation import present_events
from game_market_intel.research_reports.news_presentation import present_news
from game_market_intel.research_reports.saved_events import SavedEventOutcome
from game_market_intel.services.owned_news import NewsView, OwnedNewsService
from game_market_intel.storage.postgresql.news_outcome import (
    PostgresqlNewsOutcomeRepository,
)

if TYPE_CHECKING:
    from test_event_snapshot import capture
    from test_news_snapshot import capture as capture_legacy
    from test_saved_news import fixture as legacy
else:
    from tests.unit.test_event_snapshot import capture
    from tests.unit.test_news_snapshot import capture as capture_legacy
    from tests.unit.test_saved_news import fixture as legacy


@pytest.mark.parametrize(
    "mode", ["mixed", "web", "steam", "gap", "rejected", "absence"]
)
@pytest.mark.parametrize("pinned", [False, True], ids=["latest", "pinned"])
def test_repository_and_owned_service_read_exact_version_after_transaction(
    mode: str,
    pinned: bool,
) -> None:
    canonical, saved, snapshot = capture(mode)
    selected_run = saved.collection.run_id if pinned else None
    session = MagicMock(spec=Session)
    session.execute.return_value.one_or_none.return_value = (
        snapshot.payload,
        snapshot.seal.model_dump(mode="json"),
        snapshot.model_completion.model_dump(mode="json")
        if snapshot.model_completion is not None
        else None,
    )
    with patch(
        "game_market_intel.storage.postgresql.news_outcome.PostgresqlDailyProductRepository"
    ) as ledger:
        ledger.return_value.read_saved.return_value = snapshot.attempt
        repository = PostgresqlNewsOutcomeRepository(session, snapshot.owner, Mock())
        detached = (
            repository.read_report(snapshot.report_id, run_id=selected_run)
            if pinned
            else repository.read_report(snapshot.report_id)
        )
    assert detached == snapshot
    ledger.return_value.read_saved.assert_called_once_with(snapshot.context.attempt_id)
    ledger.return_value.read.assert_not_called()
    query = session.execute.call_args
    assert str(query.args[0]) == (
        "SELECT * FROM gmi.read_saved_news_outcome(:owner,:report,:run)"
    )
    assert query.args[1] == {
        "owner": snapshot.owner,
        "report": snapshot.report_id,
        "run": selected_run,
    }
    uow = MagicMock()
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.news_outcomes.read_report.return_value = detached

    def validate() -> SimpleNamespace:
        uow.rollback.assert_called_once()
        uow.__exit__.assert_called_once()
        return SimpleNamespace(report_json_bytes=canonical)

    uow.automatic_reports.read_active_snapshot.return_value.validate.side_effect = (
        validate
    )
    before = snapshot.attempt.model_dump_json()
    result = OwnedNewsService(
        Mock(return_value=uow),
        clock=lambda: snapshot.attempt.expires_at + timedelta(seconds=1),
    ).read(snapshot.owner, snapshot.report_id)
    assert result == NewsView(canonical, saved)
    assert snapshot.attempt.model_dump_json() == before
    uow.commit.assert_not_called()
    uow.strategy.assert_not_called()


@pytest.mark.parametrize("change", ["foreign", "unknown", "missing"])
def test_reader_rejects_foreign_or_unknown_seal_before_ledger_read(change: str) -> None:
    _, _, snapshot = capture()
    seal = snapshot.seal.model_dump(mode="json")
    if change == "foreign":
        seal["owner_user_id"] = str(UUID(int=999))
    elif change == "unknown":
        seal["version"] = "news-journal-seal-v999"
    else:
        seal.pop("version")
    session = MagicMock(spec=Session)
    session.execute.return_value.one_or_none.return_value = (
        snapshot.payload,
        seal,
        None,
    )
    with (
        patch(
            "game_market_intel.storage.postgresql.news_outcome.PostgresqlDailyProductRepository"
        ) as ledger,
        pytest.raises(ResearchCostUnavailable),
    ):
        PostgresqlNewsOutcomeRepository(session, snapshot.owner, Mock()).read_report(
            snapshot.report_id
        )
    ledger.assert_not_called()


def test_legacy_repository_and_projection_remain_exact() -> None:
    case = legacy("reviewed")
    snapshot = capture_legacy(case)
    assert snapshot.model_completion is not None
    session = MagicMock(spec=Session)
    session.execute.return_value.one_or_none.return_value = (
        snapshot.payload,
        snapshot.seal.model_dump(mode="json"),
        snapshot.model_completion.model_dump(mode="json"),
    )
    with patch(
        "game_market_intel.storage.postgresql.news_outcome.PostgresqlDailyProductRepository"
    ) as ledger:
        ledger.return_value.read_saved.return_value = snapshot.attempt
        assert (
            PostgresqlNewsOutcomeRepository(
                session, snapshot.owner, Mock()
            ).read_report(snapshot.report_id)
            == snapshot
        )
    current = present_events(
        case.value,
        owner_user_id=snapshot.owner,
        channel="web",
        now=case.value.completed_at,
        check=Mock(),
    )
    historical = present_news(
        case.value,
        owner_user_id=snapshot.owner,
        channel="web",
        now=case.value.completed_at,
        check=Mock(),
    )
    assert current.model_dump_json() == historical.model_dump_json()


@pytest.mark.parametrize(
    "mode", ["mixed", "web", "steam", "gap", "rejected", "absence"]
)
@pytest.mark.parametrize("channel", ["web", "pdf"])
def test_projection_preserves_sources_unknowns_and_valid_survivors(
    mode: str, channel: Literal["web", "pdf"]
) -> None:
    _, saved, snapshot = capture(mode)
    before = saved.to_bytes()
    check = Mock()
    value = present_events(
        saved,
        owner_user_id=snapshot.owner,
        channel=channel,
        now=saved.completed_at,
        check=check,
    )
    assert value.version == "news-reader-v2"
    assert saved.to_bytes() == before
    check.assert_called()
    web = [
        row
        for row in value.evidence
        if row.capture_extent == "provider_extracted_excerpt"
    ]
    for row in web:
        assert row.title_origin == "unverified_discovery_metadata"
        assert row.published_at is row.source_author is row.feed_name is None
        assert row.publisher_verified is False
        assert row.evidence.time_basis == "retrieved_snapshot"
    if mode in {"mixed", "web"}:
        assert web and value.events
        assert value.web_collection[-1].pages[0].evidence_id in {
            row.evidence.evidence_id for row in web
        }
    if mode == "web":
        assert all(row.visible_excerpt_count == 0 for row in value.collection)
    if mode == "gap":
        assert value.events and value.web_collection[-1].failure == "web_upstream"
        assert not web
    if mode == "rejected":
        assert value.excluded_events == 1
        assert isinstance(saved, SavedEventOutcome)
        rejected = saved.artifact.review.decisions[0].event_id
        assert rejected not in {row.event.event_id for row in value.events}
    if mode == "absence":
        assert value.state == "no_usable_news_evidence"
        assert not value.events and not value.evidence
        assert value.web_collection[-1].failure is not None
    evidence = {row.evidence.evidence_id: row.evidence for row in value.evidence}
    for event in value.events:
        for quote in event.event.quotes:
            assert any(
                quote.record_sha256 == evidence[key].original_sha256
                and quote.text in evidence[key].statement
                for key in event.evidence_ids
            )


def test_bff_mixed_reopen_keeps_no_store_and_rechecks_owner() -> None:
    canonical, saved, snapshot = capture()
    context = SafeAuthenticatedSessionContext(
        user_id=snapshot.owner,
        user_role="user",
        session_id=UUID(int=455),
        created_at=saved.completed_at,
        last_seen_at=saved.completed_at,
        idle_expires_at=saved.completed_at + timedelta(minutes=5),
        absolute_expires_at=saved.completed_at + timedelta(hours=1),
        credential_digest=b"s" * 32,
    )
    runtime = Mock(spec=BffReportHistoryRuntime)
    runtime.authentication.session.current_session.resolve.return_value = (
        CurrentSessionResolution("authenticated", "retain_cookie", context)
    )
    runtime.strategy.news.read.return_value = NewsView(canonical, saved)
    runtime.pdf_clock.return_value = saved.completed_at
    with authorization_scope(None):
        response = read_news(runtime, Mock(), snapshot.report_id)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = json.loads(bytes(response.body))["data"]
    assert data["news"]["version"] == "news-reader-v2"
    assert data["news"]["events"] and data["news"]["web_collection"]
    assert runtime.strategy.news.read.call_count == 2
    runtime.strategy.execute.assert_not_called()
    runtime.strategy.client_factory.assert_not_called()
    calls = runtime.authentication.session.current_session.resolve.call_args_list
    assert [call.kwargs["business_activity"] for call in calls] == [True, False, False]
