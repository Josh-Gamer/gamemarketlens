"""Private commercial delivery uses retained data and current session checks."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_commercial import read_commercial
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.storage.persistence_errors import PersistenceNotFoundError

if TYPE_CHECKING:
    from test_commercial_read_snapshot import capture
    from test_owned_audience import audience_capture
    from test_owned_commercial import unit
    from test_strategy_core import NOW
else:
    from tests.unit.test_commercial_read_snapshot import capture
    from tests.unit.test_owned_audience import audience_capture
    from tests.unit.test_owned_commercial import unit
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize(
    "scenario",
    [
        "saved",
        "audience",
        "old_schema",
        "no_strategy",
        "foreign",
        "deleted",
        "session",
        "unavailable",
        "unavailable_final",
        "denied",
        "disabled",
    ],
)
def test_bff_retained_commercial_read_and_release_protection(
    monkeypatch: pytest.MonkeyPatch, scenario: str
) -> None:
    if scenario == "audience":
        raw, stored, _ = audience_capture()
    else:
        raw, stored = capture(monkeypatch, comparison=False)

    first, last = unit(raw, stored), unit(raw, stored)
    context = SafeAuthenticatedSessionContext(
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
    runtime.authentication.session.current_session.resolve.return_value = (
        CurrentSessionResolution("authenticated", "retain_cookie", context)
    )
    runtime.strategy.commercial = OwnedCommercialService(
        Mock(side_effect=[first, last]), clock=lambda: NOW + timedelta(minutes=2)
    )
    protected = runtime.strategy
    runtime.reports.read.return_value = SimpleNamespace(report_json_bytes=raw)
    expected = 200
    if scenario == "old_schema":
        runtime.strategy.commercial = None
    elif scenario == "no_strategy":
        runtime.strategy = None
    elif scenario == "foreign":
        expected = 404
        first.automatic_reports.read_active_snapshot.side_effect = (
            PersistenceNotFoundError()
        )
    elif scenario == "deleted":
        expected = 404
        last.automatic_reports.read_active_snapshot.side_effect = (
            PersistenceNotFoundError()
        )
    elif scenario == "session":
        expected = 401
        runtime.authentication.session.current_session.resolve.side_effect = [
            CurrentSessionResolution("authenticated", "retain_cookie", context),
            CurrentSessionResolution(
                "authenticated",
                "retain_cookie",
                replace(context, session_id=UUID(int=456)),
            ),
        ]
    elif scenario in ("unavailable", "unavailable_final", "denied", "disabled"):
        expected = 401 if scenario in ("denied", "disabled") else 503
        initial = CurrentSessionResolution("authenticated", "retain_cookie", context)
        rejected = CurrentSessionResolution(
            "invalid_session"
            if scenario == "denied"
            else "account_unavailable"
            if scenario == "disabled"
            else "service_unavailable",
            "clear_cookie" if scenario in ("denied", "disabled") else "retain_cookie",
            None,
        )
        runtime.authentication.session.current_session.resolve.side_effect = (
            [initial, initial, rejected]
            if scenario == "unavailable_final"
            else [initial, rejected]
        )
    with authorization_scope(None):
        response = read_commercial(runtime, Mock(), stored.report_id)
    assert response.status_code == expected
    assert response.headers["cache-control"] == "no-store"
    body = json.loads(bytes(response.body))
    if expected == 200:
        data = body["data"]["commercial"]
        if scenario == "saved":
            assert data["version"] == "commercial-report-reader-v1"
            assert data["phases"][0]["state"] == "saved"
            assert "owner_user_id" not in json.dumps(data)
            assert "attempt_id" not in json.dumps(data)
        elif scenario == "audience":
            assert data["audience"]["state"] == "saved"
            assert data["audience"]["material"]["subjects"]
            assert all(p["state"] == "not_saved" for p in data["phases"])
            assert "authorization_reference" not in json.dumps(data)
        else:
            assert runtime.reports.read.call_count == 2
            assert data is None
    else:
        assert "commercial-report-reader-v1" not in str(body)
        if scenario in ("unavailable", "unavailable_final"):
            assert "set-cookie" not in response.headers
        elif scenario in ("session", "denied", "disabled"):
            assert "Max-Age=0" in response.headers["set-cookie"]
    protected.execute.assert_not_called()
    protected.client_factory.assert_not_called()
    protected.service.read.assert_not_called()
