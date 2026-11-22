"""Protected saved B projections without source/model calls or publication loss."""

from __future__ import annotations

import json
import threading
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api import bff_report_pdf, bff_strategy
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
)
from game_market_intel.publication.model import Publication
from game_market_intel.research_reports.competition_artifact import (
    SavedCompetition,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
    present_strategy,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView

if TYPE_CHECKING:
    from test_competition_saved_read import saved as saved
    from test_competition_saved_read import snapshot
    from test_owned_competition_models import ModelOwner
else:
    from tests.unit.test_competition_saved_read import saved as saved
    from tests.unit.test_competition_saved_read import snapshot
    from tests.unit.test_owned_competition_models import ModelOwner


def unit(saved: ModelOwner) -> MagicMock:
    uow = MagicMock()
    uow.__enter__.return_value = uow
    uow.__exit__.return_value = False
    uow.strategy.command.return_value = saved.model
    uow.strategy.read_product_snapshot.return_value = (snapshot(saved), saved.model)

    def capture(report: str, *, shared_read: bool) -> Mock:
        assert shared_read is True

        def validate() -> SimpleNamespace:
            uow.rollback.assert_called_once()
            uow.__exit__.assert_called_once()
            return SimpleNamespace(report_json_bytes=saved.originals[report])

        return Mock(validate=Mock(side_effect=validate))

    uow.automatic_reports.read_active_snapshot.side_effect = capture
    return uow


def test_service_reads_complete_b_after_execution_expires_without_mutation(
    saved: ModelOwner,
) -> None:
    assert saved.model is not None
    later = saved.model.plan.expires_at + timedelta(seconds=1)
    uow = unit(saved)
    factory = Mock(return_value=uow)
    view = OwnedStrategyService(factory, clock=lambda: later).read(
        saved.operation.owner, saved.current.report_id, run_id=saved.model.run_id
    )
    assert isinstance(view.saved, SavedCompetition)
    assert view.saved == snapshot(saved).validate(
        saved.current.report_id, saved.model, now=later
    )
    factory.assert_called_once_with(saved.operation.owner)
    uow.strategy.read_product_snapshot.assert_called_once_with(
        saved.current.report_id, saved.model.run_id, shared_read=True
    )
    assert tuple(
        call.args[0]
        for call in uow.automatic_reports.read_active_snapshot.call_args_list
    ) == tuple(saved.originals)
    uow.commit.assert_not_called()
    uow.strategy.command.assert_called_once_with(
        saved.current.report_id, None, "inspect"
    )


@pytest.mark.parametrize("change", ["owner", "original", "retention", "cleanup"])
def test_service_rejects_changed_or_expired_b(saved: ModelOwner, change: str) -> None:
    uow = unit(saved)
    owner, now = saved.operation.owner, saved.clock
    expected: type[Exception] = ResearchCostUnavailable
    if change == "owner":
        owner = UUID(int=909)
    elif change == "original":
        uow.automatic_reports.read_active_snapshot.side_effect = None
        captured = uow.automatic_reports.read_active_snapshot.return_value
        captured.validate.return_value = SimpleNamespace(
            report_json_bytes=b"changed original"
        )
    elif change == "retention":
        retained_until = saved.current.plan.profiles[0].retention_until
        assert retained_until is not None
        now = retained_until
        expected = ValueError
    else:
        uow.rollback.side_effect = RuntimeError("Synthetic cleanup failure.")
        expected = RuntimeError
    with pytest.raises(expected):
        OwnedStrategyService(Mock(return_value=uow), clock=lambda: now).read(
            owner, saved.current.report_id
        )
    uow.commit.assert_not_called()


def context(saved: ModelOwner) -> SafeAuthenticatedSessionContext:
    return SafeAuthenticatedSessionContext(
        user_id=saved.operation.owner,
        user_role="user",
        session_id=UUID(int=455),
        created_at=saved.clock,
        last_seen_at=saved.clock,
        idle_expires_at=saved.clock + timedelta(minutes=5),
        absolute_expires_at=saved.clock + timedelta(hours=1),
        credential_digest=b"s" * 32,
    )


def runtime(saved: ModelOwner) -> Mock:
    result = Mock(spec=BffReportHistoryRuntime)
    result.config.expected_origin = "https://reports.example.test"
    result.authentication.session.current_session.resolve.return_value = (
        CurrentSessionResolution("authenticated", "retain_cookie", context(saved))
    )
    result.strategy.service = OwnedStrategyService(
        lambda _: unit(saved), clock=lambda: saved.clock
    )
    result.strategy.service.available_plan = Mock(return_value=None)
    result.strategy.service.read = Mock(wraps=result.strategy.service.read)
    result.reports.read.return_value = SimpleNamespace(
        report_json_bytes=saved.originals[saved.current.report_id]
    )
    result.strategy.news = None
    result.pdf_clock.return_value = saved.clock
    return result


def test_bff_returns_v2_with_current_custody_check_and_no_execution(
    saved: ModelOwner,
) -> None:
    owner = runtime(saved)
    with authorization_scope(None):
        response = bff_strategy._strategy(
            owner, Mock(), saved.current.report_id, None, threading.Event()
        )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = json.loads(bytes(response.body))["data"]
    assert data["analysis"]["version"] == "strategy-reader-v2"
    assert data["analysis"]["history_figures"]
    assert data["execution_available"] is False
    calls = owner.authentication.session.current_session.resolve.call_args_list
    assert [call.kwargs["business_activity"] for call in calls] == [True, False]
    expected = (saved.operation.owner, saved.current.report_id)
    owner.reports.read.assert_called_once_with(*expected)
    owner.strategy.service.read.assert_called_once_with(*expected)
    owner.strategy.execute.assert_not_called()


@pytest.mark.parametrize("change", ["session", "denied", "retention", "original"])
def test_bff_rechecks_authorization_and_retention_before_release(
    saved: ModelOwner, change: str
) -> None:
    owner = runtime(saved)
    current = context(saved)
    first = CurrentSessionResolution("authenticated", "retain_cookie", current)
    second = (
        CurrentSessionResolution("invalid_session", "clear_cookie", None)
        if change == "denied"
        else CurrentSessionResolution(
            "authenticated",
            "retain_cookie",
            replace(current, session_id=UUID(int=456)),
        )
    )
    expected = 401
    if change == "original":
        owner.reports.read.return_value = SimpleNamespace(
            report_json_bytes=b"earlier authorized original"
        )
        expected = 503
    elif change == "retention":
        owner.pdf_clock.return_value = saved.current.plan.profiles[0].retention_until
        expected = 503
    else:
        owner.authentication.session.current_session.resolve.side_effect = [
            first,
            second,
        ]
    with authorization_scope(None):
        response = bff_strategy._strategy(
            owner, Mock(), saved.current.report_id, None, threading.Event()
        )
    assert response.status_code == expected
    if change in {"session", "denied"}:
        owner.strategy.service.read.assert_not_called()
    assert b"strategy-reader-v2" not in bytes(response.body)
    owner.strategy.execute.assert_not_called()


@pytest.mark.parametrize(
    "change", ["none", "retention", "receipt", "session", "cancel"]
)
def test_pdf_releases_complete_b_only_while_binding_and_custody_remain_current(
    saved: ModelOwner, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    assert saved.model is not None
    owner = runtime(saved)
    current = context(saved)
    owner.authentication.session.mutation_guard.authorize.return_value = (
        SessionMutationAuthorizationResult("authorized", "retain_cookie", current)
    )
    raw = saved.originals[saved.current.report_id]
    original = JointReportExport.model_validate_json(raw)
    owner.reports.read.return_value = SimpleNamespace(
        report_json_bytes=raw, report_markdown_bytes=b"Synthetic original"
    )
    owner.translation = None
    owner.config = SimpleNamespace(expected_origin="https://reports.example.test")
    owner.saved_visual = None
    owner.strategy.commercial = None
    owner.pdf = MagicMock()
    owner.strategy.service.read = Mock(
        return_value=StrategyView(
            raw,
            snapshot(saved).validate(
                saved.current.report_id, saved.model, now=saved.clock
            ),
            saved.model,
            saved.model,
        )
    )
    monkeypatch.setattr(
        bff_report_pdf,
        "report_detail",
        lambda *_: SimpleNamespace(json_export=original),
    )
    analysis = owner.strategy.service.read.return_value.saved
    assert isinstance(analysis, SavedCompetition)
    cancelled = threading.Event()
    captured: list[object] = []

    def render(publication: object, *_: object, **__: object) -> bytes:
        captured.append(publication)
        if change == "retention":
            owner.pdf_clock.return_value = saved.current.plan.profiles[
                0
            ].retention_until
        elif change == "receipt":
            prior = owner.strategy.service.read.return_value
            owner.strategy.service.read.return_value = replace(
                prior, saved_receipt=None
            )
        elif change == "session":
            owner.authentication.session.mutation_guard.authorize.return_value = (
                SessionMutationAuthorizationResult(
                    "authorized",
                    "retain_cookie",
                    replace(current, session_id=UUID(int=456)),
                )
            )
        elif change == "cancel":
            cancelled.set()
        return b"%PDF-1.7 synthetic complete B"

    owner.pdf.render.side_effect = render
    with authorization_scope(None):
        response = bff_report_pdf._pdf(
            owner,
            Mock(),
            saved.current.report_id,
            cancelled,
            strategy_hash=analysis.analysis_sha256,
        )
    assert len(captured) == 1
    publication = captured[0]
    assert isinstance(publication, Publication)
    assert publication.template_version == "gamemarketlens-joint-a4-v42"
    assert original.descriptor.report_language is None
    assert publication.saved_evidence_url == (
        f"https://reports.example.test/reports/{saved.current.report_id}#evidence"
    )
    assert isinstance(publication.strategy, CompetitionPresentation)
    assert publication.strategy == present_strategy(analysis, now=saved.clock)
    assert publication.strategy.history_figures
    assert publication.strategy.discovery is not None
    assert len(publication.sections) == 14
    if change == "none":
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["x-gml-strategy-sha256"] == analysis.analysis_sha256
        assert response.headers["cache-control"] == "no-store"
        assert bytes(response.body).startswith(b"%PDF")
    else:
        assert response.status_code == (401 if change == "session" else 503)
        assert b"%PDF" not in bytes(response.body)
    owner.pdf.lease.assert_called_once_with(cancelled)
    owner.pdf.render.assert_called_once()
    owner.strategy.execute.assert_not_called()
