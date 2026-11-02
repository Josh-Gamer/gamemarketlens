"""C PDF release binds owned root and independently rechecks saved source custody."""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api import bff_report_pdf
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_report_languages import LanguageSelection
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
)
from game_market_intel.publication.model import Publication
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.owned_news import OwnedNewsService
from game_market_intel.services.owned_strategy import StrategyView
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_owned_news import context, unit
    from test_saved_news import fixture
else:
    from tests.unit.test_owned_news import context, unit
    from tests.unit.test_saved_news import fixture


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "historical",
        "stale",
        "original",
        "deleted",
        "expired",
        "session",
        "cancel",
    ],
)
def test_pdf_preserves_c_without_strategy_and_rechecks_before_release(
    change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    case = fixture(source_failure=True, ongoing=False)
    owner = Mock(spec=BffReportHistoryRuntime)
    current = context(case)
    guard = owner.authentication.session.mutation_guard
    guard.authorize.return_value = SessionMutationAuthorizationResult(
        "authorized", "retain_cookie", current
    )
    owner.pdf_clock.return_value = case.value.completed_at
    owner.config = SimpleNamespace(expected_origin="https://reports.example.test")
    owner.reports.read.return_value = SimpleNamespace(
        report_json_bytes=case.canonical, report_markdown_bytes=b"Saved synthetic root"
    )
    original = JointReportExport.model_validate_json(case.canonical)
    monkeypatch.setattr(
        bff_report_pdf,
        "report_detail",
        lambda *_: SimpleNamespace(json_export=original),
    )
    owner.translation.read.return_value = SimpleNamespace(
        original=case.canonical,
        saved=SimpleNamespace(attempt_id=UUID(int=78)),
        report=SimpleNamespace(presentation=presentation(case.canonical, "en")),
    )
    owner.saved_visual = None
    owner.strategy.commercial = None
    owner.pdf = MagicMock()
    owner.strategy.service.read.return_value = StrategyView(
        case.canonical, None, None, None
    )
    units: list[MagicMock] = []

    def factory(_: UUID) -> MagicMock:
        value = unit(case, absent=change == "historical")
        units.append(value)
        return value

    owner.strategy.news = OwnedNewsService(
        factory, clock=lambda: owner.pdf_clock.return_value
    )
    cancelled = threading.Event()
    rendered: list[Publication] = []

    def render(value: Publication, *_: object, **__: object) -> bytes:
        rendered.append(value)
        if change == "original":
            owner.reports.read.return_value = SimpleNamespace(
                report_json_bytes=b"Changed", report_markdown_bytes=b"Changed"
            )
        elif change == "deleted":
            owner.reports.read.side_effect = PersistenceNotFoundError()
        elif change == "expired":
            owner.pdf_clock.return_value += timedelta(days=2)
        elif change == "session":
            guard.authorize.return_value = SessionMutationAuthorizationResult(
                "authorized",
                "retain_cookie",
                replace(current, session_id=UUID(int=999)),
            )
        elif change == "cancel":
            cancelled.set()
        return b"%PDF-1.7 synthetic bound release"

    owner.pdf.render.side_effect = render
    with authorization_scope(None):
        response = bff_report_pdf._pdf(
            owner,
            Mock(),
            case.value.original.report_id,
            cancelled,
            selection=LanguageSelection("en", UUID(int=78)),
            news_hash=(
                "0" * 64
                if change == "stale"
                else "none"
                if change == "historical"
                else case.value.sha256
            ),
        )
    if change in ("none", "historical"):
        assert response.status_code == 200
        assert response.headers["x-gml-news-sha256"] == (
            "none" if change == "historical" else case.value.sha256
        )
        assert response.headers["cache-control"] == "no-store"
        assert len(units) == 2
        assert bytes(response.body).startswith(b"%PDF")
    else:
        assert response.status_code == (
            401 if change == "session" else 404 if change == "deleted" else 503
        )
        assert b"%PDF" not in bytes(response.body)
    assert owner.pdf.render.call_count == (0 if change == "stale" else 1)
    for publication in rendered:
        assert publication.saved_evidence_url == (
            f"https://reports.example.test/reports/{case.value.original.report_id}"
            "?language=en&revision=00000000-0000-0000-0000-00000000004e#evidence"
        )
        assert publication.strategy is None and len(publication.sections) == 14
        if change == "historical":
            assert publication.news is None
        else:
            assert publication.news is not None
            assert len(publication.news.presentation.events) == 1
            assert publication.news.presentation.collection[0].state == "failed"
            assert publication.news.presentation.collection[1].state == "received"
    for value in units:
        value.commit.assert_not_called()
        value.strategy.command.assert_not_called()
    owner.strategy.execute.assert_not_called()
