"""Finite observations from failed database connections. Never a retry predicate."""

from __future__ import annotations

import errno
import socket
import ssl

import psycopg
from sqlalchemy.exc import DBAPIError

# Match only bounded driver details in memory. Never format the SQLAlchemy wrapper.
_HINTS = {
    "closed": (
        "server closed the connection",
        "connection is closed",
        "connection has been closed",
        "connection closed",
    ),
    "eof": ("unexpected eof", "eof detected", "end of file"),
    "reset": ("connection reset", "forcibly closed"),
    "refused": ("connection refused", "actively refused"),
    "interrupted": ("connection aborted", "interrupted system call", "broken pipe"),
    "network": ("no route to host", "network is unreachable"),
    "tls": (
        "ssl ",
        "tls ",
        "handshake",
        "certificate",
        "channel binding",
        "does not support ssl",
    ),
    "dns": (
        "translate host name",
        "name resolution",
        "getaddrinfo",
        "name or service not known",
    ),
    "port": (
        "invalid port",
        'invalid integer value for connection option "port"',
        "port number out of range",
    ),
    "auth": ("authentication failed", "no password supplied", "no pg_hba.conf entry"),
    "permission": ("permission denied",),
    "timeout": ("timeout", "timed out"),
    "wake": ("compute is starting up", "waiting for compute to start"),
}
_TYPES = (
    (DBAPIError, "sqlalchemy"),
    (psycopg.errors.ConnectionTimeout, "driver_timeout"),
    (psycopg.OperationalError, "operational"),
    (psycopg.Error, "driver"),
    (ssl.SSLError, "tls"),
    (socket.gaierror, "dns"),
    (TimeoutError, "timeout"),
    (ConnectionRefusedError, "refused"),
    (ConnectionResetError, "reset"),
    (ConnectionAbortedError, "interrupted"),
    (BrokenPipeError, "interrupted"),
    (InterruptedError, "interrupted"),
    (EOFError, "eof"),
    (OSError, "os"),
)
_WIN = {
    64,
    121,
    995,
    1231,
    10004,
    10013,
    10050,
    10051,
    10053,
    10054,
    10060,
    10061,
    10065,
    11001,
    11002,
}
_ERRNO = set(errno.errorcode) | _WIN | {-2, -3}
_UNAVAILABLE = object()


def _field(obj: object, name: str) -> object:
    try:
        return getattr(obj, name, None)
    except Exception:
        return _UNAVAILABLE


def _number(value: object, allowed: set[int]) -> str:
    if value is None:
        return "missing"
    if value is _UNAVAILABLE:
        return "unavailable"
    return str(value) if type(value) is int and value in allowed else "unrecognized"


def _driver_hints(node: psycopg.Error) -> str:
    args = _field(node, "args")
    if type(args) is not tuple:
        return "unavailable"
    if not args:
        return "missing"
    if type(args[0]) is not str:
        return "unavailable"
    text = args[0][:2048].casefold()
    hits = [key for key, terms in _HINTS.items() if any(t in text for t in terms)]
    labels = "+".join(hits) or "unknown"
    if len(hits) > 1:
        labels = "multiple:" + labels
    return labels + (":truncated" if len(args[0]) > 2048 else "")


def _sqlstate(node: psycopg.Error) -> str:
    code = _field(node, "sqlstate")
    if code is None:
        return "missing"
    if code is _UNAVAILABLE:
        return "unavailable"
    if type(code) is str and len(code) == 5:
        try:
            if psycopg.errors.lookup(code).sqlstate == code:
                return code
        except KeyError:
            pass
    return "unrecognized"


def connection_status(pg: object) -> str:
    """A finished snapshot can default to BAD when libpq status was unreadable."""
    if pg is None:
        return "missing"
    status = _field(pg, "status")
    if status is None or status is _UNAVAILABLE:
        return "unavailable"
    if type(status) is int or isinstance(status, psycopg.pq.ConnStatus):
        try:
            state = psycopg.pq.ConnStatus(status)
        except ValueError:
            return "unrecognized"
        if state is psycopg.pq.ConnStatus.BAD and isinstance(
            pg, psycopg.errors.FinishedPGconn
        ):
            return "BAD_or_default"
        return state.name
    return "unrecognized"


def _observe(node: BaseException) -> str:
    kind = next((tag for cls, tag in _TYPES if isinstance(node, cls)), "other")
    if isinstance(node, psycopg.Error):
        state = connection_status(_field(node, "pgconn"))
        return (
            f"{kind},conn={state},sqlstate={_sqlstate(node)}"
            f",hints={_driver_hints(node)}"
        )
    if isinstance(node, OSError):
        number = _number(_field(node, "errno"), _ERRNO)
        win = _number(_field(node, "winerror"), _WIN)
        return f"{kind},errno={number},winerror={win}"
    return kind


def connection_evidence(error: BaseException) -> str:
    """Describe explicit causes first. Context can be an unrelated cleanup fault."""
    try:
        rows: list[str] = []
        seen: set[int] = set()
        pending = [("first", error)]
        contexts: list[tuple[str, BaseException]] = []
        while (pending or contexts) and len(seen) < 10:
            link, node = (pending or contexts).pop()
            if id(node) in seen:
                continue
            seen.add(id(node))
            try:
                rows.append(f"{link}={_observe(node)}")
            except Exception:
                rows.append(f"{link}=diagnostic_failed")
            targets = contexts if link.startswith("context") else pending
            for name in ("__context__", "__cause__", "orig"):
                if name == "orig" and not isinstance(node, DBAPIError):
                    continue
                child = _field(node, name)
                if child is _UNAVAILABLE:
                    rows.append("link=unavailable")
                elif isinstance(child, BaseException):
                    if name == "__context__":
                        contexts.append(("context", child))
                    else:
                        prefix = "context_" if targets is contexts else ""
                        targets.append((prefix + name.strip("_"), child))
        if any(id(node) not in seen for _, node in pending + contexts):
            rows.append("chain=truncated")
        return " ".join(rows)
    except Exception:
        return "diagnostic_failed"
