"""The product cannot manufacture an observation or repeat an uncertain write."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from psycopg import Connection
from psycopg.errors import InsufficientPrivilege
from sqlalchemy.exc import DBAPIError

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_client_confirmation as client
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_exchange as port
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.api.bff_standing_wait import await_offer, channel
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.discovery_observation import (
    reset_discovery_observer,
    set_discovery_observer,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.cited_catalog import CONTRACT as CITED
from game_market_intel.storage.postgresql.continuation_catalog import (
    CONTRACT as CONTINUATION,
)
from game_market_intel.storage.postgresql.intake_catalog import CONTRACT
from game_market_intel.storage.postgresql.reviewed_catalog import CONTRACT as REVIEWED

INTAKE_VERSIONS = (CONTRACT, CONTINUATION, CITED, REVIEWED)
CLIENT_PROFILES = (
    "gml-security-v175-review-preparation",
    "gml-security-v176-observation-validity",
    "gml-security-v177-standing-final",
)

if TYPE_CHECKING:
    from test_standing_connection import Setup
    from test_standing_result import _response, _rows
else:
    from tests.unit.test_standing_connection import Setup
    from tests.unit.test_standing_result import _response, _rows


def fixture(patch: pytest.MonkeyPatch) -> tuple[Setup, port.Job, MagicMock]:
    s = Setup(patch)
    h = s.db
    s.host.contract = CONTRACT
    key = Key(h.proof, h.adapter.trial, h.adapter.build, h.parent, h.search)
    job = port.Job(
        s.controller,
        key,
        h.proof.session,
        h.now + timedelta(minutes=1),
        lambda: s.running,
    )
    session = MagicMock()
    db = session.return_value.__enter__.return_value
    db.scalar.side_effect = (1, True)
    patch.setattr(port, "Session", session)
    patch.setattr(port, "bind_transaction_authorization", MagicMock())
    return s, job, db


@pytest.mark.parametrize("contract", INTAKE_VERSIONS)
def test_product_projection_once(
    monkeypatch: pytest.MonkeyPatch, contract: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    result = NameResult(_response(*_rows()))
    with authorization_scope(s.db.proof):
        note = job.submit()
        with pytest.raises(Unconfirmed):
            job.submit()
        note.receive(pin("witness"), result)
        with pytest.raises(Unconfirmed):
            note.receive(pin("witness"), result)
    first, second = db.scalar.call_args_list
    assert first.args[1]["parent"] == second.args[1]["parent"] == s.db.parent
    key = job.request
    assert isinstance(key, Key)
    op = pin(["provider-draw-v1", s.controller.window.pin, str(key.draw)])
    assert second.args[1]["receipt"] == result.proof(op, key.name)
    assert s.db.search.game_name not in repr(db.scalar.call_args_list)


@pytest.mark.parametrize("phase", ["submit", "receive"])
@pytest.mark.parametrize("contract", INTAKE_VERSIONS)
def test_missing_commit_never_replays(
    monkeypatch: pytest.MonkeyPatch, phase: str, contract: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    with authorization_scope(s.db.proof):
        note = job.submit() if phase == "receive" else None
        db.begin.return_value.__exit__.side_effect = TimeoutError("private")
        for _ in range(2):
            with pytest.raises(Unconfirmed) as failure:
                if note is None:
                    job.submit()
                else:
                    note.receive(pin("witness"), NameResult(_response(*_rows())))
            assert failure.value.__context__ is None
    assert db.scalar.call_count == (1 if phase == "submit" else 2)


@pytest.mark.parametrize(
    "fault", ["account", "session", "expiry", "revoked", "legacy", "echo", "fence"]
)
def test_submit_requires_current_login_and_restrictions(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    s, job, db = fixture(monkeypatch)
    h = s.db
    proof = h.proof
    if fault == "account":
        proof = replace(proof, owner=uuid4())
    elif fault == "session":
        job = replace(job, session=uuid4())
    elif fault == "expiry":
        h.now = job.deadline
    elif fault == "revoked":
        s.running = False
    elif fault == "legacy":
        s.host.contract = h.adapter.contract
    elif fault == "echo":
        h.engine.echo = True
    else:
        monkeypatch.setattr(igdb_maintenance, "issuance", MagicMock())
    with authorization_scope(proof), pytest.raises(Unconfirmed):
        job.submit()
    assert db.scalar.call_count == 0
    db.begin.assert_not_called()


@pytest.mark.parametrize(
    ("fault", "phase", "boundary", "calls"),
    [
        ("rights", "bindings", "not_started", 0),
        ("init", "initialize", "entered", 0),
        ("missing", "submit_sql", "entered", 1),
        ("stale", "submit_sql", "entered", 1),
        ("unreadable", "submit_sql", "entered", 1),
        ("revoked", "precommit", "entered", 1),
        ("ack", "commit", "commit_unknown", 1),
        ("close", "close", "commit_returned", 1),
    ],
)
def test_first_submission_failure(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    phase: str,
    boundary: str,
    calls: int,
) -> None:
    s, job, db = fixture(monkeypatch)
    records: list[dict[str, object]] = []
    if fault == "rights":
        s.running = False
    elif fault == "init":
        monkeypatch.setattr(
            port, "bind_transaction_authorization", MagicMock(side_effect=TimeoutError)
        )
    elif fault in {"missing", "stale", "unreadable"}:
        message = (
            "Password safety verification unavailable."
            if fault == "stale"
            else "a private detail"
        )

        class DriverFailure(Exception):
            sqlstate = "P0002"
            diag = SimpleNamespace(message_primary=message)

        db.scalar.side_effect = DBAPIError("private", {}, DriverFailure())
        db.begin.return_value.__exit__.side_effect = RuntimeError("cleanup")
        if fault == "unreadable":
            monkeypatch.setattr(
                port, "database_failure_label", MagicMock(side_effect=TypeError)
            )
    elif fault == "revoked":
        job = replace(job, current=MagicMock(side_effect=[True, False]))
    elif fault == "ack":
        db.begin.return_value.__exit__.side_effect = TimeoutError("unknown")
    else:
        session: MagicMock = vars(port)["Session"]
        session.return_value.__exit__.side_effect = RuntimeError("cleanup")
    token = set_discovery_observer(records.append)
    try:
        with authorization_scope(s.db.proof):
            for _ in range(2):
                with pytest.raises(Unconfirmed) as refused:
                    job.submit()
                assert refused.value.__context__ is None
    finally:
        reset_discovery_observer(token)
    assert db.scalar.call_count == calls
    reason = {
        "rights": "unconfirmed",
        "init": "timeout",
        "revoked": "unconfirmed",
        "ack": "timeout",
        "close": "unexpected",
    }.get(fault, "database")
    assert records == [
        {
            "submit_stage": phase,
            "transaction": boundary,
            "reason": reason,
            "database": {
                "stale": "password_revalidation_unavailable",
                "missing": "required_record_unavailable",
            }.get(fault),
            "sqlstate": "P0002" if reason == "database" else None,
        }
    ]


@pytest.mark.parametrize(
    ("fault", "phase", "transaction"),
    [
        ("listen", "listen", "not_started"),
        ("late", "wait_budget", "submit_returned"),
        ("lost", "notification", "submit_returned"),
        ("close", "listener_close", "submit_returned"),
    ],
)
def test_listener_failure_cannot_resubmit(
    monkeypatch: pytest.MonkeyPatch, fault: str, phase: str, transaction: str
) -> None:
    s, job, db = fixture(monkeypatch)
    seen: list[dict[str, object]] = []
    peer = MagicMock(spec=Connection)
    socket = MagicMock()
    listener = socket.return_value.__enter__.return_value
    listener.connection.driver_connection = peer
    listener.in_transaction.return_value = False
    monkeypatch.setattr(s.db.engine, "connect", socket)
    remaining = MagicMock(return_value=60.0)
    signal = channel(job.source.window.permission, s.db.parent)

    def notices() -> Iterator[SimpleNamespace]:
        if fault == "late":
            remaining.return_value = 0.0
            return
        if fault == "lost":
            raise TimeoutError("private")
        yield SimpleNamespace(channel=signal, payload="")

    peer.notifies.return_value = notices()
    if fault == "listen":
        cursor = peer.cursor.return_value
        cursor.__enter__.return_value.execute.side_effect = InsufficientPrivilege(
            "private"
        )
        cursor.__exit__.side_effect = TimeoutError("cleanup")
    socket.return_value.__exit__.side_effect = RuntimeError("close")
    token = set_discovery_observer(seen.append)
    try:
        with authorization_scope(s.db.proof), pytest.raises(Unconfirmed) as exc:
            await_offer(job, remaining)
        assert exc.value.__context__ is None
    finally:
        reset_discovery_observer(token)
    assert db.scalar.call_count == peer.notifies.call_count == int(fault != "listen")
    assert seen == [
        {
            "wait_stage": phase,
            "transaction": transaction,
            "reason": {
                "lost": "timeout",
                "close": "unexpected",
                "late": "unconfirmed",
                "listen": "database",
            }[fault],
            "database": "permission_denied" if fault == "listen" else None,
            "sqlstate": "42501" if fault == "listen" else None,
        }
    ]


@pytest.mark.parametrize("phase", ["confirm", "commit", "close"])
def test_receipt_failure_preserves_first_boundary(
    monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    s, job, db = fixture(monkeypatch)
    result = NameResult(_response(*_rows()))
    seen: list[dict[str, object]] = []
    session: MagicMock = vars(port)["Session"]
    token = set_discovery_observer(seen.append)
    try:
        with authorization_scope(s.db.proof):
            task = job.submit()
            if phase == "confirm":
                db.scalar.side_effect = DBAPIError(
                    "private", {}, InsufficientPrivilege("private")
                )
            if phase != "close":
                db.begin.return_value.__exit__.side_effect = TimeoutError("private")
            session.return_value.__exit__.side_effect = RuntimeError("cleanup")
            for _ in range(2):
                with pytest.raises(Unconfirmed) as exc:
                    task.receive(pin("observation"), result)
                assert exc.value.__context__ is None
    finally:
        reset_discovery_observer(token)
    assert db.scalar.call_count == 2
    assert seen == [
        {
            "receive_stage": phase,
            "transaction": {
                "confirm": "entered",
                "commit": "commit_unknown",
                "close": "commit_returned",
            }[phase],
            "reason": {
                "confirm": "database",
                "commit": "timeout",
                "close": "unexpected",
            }[phase],
            "database": "permission_denied" if phase == "confirm" else None,
            "sqlstate": "42501" if phase == "confirm" else None,
        }
    ]


@pytest.mark.parametrize("contract", CLIENT_PROFILES)
def test_listener_reports_submission_before_outer_failure(
    monkeypatch: pytest.MonkeyPatch, contract: str
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    peer = MagicMock(spec=Connection)
    socket = MagicMock()
    listener = socket.return_value.__enter__.return_value
    listener.connection.driver_connection = peer
    listener.in_transaction.return_value = False
    monkeypatch.setattr(s.db.engine, "connect", socket)
    db.scalar.side_effect = DBAPIError("private", {}, InsufficientPrivilege("private"))
    db.begin.return_value.__exit__.side_effect = TimeoutError("rollback")
    socket.return_value.__exit__.side_effect = RuntimeError("close")
    seen: list[dict[str, object]] = []
    token = set_discovery_observer(seen.append)
    try:
        with authorization_scope(s.db.proof), delivery.receiving():
            with pytest.raises(Unconfirmed) as exc:
                await_offer(job, lambda: 60.0)
            assert exc.value.__context__ is None
            with pytest.raises(Unconfirmed):
                job.submit()
    finally:
        reset_discovery_observer(token)
    db.scalar.assert_called_once()
    peer.notifies.assert_not_called()
    assert seen == [
        {
            "submit_stage": "submit_sql",
            "transaction": "entered",
            "reason": "database",
            "database": "permission_denied",
            "sqlstate": "42501",
        },
        {
            "wait_stage": "submit",
            "transaction": "submit_unconfirmed",
            "reason": "unconfirmed",
            "database": None,
            "sqlstate": None,
        },
    ]


@pytest.mark.parametrize(
    ("phase", "boundary", "reason", "checks"),
    [
        ("authorize", "entered", "unconfirmed", 1),
        ("present", "entered", "database", 1),
        ("precommit", "entered", "unconfirmed", 2),
        ("commit", "commit_unknown", "timeout", 2),
        ("close", "commit_returned", "unexpected", 2),
        ("receipt", "commit_returned", "unconfirmed", 3),
    ],
)
@pytest.mark.parametrize("contract", CLIENT_PROFILES)
def test_presentation_failure_never_issues_a_challenge(
    monkeypatch: pytest.MonkeyPatch,
    contract: str,
    phase: str,
    boundary: str,
    reason: str,
    checks: int,
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    result = NameResult(_response(*_rows()))
    session: MagicMock = vars(port)["Session"]
    sink = MagicMock(side_effect=RuntimeError("diagnostic"))
    monkeypatch.setattr(port, "emit_discovery", sink)
    with authorization_scope(s.db.proof), delivery.receiving() as reply:
        task = job.submit()
        db.scalar.side_effect = (job.deadline,)
        if phase == "present":
            db.scalar.side_effect = DBAPIError(
                "private", {}, InsufficientPrivilege("private")
            )
        if phase not in {"close", "receipt"}:
            db.begin.return_value.__exit__.side_effect = TimeoutError("private")
        if phase != "receipt":
            session.return_value.__exit__.side_effect = RuntimeError("cleanup")
        revoked = phase in {"authorize", "precommit", "receipt"}
        current = MagicMock(side_effect=[True] * (checks - 1) + [not revoked])
        for _ in range(2):
            with pytest.raises(Unconfirmed) as exc:
                task.receive(pin("observation"), result, authorized=current)
            assert exc.value.__context__ is None
            assert reply.challenge is None
        assert current.call_count == checks
    assert db.scalar.call_count == (1 if phase == "authorize" else 2)
    if phase != "authorize":
        assert db.scalar.call_args.args[0] is port._PRESENT
    sink.assert_called_once_with(
        {
            "receive_stage": phase,
            "transaction": boundary,
            "reason": reason,
            "database": "permission_denied" if phase == "present" else None,
            "sqlstate": "42501" if phase == "present" else None,
        }
    )


@pytest.mark.parametrize(
    ("phase", "boundary", "reason", "error"),
    [
        ("authorize", "not_started", "admission", JointStop),
        ("initialize", "entered", "timeout", TimeoutError),
        ("confirm_sql", "entered", "database", DBAPIError),
        ("result", "entered", "admission", JointStop),
        ("precommit", "entered", "admission", JointStop),
        ("commit", "commit_unknown", "timeout", TimeoutError),
        ("close", "commit_returned", "unexpected", RuntimeError),
        ("receipt", "commit_returned", "timeout", TimeoutError),
        ("ok", "", "", None),
    ],
)
@pytest.mark.parametrize("contract", CLIENT_PROFILES)
def test_client_confirmation_is_separate_from_presentation(
    monkeypatch: pytest.MonkeyPatch,
    contract: str,
    phase: str,
    boundary: str,
    reason: str,
    error: type[Exception] | None,
) -> None:
    s, job, db = fixture(monkeypatch)
    s.host.contract = contract
    db.scalar.side_effect = (1, job.deadline)
    result = NameResult(_response(*_rows()))
    session = MagicMock()
    ack = session.return_value.__enter__.return_value
    ack.scalar.return_value = job.deadline
    initialize = MagicMock()
    monkeypatch.setattr(client, "Session", session)
    monkeypatch.setattr(client, "bind_transaction_authorization", initialize)
    runtime = MagicMock()
    runtime.reviewed_search = None
    runtime.serial_search = replace(s.service, intake=True)
    runtime.configuration.trial_id = s.host.trial

    class Disconnected(Exception):
        sqlstate = "08006"

    def revoke(*args: object) -> object:
        runtime.serial_search = None
        return job.deadline

    def observe(fields: dict[str, object]) -> None:
        seen.append(fields)
        if phase == "confirm_sql":
            raise RuntimeError("diagnostic")

    lost = DBAPIError("private", {}, Disconnected("private"))
    if phase == "authorize":
        runtime.serial_search = None
    elif phase == "initialize":
        initialize.side_effect = TimeoutError("initialize")
    elif phase == "confirm_sql":
        ack.scalar.side_effect = lost
        ack.begin.return_value.__exit__.side_effect = TimeoutError("rollback")
    elif phase == "result":
        ack.scalar.return_value = None
    elif phase == "precommit":
        ack.scalar.side_effect = revoke
    elif phase == "commit":
        ack.begin.return_value.__exit__.side_effect = TimeoutError("lost")
    elif phase == "receipt":
        monkeypatch.setattr(
            client, "DeliveryConfirmed", MagicMock(side_effect=TimeoutError)
        )
    if phase in {"confirm_sql", "precommit", "commit", "close"}:
        session.return_value.__exit__.side_effect = RuntimeError("cleanup")
    seen: list[dict[str, object]] = []
    token = set_discovery_observer(observe)
    try:
        with authorization_scope(s.db.proof):
            with delivery.receiving() as reply:
                task = job.submit()
                task.receive(pin("observation"), result)
                challenge = reply.header()
            ack.scalar.assert_not_called()
            body = ConfirmDelivery(
                action="confirm_delivery",
                challenge=challenge,
                receipt=result.client_receipt(challenge),
            )
            if error is None:
                confirmed = client.confirm(runtime, s.db.proof.owner, body)
                assert confirmed.challenge == challenge
            else:
                with pytest.raises(error) as failed:
                    client.confirm(runtime, s.db.proof.owner, body)
                assert type(failed.value) is error
                if phase == "confirm_sql":
                    assert failed.value is lost
            with pytest.raises(Unconfirmed):
                task.receive(pin("observation"), result)
    finally:
        reset_discovery_observer(token)
    assert db.scalar.call_count == 2
    assert db.scalar.call_args.args[0] is port._PRESENT
    assert db.scalar.call_args.args[1]["expected"] == body.receipt
    if phase in {"authorize", "initialize"}:
        ack.scalar.assert_not_called()
    else:
        ack.scalar.assert_called_once()
        assert ack.scalar.call_args.args[0] is client._CONFIRM
        assert ack.scalar.call_args.args[1]["challenge"] == challenge
        assert ack.scalar.call_args.args[1]["receipt"] == body.receipt
    if error is None:
        assert seen == []
    else:
        assert seen == [
            {
                "client_confirm_stage": phase,
                "transaction": boundary,
                "reason": reason,
                "database": "connection_failure" if phase == "confirm_sql" else None,
                "sqlstate": "08006" if phase == "confirm_sql" else None,
            }
        ]


def test_diagnostics_cannot_retry_submission(monkeypatch: pytest.MonkeyPatch) -> None:
    s, job, db = fixture(monkeypatch)
    db.scalar.side_effect = TimeoutError("private")
    sink = MagicMock(side_effect=RuntimeError("diagnostic"))
    monkeypatch.setattr(port, "emit_discovery", sink)
    with authorization_scope(s.db.proof):
        for _ in range(2):
            with pytest.raises(Unconfirmed) as refused:
                job.submit()
            assert refused.value.__context__ is None
    db.scalar.assert_called_once()
    sink.assert_called_once()
