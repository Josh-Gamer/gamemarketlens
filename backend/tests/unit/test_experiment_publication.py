"""Exercise the protected release adapter with private synthetic first editions."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import Mock, call

import pytest

from game_market_intel.api import bff_study_publication as api
from game_market_intel.publication.engine import PdfEngine
from game_market_intel.services.experiment_publication import Selection, select

if TYPE_CHECKING:
    from test_experiment_delivery import fixture
else:
    from tests.unit.test_experiment_delivery import fixture


def test_only_closed_reading_and_exact_pdf_commands() -> None:
    fields = dict(
        experiment="controlled-pair-v1",
        view="reading",
        registration="a" * 64,
        expected="b" * 64,
        lane="1",
        arm="baseline",
        language="zh-CN",
    )
    selection = Selection.model_validate(fields)
    for extra in (
        dict(lane="0"),
        dict(lane="01"),
        dict(lane="65"),
        dict(lane=1),
        dict(view="pdf"),
        dict(view="raw"),
        dict(edition_sha256=None),
        dict(edition_sha256="c" * 64),
        dict(language="all"),
        dict(action="read"),
        dict(owner="sentinel"),
        dict(redelivery=True),
        dict(arm="automatic"),
    ):
        with pytest.raises(ValueError):
            Selection.model_validate(fields | extra)
    missing = Mock()
    missing.bridge.approval.scope.seal = "d" * 64
    with pytest.raises(PermissionError):
        select(missing, selection)
    missing.read.assert_not_called()


def test_private_projection_and_render_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    pair = fixture(partial=True)
    visible = pair.result.delivery.first_visible
    assert visible and visible.state == "partial"
    session = datetime.now(UTC) + timedelta(minutes=4)
    runtime = Mock()
    runtime.pdf = PdfEngine()
    runtime.pdf_clock.side_effect = lambda: datetime.now(UTC)
    edition = Mock()
    edition.bridge.approval.scope.owner = pair.run.grant.owner
    edition.closes = edition.check.return_value = session + timedelta(seconds=30)
    edition.canonical = pair.canonical
    resolve = Mock(return_value=edition)
    monkeypatch.setattr(api, "select", resolve)
    guard = Mock()
    owner = Mock()
    try:
        for row in (*pair.baseline, *visible.readings):
            edition.reading = row
            edition.check.reset_mock()
            request = Selection(
                experiment="controlled-pair-v1",
                registration="a" * 64,
                lane="1",
                expected="b" * 64,
                view="reading",
                arm=row.arm,
                language=row.language,
            )
            reply = api.deliver(runtime, owner, request, guard, Event(), session)
            assert reply.headers["cache-control"] == "no-store"
            assert reply.headers["X-GML-Study-Position"] == request.expected
            assert reply.headers["X-GML-Study-Lane"] == request.lane
            assert reply.headers["X-GML-Reviewed-Edition"] == row.edition_sha256
            body = json.loads(bytes(reply.body))
            assert body["expires_at"] == session.isoformat()
            assert body["data"] == row.model_dump(mode="json")
            assert row.evidence
            pdf = Selection.model_validate(
                request.model_dump(exclude_unset=True)
                | dict(view="pdf", edition_sha256=row.edition_sha256)
            )
            response = api.deliver(runtime, owner, pdf, guard, Event(), session)
            assert response.status_code == 200
            content = bytes(response.body)
            assert content.startswith(b"%PDF-")
            assert response.headers["X-GML-PDF-SHA256"] == sha256(content).hexdigest()
            assert response.headers["X-GML-Reviewed-Edition"] == row.edition_sha256
            assert response.headers["Content-Length"] == str(len(content))
            assert response.headers["cache-control"] == "no-store"
            assert edition.check.call_args_list == [
                call("view"),
                call("claim"),
                call("confirm"),
            ]
        cancel = Event()
        cancel.set()
        resolve.reset_mock()
        with pytest.raises(PermissionError):
            api.deliver(runtime, owner, request, guard, cancel, session)
        with pytest.raises(PermissionError):
            api.deliver(
                runtime,
                owner,
                request,
                guard,
                Event(),
                datetime.now(UTC) - timedelta(seconds=1),
            )
        resolve.assert_not_called()
        edition.check.side_effect = [edition.closes, PermissionError()]
        with pytest.raises(PermissionError):
            api.deliver(runtime, owner, pdf, guard, Event(), session)
    finally:
        runtime.pdf.close()
