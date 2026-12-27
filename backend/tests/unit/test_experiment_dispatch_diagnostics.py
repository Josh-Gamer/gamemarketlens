"""Local contact outcomes are diagnostic only. Synthetic ports own all effects."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import patch
from uuid import UUID

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.services.experiment_timing import monitor, transaction
from game_market_intel.services.experiment_transmission import Confirmation

if TYPE_CHECKING:
    from test_experiment_progress import POLICY
    from test_experiment_transmission import Server
else:
    from tests.unit.test_experiment_progress import POLICY
    from tests.unit.test_experiment_transmission import Server

_PRIVATE = "untrusted-private-payload"


class _Driver(Exception):
    sqlstate = "55P03"


class _Port(Server):
    """Keep the synthetic journal independent of acknowledgement delivery."""

    confirmed = False

    def issue(self, action: Action, attempt: int, identifier: UUID) -> str:
        if self.fault == "precommit":
            with transaction("precommit"):
                raise PermissionError(_PRIVATE)
        with transaction("model_commit"):
            head = super().issue(action, attempt, identifier)
        if self.fault == "postcommit":
            raise SessionAuthorizationRequired()
        return head

    def read(self) -> Journal:
        book = super().read()
        if self.issued:
            if self.fault == "disconnect":
                raise ConnectionResetError(_PRIVATE)
            if self.fault == "other_head":
                return replace(book, head="c" * 64)
        return book

    def authorize(self) -> None:
        super().authorize()
        if self.grants == 3:
            if self.fault == "stale_lease":
                raise PermissionError(_PRIVATE)
            if self.fault == "cancel":
                raise asyncio.CancelledError(_PRIVATE)

    def confirm(self, action: Action, attempt: int, identifier: UUID) -> Confirmation:
        if self.fault == "database":
            with transaction("model_sql"):
                exc = OperationalError(_PRIVATE, (_PRIVATE,), _Driver(_PRIVATE))
                raise RuntimeError(_PRIVATE) from exc
        check = super().confirm(action, attempt, identifier)
        with transaction("model_commit"):
            self.confirmed = True
            if self.fault == "lost_ack":
                raise ConnectionAbortedError(_PRIVATE)
        return check

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert self.confirmed
        response = super().handle(request)
        if self.fault == "usage":
            return httpx.Response(200, json={**response.json(), "usage": None})
        return response


@pytest.mark.parametrize(
    ("fault", "last", "stop", "detail", "reason", "confirmed"),
    [
        ("precommit", "issue_auth", "issue", "precommit", "permission", False),
        ("commit", "issue_auth", "issue", "commit_unknown", "timeout", False),
        ("postcommit", "issue_auth", "issue", "commit_ack", "session", False),
        ("disconnect", "issue", "issue_readback", "none", "connection", False),
        ("other_head", "issue_readback", "issue_check", "none", "validation", False),
        ("stale_lease", "issue_check", "confirm_auth", "none", "permission", False),
        ("database", "confirm_auth", "confirm", "model_sql", "failed", False),
        ("lost_ack", "confirm_auth", "confirm", "commit_unknown", "connection", True),
        ("authority", "confirm", "confirm_check", "none", "validation", True),
        ("revoked", "confirm_check", "fence_auth", "none", "validation", True),
        ("stale", "fence_auth", "fence", "none", "validation", True),
    ],
)
def test_registered_is_not_sent(
    fault: str,
    last: str,
    stop: str,
    detail: str,
    reason: str,
    confirmed: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    api = _Port(fault)
    receipts: list[str] = []
    with monitor(BffResearchObservation(receipts.append).study_timing):
        assert api.invoke(api.action) == "unknown"
    assert api.confirmed is confirmed and not api.calls
    (message,) = caplog.messages
    assert f"last_ok=model_{last} first_stop=model_{stop}" in message
    assert f"detail={detail} reason={reason}" in message
    if fault == "database":
        assert "database=lock_unavailable sqlstate=55P03" in message
    else:
        assert "database=None sqlstate=None" in message
    (receipt,) = receipts
    phases = [phase for _, phase, _, _ in json.loads(receipt)["samples"]]
    assert phases.count("model_reservation") == phases.count("model_issue") == 1
    assert phases[-2:] == [f"model_{stop}", "model_turn"]
    assert "model_wire" not in phases
    operation = str(api.action.proposal.operation)
    for private in (_PRIVATE, operation, *map(str, api.issued)):
        assert private not in message + receipt
    assert caplog.records[0].exc_info is None

    api.fault = ""
    book = api.read()
    assert len(book.steps[0].ledger.postings) == 1
    if fault == "precommit":
        assert not api.issued and book.steps[0].state == "reserved"
    else:
        assert book.steps[0].state == "unknown"
        assert api.invoke(api.action) == "unknown"
        assert api.read() == book and len(api.issued) == 1 and not api.calls


@pytest.mark.parametrize(
    ("primary", "label"),
    [
        ("canceling statement due to statement timeout", "statement_timeout"),
        ("canceling statement due to user request", "query_cancelled_by_request"),
        (_PRIVATE, "query_cancelled"),
    ],
)
def test_confirm_cancellation_preserves_evidence_and_blocks_replay(
    primary: str,
    label: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(_Driver, "sqlstate", "57014")
    diagnostic = SimpleNamespace(message_primary=primary)
    monkeypatch.setattr(_Driver, "diag", diagnostic, raising=False)
    api = _Port("database")
    assert api.invoke(api.action) == "unknown"
    (message,) = caplog.messages
    assert "first_stop=model_confirm detail=model_sql" in message
    assert f"database={label} sqlstate=57014" in message
    assert primary not in message and _PRIVATE not in message
    book = api.read()
    assert book.steps[0].state == "unknown" and len(book.steps[0].ledger.postings) == 1
    api.fault = ""
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and len(api.issued) == 1
    assert not api.confirmed and not api.calls


@pytest.mark.parametrize(
    ("fault", "last", "stop", "state"),
    [
        ("timeout", "fence", "wire", "unknown"),
        ("seen", "result", "seen", "bound"),
        ("usage", "seen", "status", "bound"),
        ("lost_proof", "seen", "seen_readback", "bound"),
        ("settle", "settle_prepare", "settle", "done"),
        ("wrong_cost", "settle", "settle_readback", "done"),
    ],
)
def test_wire_binding_and_settlement_are_separate(
    fault: str, last: str, stop: str, state: str, caplog: pytest.LogCaptureFixture
) -> None:
    api = _Port(fault)
    assert api.invoke(api.action) == "unknown"
    (message,) = caplog.messages
    assert f"last_ok=model_{last} first_stop=model_{stop}" in message
    assert "resp_synthetic" not in message and "synthetic private" not in message
    book = api.read()
    assert book.steps[0].state == state
    assert len(book.steps[0].ledger.postings) == (2 if state == "done" else 1)
    assert api.invoke(api.action) == "unknown"
    assert api.read() == book and api.calls == ["POST"]


def test_foreign_poll_result_is_not_a_new_create(
    caplog: pytest.LogCaptureFixture,
) -> None:
    api = _Port("foreign")
    assert api.invoke(api.action) == "pending"
    assert not caplog.messages
    active = compare(api.read(), api.action.proposal, POLICY)
    assert isinstance(active, Action) and active.kind == "bound"
    api.s.now += timedelta(seconds=3)
    assert api.invoke(active, 1) == "unknown"
    (message,) = caplog.messages
    assert "contact=poll last_ok=model_wire first_stop=model_result" in message
    assert "resp_other" not in message and api.calls == ["POST", "GET"]
    assert api.read().steps[0].state == "bound"


def test_cancellation_propagates_even_when_logging_fails() -> None:
    api = _Port("cancel")
    with patch("logging.Logger.warning", side_effect=RuntimeError(_PRIVATE)):
        with pytest.raises(asyncio.CancelledError):
            api.invoke(api.action)
        assert api.invoke(api.action) == "unknown"
    assert not api.confirmed and not api.calls and len(api.issued) == 1


def test_one_timing_per_step_and_no_exception_for_invalid_content(
    caplog: pytest.LogCaptureFixture,
) -> None:
    api = _Port("malformed")
    receipts: list[str] = []
    with monitor(BffResearchObservation(receipts.append).study_timing):
        assert api.invoke(api.action) == "invalid"
    assert not caplog.messages and api.calls == ["POST"]
    (receipt,) = receipts
    phases = [phase for _, phase, _, _ in json.loads(receipt)["samples"]]
    assert phases == [
        "model_auth",
        "model_read",
        "model_reservation",
        "model_request",
        "model_issue_auth",
        "model_commit",
        "model_issue",
        "model_issue_readback",
        "model_issue_check",
        "model_confirm_auth",
        "model_commit",
        "model_confirm",
        "model_confirm_check",
        "model_fence_auth",
        "remaining_fence",
        "model_fence",
        "model_wire",
        "model_result",
        "model_seen",
        "model_seen_readback",
        "model_settle_prepare",
        "model_settle",
        "model_settle_readback",
        "model_turn",
    ]
    assert len(api.read().steps[0].ledger.postings) == 2
