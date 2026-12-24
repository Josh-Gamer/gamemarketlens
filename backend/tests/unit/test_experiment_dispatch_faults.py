"""Fault injection at the real bridge boundary with synthetic transactions."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from openai import APIConnectionError, APIStatusError, APITimeoutError
from sqlalchemy.exc import OperationalError
from starlette.responses import Response

from game_market_intel.api.bff_quality_study import quality_study_request
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationRequestMetadata,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    compare,
)
from game_market_intel.services import experiment_linked_worker as linked
from game_market_intel.services.experiment_bridge import Bridge, Transaction
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_timing import monitor, stop_cause
from game_market_intel.services.experiment_transmission import ContactWindow
from game_market_intel.storage.postgresql import unit_of_work as uow
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)

if TYPE_CHECKING:
    from test_experiment_bridge import NOW, service
    from test_experiment_dispatch_diagnostics import _Port
    from test_experiment_fresh_run import setup as fresh_runner
    from test_experiment_progress import POLICY
    from test_experiment_transmission import Server

    from game_market_intel.research_reports.quality_pair.content import Row
    from game_market_intel.services.experiment_observation import Observation
else:
    from tests.unit.test_experiment_bridge import NOW, service
    from tests.unit.test_experiment_dispatch_diagnostics import _Port
    from tests.unit.test_experiment_fresh_run import setup as fresh_runner
    from tests.unit.test_experiment_progress import POLICY
    from tests.unit.test_experiment_transmission import Server

_PRIVATE = "untrusted-private-error"


class _Driver(Exception):
    sqlstate = "55P03"


@pytest.mark.parametrize(
    ("fault", "failed", "last_read", "write"),
    [
        ("stale_lease", "confirm_auth", "confirm_auth", "issue"),
        ("database", "confirm", "confirm_auth", "issue"),
        ("stale", "fence", "fence_auth", "confirm"),
        ("wrong_cost", "settle_readback", "settle_readback", "settle"),
    ],
)
def test_read_commit_never_replaces_a_write_ack(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fault: str,
    failed: str,
    last_read: str,
    write: str,
) -> None:
    bridge, _, transactions = service()
    monkeypatch.setattr(EvaluationStore, "apply", Mock(return_value=True))
    server = _Port(fault)
    authorize, receipt, complete = server.authorize, server.receipt, server.complete

    def check() -> None:
        bridge.apply("authorized")
        authorize()

    def match(key: UUID, result: Observation, final: str | None) -> object:
        bridge.apply("matches")
        return receipt(key, result, final)

    def settle(action: Action, key: UUID, bill: Row, answer: bytes) -> str:
        bridge.apply("complete")
        return complete(action, key, bill, answer)

    monkeypatch.setattr(server, "authorize", check)
    monkeypatch.setattr(server, "receipt", match)
    monkeypatch.setattr(server, "complete", settle)
    assert server.invoke(server.action) == "unknown"
    (message,) = caplog.messages
    assert f"first_stop=model_{failed} " in message
    assert f"last_tx_ack=model_{last_read} last_write_ack=model_{write}" in message
    assert transactions and all(tx.commit.call_count == 1 for tx in transactions)
    assert server.calls == (["POST"] if fault == "wrong_cost" else [])
    assert len(server.read().steps[0].ledger.postings) == (2 if server.calls else 1)


@pytest.mark.parametrize("cleanup", ["rollback", "close"])
def test_entry_cleanup_does_not_erase_session_refusal(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, cleanup: str
) -> None:
    bridge, _, _ = service()
    factory = Mock(spec=AuthenticatedPostgresqlSessionFactory)
    session = factory.return_value
    getattr(session, cleanup).side_effect = OperationalError(
        _PRIVATE, (_PRIVATE,), _Driver(_PRIVATE)
    )
    monkeypatch.setattr(
        uow,
        "bind_transaction_authorization",
        Mock(side_effect=SessionAuthorizationRequired()),
    )
    bridge = replace(
        bridge,
        factory=lambda owner: uow.PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner
        ),
    )
    server = _Port()
    monkeypatch.setattr(server, "authorize", lambda: bridge.apply("authorized"))
    assert server.invoke(server.action) == "unknown"
    (message,) = caplog.messages
    assert "first_stop=model_auth detail=session_entry reason=session" in message
    assert "stage=model_unit cause=session commit=not_attempted" in message
    assert "secondary=unavailable" in message and "55P03" not in message
    session.rollback.assert_called_once()
    session.close.assert_called_once()
    session.commit.assert_not_called()
    assert not server.issued and not server.calls and _PRIVATE not in message


@pytest.mark.parametrize("poll", [False, True])
@pytest.mark.parametrize(
    "cause", ["timeout", "connection", "provider_status", "unknown"]
)
def test_sdk_and_lookup_diagnostics_do_not_authorize_retry(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    poll: bool,
    cause: str,
) -> None:
    server = _Port("pending")
    action = server.action
    if poll:
        assert server.invoke(action) == "pending"
        bound = compare(server.read(), action.proposal, POLICY)
        assert isinstance(bound, Action)
        action = bound
        server.s.now += timedelta(seconds=3)

    def fail(request: httpx.Request) -> None:
        server.calls.append(request.method)
        if cause == "timeout":
            raise APITimeoutError(request=request)
        if cause == "connection":
            raise APIConnectionError(request=request, message=_PRIVATE)
        if cause == "provider_status":
            raise APIStatusError(
                _PRIVATE, response=httpx.Response(503, request=request), body=_PRIVATE
            )
        raise RuntimeError(_PRIVATE)

    monkeypatch.setattr(server, "handle", fail)
    assert server.invoke(action, int(poll)) == "unknown"
    (message,) = caplog.messages
    assert f"stage=model_wire cause={cause} " in message
    assert "last_write_ack=model_confirm" in message and _PRIVATE not in message
    assert server.calls == (["POST", "GET"] if poll else ["POST"])
    assert len(server.read().steps[0].ledger.postings) == 1


@pytest.mark.parametrize(
    ("fault", "cause"),
    [
        ("source", "review_expired"),
        ("source_lease", "lease_expired"),
        ("binding", "permission"),
        ("continuation", "review_expired"),
        ("lease", "lease_expired"),
    ],
)
def test_fresh_and_final_authorization_use_exact_deadline_evidence(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fault: str,
    cause: str,
) -> None:
    run, slots, wires = fresh_runner(monkeypatch)
    if fault == "source_lease":
        run.sources = replace(run.sources, until=run.worker.lease.until)
        run.sources.evidence.observed.expires = run.sources.until
        monkeypatch.setattr(
            run.sources.evidence.current.prior, "until", run.sources.until
        )
    until = run.sources.until
    clock = [run.worker.bridge.clock()]
    bridge = replace(run.worker.bridge, clock=lambda: clock[0])
    run.worker = replace(run.worker, bridge=bridge)
    server = _Port()
    step = Mock(spec=Action, head=run.sources.journal.head, kind="reserved")
    step.proposal = Mock(
        sample=bridge.registration.targets[1].sample, slot=1, position=1
    )
    monkeypatch.setattr(linked, "attempt", Mock(return_value=0))

    def active(*args: object) -> None:
        clock[0] = run.worker.lease.until

    def dispatch(*args: object, **kwargs: object) -> str:
        clock[0] = until if fault != "lease" else clock[0]
        if fault == "binding":
            run.sources = replace(run.sources, previous=())
        monkeypatch.setattr(server, "authorize", kwargs["check"])
        return server.invoke(server.action)

    monkeypatch.setattr(Confirmations, "active", active)
    monkeypatch.setattr(linked, "dispatch", dispatch)
    outcome = linked.perform(
        run.worker,
        Mock(),
        run.client,
        run.snapshot,
        replace(run.sources.journal, steps=server.read().steps),
        Mock(),
        run.worker.lease.until if fault == "lease" else until,
        Mock() if fault == "continuation" else run.check,
        Mock(return_value=step),
        Mock(),
    )
    assert outcome == "unknown"
    (message,) = caplog.messages
    assert f"stage=model_auth cause={cause} " in message
    assert not slots and not wires and not server.issued and not server.calls


@pytest.mark.parametrize(
    ("fault", "stage", "cause", "commit", "later"),
    [
        ("lease", "before_sql", "lease_margin", "not_attempted", "none"),
        ("masked", "model_sql", "lock_unavailable", "not_attempted", "connection"),
        ("cancel", "model_sql", "lock_unavailable", "not_attempted", "cancelled"),
        ("commit", "model_commit", "timeout", "unknown", "connection"),
        ("postcheck", "model_commit_check", "review_expired", "ack", "none"),
        ("close", "model_unit", "connection", "ack", "none"),
    ],
)
def test_real_bridge_first_failure(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    fault: str,
    stage: str,
    cause: str,
    commit: str,
    later: str,
) -> None:
    original, sessions, transactions = service()
    server = Server()
    audit = NOW + timedelta(seconds=30)
    end = NOW + timedelta(minutes=2)
    lease = NOW + timedelta(seconds=2) if fault == "lease" else end
    window = ContactWindow(NOW, audit, lease, end, None)
    clock = [NOW]

    @contextmanager
    def factory(owner: UUID) -> Iterator[Transaction]:
        with original.factory(owner) as tx:
            if fault == "commit":
                transactions[-1].commit.side_effect = TimeoutError(_PRIVATE)
            try:
                yield tx
            finally:
                if fault == "cancel":
                    stop_cause("revoked")
                    raise asyncio.CancelledError(_PRIVATE) from None
                if fault in ("masked", "commit", "close"):
                    raise ConnectionResetError(_PRIVATE) from None
                if fault == "postcheck":
                    clock[0] = audit

    gate = Mock()
    gate.check.return_value = audit
    bridge = replace(
        original,
        factory=factory,
        registration=original.registration.model_copy(update={"continuation": Mock()}),
        reference_gate=gate,
        clock=lambda: clock[0],
    )
    monkeypatch.setattr(Bridge, "current", Mock())
    sql = Mock(return_value="a" * 64)
    if fault in ("masked", "cancel"):
        sql.side_effect = OperationalError(_PRIVATE, (_PRIVATE,), _Driver(_PRIVATE))
    monkeypatch.setattr(EvaluationStore, "apply", sql)

    def issue(action: Action, attempt: int, identifier: UUID) -> str:
        bridge.apply("contact", reviewed=action, contact=window)
        raise AssertionError("not reached")

    monkeypatch.setattr(server, "issue", issue)
    if fault == "cancel":
        with pytest.raises(asyncio.CancelledError):
            server.invoke(server.action)
    else:
        assert server.invoke(server.action) == "unknown"
    assert not server.calls and len(sessions) == 1
    assert sql.call_count == int(fault != "lease")
    assert transactions[0].commit.call_count == int(commit != "not_attempted")
    (message,) = caplog.messages
    assert "last_ok=model_issue_auth first_stop=model_issue" in message
    assert f"stage={stage} cause={cause} commit={commit}" in message
    assert f"secondary={later}" in message
    assert ("sqlstate=55P03" in message) == (fault in ("masked", "cancel"))
    assert _PRIVATE not in message and caplog.records[0].exc_info is None


def test_scoped_reference_and_positive_revocation_only(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    server = Server()
    reference = str(uuid4())
    explicit = False

    def deny() -> None:
        if explicit:
            stop_cause("revoked")
        raise PermissionError(_PRIVATE)

    monkeypatch.setattr(server, "authorize", deny)
    with monitor(lambda rows: None, request_id=reference):
        with monitor(lambda rows: None, request_id=_PRIVATE):
            assert server.invoke(server.action) == "unknown"
        explicit = True
        assert server.invoke(server.action) == "unknown"
    assert server.invoke(server.action) == "unknown"
    denied, revoked, outer = caplog.messages
    assert "request_id=None" in denied and "cause=permission " in denied
    assert f"request_id={reference}" in revoked and "cause=revoked " in revoked
    assert "request_id=None" in outer
    assert _PRIVATE not in caplog.text and not server.issued and not server.calls


@pytest.mark.parametrize(
    ("fault", "cause", "last_ack"),
    [
        ("authority", "binding_mismatch", "model_confirm"),
        ("other_head", "binding_mismatch", "model_issue"),
        ("stale", "deadline_margin", "model_confirm"),
        ("stale_lease", "permission", "model_issue"),
    ],
)
def test_binding_or_deadline_retains_prior_ack(
    caplog: pytest.LogCaptureFixture, fault: str, cause: str, last_ack: str
) -> None:
    server = _Port(fault)
    assert server.invoke(server.action) == "unknown"
    (message,) = caplog.messages
    assert f"cause={cause} commit=unobserved " in message
    assert f"last_tx_ack={last_ack} last_write_ack={last_ack}" in message
    assert not server.calls and len(server.issued) == 1


@pytest.mark.parametrize("method", ["append", "record"])
def test_failed_diagnostic_cannot_change_commit_or_mask_cancel(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, method: str
) -> None:
    from game_market_intel.services import experiment_transmission
    from game_market_intel.services.experiment_timing import Timing

    failed = Mock(side_effect=RuntimeError(_PRIVATE))
    monkeypatch.setattr(Timing, method, failed)
    monkeypatch.setattr(experiment_transmission, "database_failure_state", failed)

    api = _Port("database")
    assert api.invoke(api.action) == "unknown"
    assert len(api.issued) == 1 and not api.confirmed and not api.calls
    (message,) = caplog.messages
    assert "first_stop=model_confirm detail=model_sql" in message
    assert "stage=model_sql cause=unknown commit=not_attempted" in message

    cancelled = _Port("cancel")
    with pytest.raises(asyncio.CancelledError):
        cancelled.invoke(cancelled.action)
    assert "reason=cancelled" in caplog.messages[-1]
    assert not cancelled.confirmed and not cancelled.calls

    ok = _Port()
    assert ok.invoke(ok.action) == "answered"
    assert ok.calls == ["POST"] and len(ok.read().steps[0].ledger.postings) == 2

    stale = _Port("stale")
    assert stale.invoke(stale.action) == "unknown"
    assert "first_stop=model_fence" in caplog.messages[-1]
    assert "cause=deadline_margin" in caplog.messages[-1]
    assert not stale.calls and len(stale.issued) == 1
    assert len(caplog.messages) == 3
    assert _PRIVATE not in caplog.text


@pytest.mark.parametrize(
    ("denial", "cause"),
    [
        (
            SessionMutationAuthorizationResult("anonymous", "no_cookie_action", None),
            "session",
        ),
        (
            SessionMutationAuthorizationResult("invalid_session", "clear_cookie", None),
            "session",
        ),
        (
            SessionMutationAuthorizationResult("rejected", "retain_cookie", None),
            "permission",
        ),
        (
            SessionMutationAuthorizationResult(
                "service_unavailable", "retain_cookie", None
            ),
            "unavailable",
        ),
        (
            SessionMutationAuthorizationResult(
                "not_applicable", "no_cookie_action", None
            ),
            "unknown",
        ),
    ],
)
def test_actual_guard_recheck_after_registration(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    denial: SessionMutationAuthorizationResult,
    cause: str,
) -> None:
    app = FastAPI()
    runtime = Mock()
    server = _Port()
    context = SafeAuthenticatedSessionContext(
        uuid4(),
        "user",
        uuid4(),
        NOW,
        NOW,
        NOW + timedelta(minutes=5),
        NOW + timedelta(hours=1),
    )
    allowed = SessionMutationAuthorizationResult("authorized", "retain_cookie", context)
    guard = runtime.authentication.session.mutation_guard.authorize
    guard.side_effect = [allowed, allowed, allowed, denial]
    metadata = SessionMutationRequestMetadata(
        "POST", None, None, None, "application/json", _PRIVATE, _PRIVATE, uuid4()
    )

    def handle(
        command: object,
        user: UUID,
        session: UUID,
        verify: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> dict[str, str]:
        monkeypatch.setattr(server, "authorize", verify)
        return {"status": server.invoke(server.action)}

    runtime.strategy.controlled_study.handle.side_effect = handle

    @app.post("/api/v1/quality-study")
    async def endpoint(request: Request) -> Response:
        return await quality_study_request(
            request, runtime, metadata, int(request.headers["content-length"])
        )

    reference = str(uuid4())
    receipts: list[str] = []
    with TestClient(RequestDiagnostics(app, receipts.append)) as client:
        response = client.post(
            "/api/v1/quality-study",
            json={
                "experiment": "controlled-pair-v1",
                "action": "advance",
                "ticket": str(uuid4()),
                "expected": "b" * 64,
                "registration": "a" * 64,
            },
            headers={"X-GML-Request-Id": reference, "X-GML-Error-Class": "revoked"},
        )
    assert response.status_code == 200
    assert response.json()["data"] == {"status": "unknown"}
    assert response.headers["x-gml-request-id"] == reference
    assert "x-gml-error-class" not in response.headers
    assert guard.call_count == 4 and len(server.issued) == 1
    assert not server.confirmed and not server.calls
    (message,) = [m for m in caplog.messages if m.startswith("study_model_stop")]
    assert "last_ok=model_issue_check first_stop=model_confirm_auth" in message
    assert f"stage=model_confirm_auth cause={cause}" in message
    assert "commit=unobserved last_tx_ack=model_issue" in message
    assert "last_write_ack=model_issue secondary=none" in message
    assert f"request_id={reference}" in message and "revoked" not in message
    if cause != "unknown":
        assert f"reason={cause} " in message
    for hidden in (_PRIVATE, str(context.session_id), str(context.user_id)):
        assert hidden not in message + response.text + "".join(receipts)
