"""Only the existing driver's direct observation may supply dial milestones."""

from __future__ import annotations

import errno
from types import SimpleNamespace
from unittest.mock import Mock

import psycopg
import pytest

from tools import database_dial_evidence as dial
from tools.database_connection_evidence import connection_evidence
from tools.database_dial_evidence import dial_evidence
from tools.experiment_refresh import failure

_PRIVATE = "private-synthetic\nvalue"


def test_success_reports_presence_without_a_second_operation() -> None:
    pg = Mock(spec=psycopg.pq.PGconn)
    pg.status = psycopg.pq.ConnStatus.OK.value
    pg.ssl_in_use = pg.used_password = True
    pg.needs_password = False
    pg.protocol_version = 3
    pg.server_version = 189999
    pg.backend_pid = 678912
    pg.password = pg.host = _PRIVATE.encode()
    line = dial_evidence(connection=SimpleNamespace(pgconn=pg))
    assert line == (
        "dial=returned timing=tcp_tls_auth_combined snapshot=live pg_status=OK"
        " tls_in_use=observed used_password=observed needs_password=unknown"
        " protocol_version=observed server_version=observed backend_pid=observed"
        " pgresult=not_applicable"
    )
    assert pg.mock_calls == []


def test_finished_defaults_are_not_negative_handshake_evidence() -> None:
    snapshot = psycopg.errors.FinishedPGconn(
        host=_PRIVATE.encode(), password=_PRIVATE.encode(), error_message=b"timeout"
    )
    error = psycopg.OperationalError(
        f"server closed the connection {_PRIVATE}", pgconn=snapshot
    )
    before = failure(error, "connect")
    line = dial_evidence(error=error)
    assert "first=operational,conn=BAD_or_default,sqlstate=missing,hints=closed" in line
    assert "snapshot=finished pg_status=BAD_or_default" in line
    assert "tls_in_use=unknown used_password=unknown needs_password=unknown" in line
    assert "protocol_version=unknown server_version=unknown backend_pid=unknown" in line
    assert line.endswith("pgresult=missing")
    assert "timeout" not in line and "private" not in line and "\n" not in line
    assert failure(error, "connect") == before


def test_driver_rejection_keeps_positive_fields_and_does_not_read_result() -> None:
    pg = psycopg.errors.FinishedPGconn(ssl_in_use=True, used_password=True)
    result = Mock(spec=psycopg.pq.PGresult)
    error = psycopg.errors.InvalidPassword(_PRIVATE, pgconn=pg, info=result)
    error.__cause__ = ConnectionResetError(errno.ECONNRESET, _PRIVATE)
    line = dial_evidence(error=error)
    assert "sqlstate=28P01" in line and f"cause=reset,errno={errno.ECONNRESET}" in line
    assert "tls_in_use=observed used_password=observed" in line
    assert line.endswith("pgresult=present")
    assert "private" not in line and "\n" not in line
    assert result.mock_calls == []


def test_no_snapshot_borrowed_from_cleanup() -> None:
    error = psycopg.errors.ConnectionTimeout(_PRIVATE)
    error.__context__ = psycopg.OperationalError(
        _PRIVATE, pgconn=psycopg.errors.FinishedPGconn(ssl_in_use=True)
    )
    line = dial_evidence(error=error)
    assert "first=driver_timeout" in line and "context=operational" in line
    assert "snapshot=missing pg_status=missing tls_in_use=missing" in line
    assert "observed" not in line and "private" not in line


def test_unavailable_fields_and_unrecognized_data_are_not_echoed() -> None:
    class Damaged:
        status = 12345678
        ssl_in_use = _PRIVATE
        backend_pid = True

        @property
        def used_password(self) -> bool:
            raise ValueError(_PRIVATE)

    line = dial_evidence(connection=SimpleNamespace(pgconn=Damaged()))
    assert "snapshot=unrecognized pg_status=unrecognized" in line
    assert "tls_in_use=unrecognized used_password=unavailable" in line
    assert "backend_pid=unrecognized" in line and "12345678" not in line
    assert "private" not in line


def test_diagnostic_failures_never_replace_the_first_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(_: object) -> str:
        raise RuntimeError(_PRIVATE)

    error = psycopg.OperationalError("connection timeout")
    before = failure(error, "connect")
    first = connection_evidence(error)
    monkeypatch.setattr(dial, "_snapshot", broken)
    assert dial_evidence(error=error).endswith(f"{first} snapshot=diagnostic_failed")
    monkeypatch.setattr(dial, "connection_evidence", broken)
    assert dial_evidence(error=error).endswith(
        "chain=diagnostic_failed snapshot=diagnostic_failed"
    )
    assert failure(error, "connect") == before
    assert dial_evidence(error=error, connection=object()) == "dial=invalid_observation"
    assert dial_evidence() == "dial=invalid_observation"
