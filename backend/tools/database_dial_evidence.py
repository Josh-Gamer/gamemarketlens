"""Observe the single psycopg.connect boundary without polling or dialing again."""

from __future__ import annotations

import psycopg

from tools.database_connection_evidence import (
    _UNAVAILABLE,
    _field,
    connection_evidence,
    connection_status,
)


def _snapshot(pg: object) -> str:
    if pg is None:
        return "missing"
    if pg is _UNAVAILABLE:
        return "unavailable"
    if isinstance(pg, psycopg.errors.FinishedPGconn):
        return "finished"
    if isinstance(pg, psycopg.pq.PGconn):
        return "live"
    return "unrecognized"


def _signal(pg: object, name: str, *, numeric: bool = False) -> str:
    # FinishedPGconn substitutes False/0 when a field couldn't be copied.
    # Even a positive value describes only that field, never the cause of failure.
    if pg is _UNAVAILABLE:
        return "unavailable"
    value = _field(pg, name)
    if value is _UNAVAILABLE:
        return "unavailable"
    if value is None:
        return "missing"
    if numeric and type(value) is int:
        return "observed" if value > 0 else "unknown"
    if not numeric and type(value) is bool:
        return "observed" if value else "unknown"
    return "unrecognized"


def _result(error: BaseException | None) -> str:
    if not isinstance(error, psycopg.Error):
        return "not_applicable"
    result = _field(error, "pgresult")
    if result is _UNAVAILABLE:
        return "unavailable"
    if result is None:
        return "missing"
    return "present" if isinstance(result, psycopg.pq.PGresult) else "unrecognized"


def dial_evidence(
    *, connection: object | None = None, error: BaseException | None = None
) -> str:
    """Call immediately on return or raise, before wrapping or cleaning up.

    Only the initiating call can supply its snapshot. Never borrow a connection
    from a nested exception. Ordinary connect exposes no separate TCP/TLS/auth
    durations. A reported protocol, server version or backend ID is presence
    evidence only, not a substitute for authentication or independent readback.
    """
    if (connection is None) == (error is None):
        return "dial=invalid_observation"
    outcome = "returned" if error is None else "raised"
    line = f"dial={outcome} timing=tcp_tls_auth_combined"
    if error is not None:
        try:
            line += " " + connection_evidence(error)
        except Exception:
            line += " chain=diagnostic_failed"
    try:
        source = error if isinstance(error, psycopg.Error) else connection
        pg = _field(source, "pgconn")
        return (
            f"{line} snapshot={_snapshot(pg)} pg_status={connection_status(pg)}"
            f" tls_in_use={_signal(pg, 'ssl_in_use')}"
            f" used_password={_signal(pg, 'used_password')}"
            f" needs_password={_signal(pg, 'needs_password')}"
            f" protocol_version={_signal(pg, 'protocol_version', numeric=True)}"
            f" server_version={_signal(pg, 'server_version', numeric=True)}"
            f" backend_pid={_signal(pg, 'backend_pid', numeric=True)}"
            f" pgresult={_result(error)}"
        )
    except Exception:
        return line + " snapshot=diagnostic_failed"
