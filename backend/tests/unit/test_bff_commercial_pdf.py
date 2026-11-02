"""Commercial PDF recaptures owner custody and current authorization before release."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from starlette.requests import Request

from game_market_intel.api import bff_http_common, bff_report_pdf
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
)
from game_market_intel.publication.commercial import selection
from game_market_intel.publication.model import Publication
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.services.owned_strategy import StrategyView
from game_market_intel.storage.commercial_read_snapshot import (
    StoredCommercialReadPhase,
)
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_commercial_read_snapshot import capture, read
    from test_owned_commercial import unit
    from test_strategy_core import NOW
else:
    from tests.unit.test_commercial_read_snapshot import capture, read
    from tests.unit.test_owned_commercial import unit
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "historical",
        "stale",
        "original",
        "deleted",
        "session",
        "cancel",
        "lost_phase",
        "foreign",
    ],
)
def test_commercial_pdf_bound_release(
    change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, stored = capture(monkeypatch, comparison=False)
    current = SafeAuthenticatedSessionContext(
        user_id=stored.owner,
        user_role="user",
        session_id=UUID(int=455),
        created_at=NOW,
        last_seen_at=NOW,
        idle_expires_at=NOW + timedelta(minutes=5),
        absolute_expires_at=NOW + timedelta(hours=1),
        credential_digest=b"s" * 32,
    )
    runtime = Mock(spec=BffReportHistoryRuntime)
    guard = runtime.authentication.session.mutation_guard
    guard.authorize.return_value = SessionMutationAuthorizationResult(
        "authorized", "retain_cookie", current
    )
    runtime.pdf_clock.return_value = NOW + timedelta(days=400)
    runtime.config = SimpleNamespace(expected_origin="https://reports.example.test")
    runtime.reports.read.return_value = SimpleNamespace(
        report_json_bytes=raw, report_markdown_bytes=b"Saved synthetic root"
    )
    original = JointReportExport.model_validate_json(raw)
    monkeypatch.setattr(
        bff_report_pdf,
        "report_detail",
        lambda *_: SimpleNamespace(json_export=original),
    )
    runtime.translation.read.return_value = SimpleNamespace(
        original=raw,
        saved=None,
        report=SimpleNamespace(presentation=presentation(raw, "en")),
    )
    runtime.saved_visual = None
    runtime.strategy.news = None
    runtime.strategy.service.read.return_value = StrategyView(raw, None, None, None)
    runtime.pdf = MagicMock()
    units: list[MagicMock] = []
    final_stored = None if change == "historical" else stored

    def factory(_: UUID) -> MagicMock:
        result = unit(raw, final_stored)
        units.append(result)
        if change == "foreign":
            result.automatic_reports.read_active_snapshot.side_effect = (
                PersistenceNotFoundError()
            )
        return result

    runtime.strategy.commercial = OwnedCommercialService(
        factory, clock=lambda: runtime.pdf_clock.return_value
    )
    rendered: list[Publication] = []
    cancelled = threading.Event()

    def render(value: Publication, *_: object, **__: object) -> bytes:
        nonlocal final_stored
        rendered.append(value)
        if change == "original":
            runtime.reports.read.return_value = SimpleNamespace(
                report_json_bytes=b"Changed", report_markdown_bytes=b"Changed"
            )
        elif change == "deleted":
            runtime.reports.read.side_effect = PersistenceNotFoundError()
        elif change == "session":
            guard.authorize.return_value = SessionMutationAuthorizationResult(
                "authorized",
                "retain_cookie",
                replace(current, session_id=UUID(int=999)),
            )
        elif change == "cancel":
            cancelled.set()
        elif change == "lost_phase":
            final_stored = replace(
                stored,
                phases=(StoredCommercialReadPhase("commercial_target", None, None),),
            )
        return b"%PDF-1.7 synthetic commercial release"

    runtime.pdf.render.side_effect = render
    revision = selection(None if change == "historical" else read(raw, stored, "pdf"))
    if change == "stale":
        revision = "commercial_target:" + "0" * 64
    with authorization_scope(None):
        response = bff_report_pdf._pdf(
            runtime,
            Mock(),
            stored.report_id,
            cancelled,
            commercial_revision=revision,
        )
    if change in ("none", "historical"):
        assert response.status_code == 200
        assert response.headers["x-gml-commercial-selection"] == revision
        assert response.headers["cache-control"] == "no-store"
        assert len(units) == 4
        assert bytes(response.body).startswith(b"%PDF")
    else:
        assert response.status_code == (
            401
            if change == "session"
            else 404
            if change in ("foreign", "deleted")
            else 503
        )
        assert b"%PDF" not in bytes(response.body)
    assert runtime.pdf.render.call_count == (0 if change in ("stale", "foreign") else 1)
    for value in rendered:
        assert len(value.sections) == (14 if change == "historical" else 15)
        assert (value.commercial is None) == (change == "historical")
    for uow in units:
        uow.commit.assert_not_called()
        uow.strategy.command.assert_not_called()
    runtime.strategy.execute.assert_not_called()
    runtime.strategy.client_factory.assert_not_called()
    assert not stored.attempt.successful_report


@pytest.mark.parametrize(
    "values",
    [
        [b""],
        [b"none", b"none"],
        [b"commercial_comparisons:not_saved"],
        [b"commercial_target:invalid"],
        [b"NONE"],
    ],
)
def test_invalid_commercial_header_stops_before_worker(values: list[bytes]) -> None:
    runtime = Mock(spec=BffReportHistoryRuntime)
    request = Request(
        {
            "type": "http",
            "headers": [(b"x-gml-commercial-selection", value) for value in values],
        }
    )
    with pytest.raises(bff_http_common.RejectedRequest):
        asyncio.run(
            bff_report_pdf.download_pdf(request, runtime, Mock(), "report-000000000001")
        )
    runtime.pdf.render.assert_not_called()
    runtime.reports.read.assert_not_called()
