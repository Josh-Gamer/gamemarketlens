"""Pytest-owned offline isolation installed before test-module collection."""

from __future__ import annotations

import socket
from typing import NoReturn

import openai
import pytest

PROVIDER_ENV_NAMES = (
    "GMI_PROVIDER",
    "OPENAI_MODEL",
    "GMI_RESEARCH_REPORT_PROVIDER",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_ID",
    "GMI_IGDB_CLIENT_SECRET",
)
NETWORK_BLOCK_MESSAGE = "Outbound network is disabled during pytest."
OPENAI_BLOCK_MESSAGE = "Real OpenAI client construction is disabled during pytest."

_SESSION_MONKEYPATCH: pytest.MonkeyPatch | None = None
_ORIGINAL_SOCKET = socket.socket


def _raise_network_violation(*_args: object, **_kwargs: object) -> NoReturn:
    raise AssertionError(NETWORK_BLOCK_MESSAGE)


def _raise_openai_construction_violation(
    *_args: object,
    **_kwargs: object,
) -> NoReturn:
    raise AssertionError(OPENAI_BLOCK_MESSAGE)


def _create_internal_socketpair(
    family: int = socket.AF_INET,
    type: int = socket.SOCK_STREAM,
    proto: int = 0,
) -> tuple[socket.socket, socket.socket]:
    """Create only the private loopback pair required by Windows event loops."""

    if family == socket.AF_INET:
        host = "127.0.0.1"
    elif family == socket.AF_INET6:
        host = "::1"
    else:
        raise ValueError("Internal socket pairs require AF_INET or AF_INET6.")
    if type != socket.SOCK_STREAM or proto != 0:
        raise ValueError("Internal socket pairs require SOCK_STREAM and protocol zero.")

    listener = _ORIGINAL_SOCKET(family, type, proto)
    try:
        listener.bind((host, 0))
        listener.listen()
        address, port = listener.getsockname()[:2]
        client = _ORIGINAL_SOCKET(family, type, proto)
        try:
            client.setblocking(False)
            try:
                client.connect((address, port))
            except (BlockingIOError, InterruptedError):
                pass
            client.setblocking(True)
            server, _ = listener.accept()
        except BaseException:
            client.close()
            raise
    finally:
        listener.close()

    try:
        if (
            server.getsockname() != client.getpeername()
            or client.getsockname() != server.getpeername()
        ):
            raise ConnectionError("Internal socket-pair peer validation failed.")
    except BaseException:
        server.close()
        client.close()
        raise
    return server, client


class _OfflineSocket(_ORIGINAL_SOCKET):
    def connect(self, *_args: object, **_kwargs: object) -> NoReturn:
        _raise_network_violation()

    def connect_ex(self, *_args: object, **_kwargs: object) -> NoReturn:
        _raise_network_violation()

    def sendto(self, *_args: object, **_kwargs: object) -> NoReturn:
        _raise_network_violation()


def pytest_configure(config: pytest.Config) -> None:
    """Remove ambient provider settings and install process-only network guards."""

    del config
    global _SESSION_MONKEYPATCH
    if _SESSION_MONKEYPATCH is not None:
        raise RuntimeError("Pytest offline isolation was configured more than once.")

    monkeypatch = pytest.MonkeyPatch()
    for name in PROVIDER_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)

    monkeypatch.setattr(socket, "create_connection", _raise_network_violation)
    monkeypatch.setattr(socket, "getaddrinfo", _raise_network_violation)
    monkeypatch.setattr(socket, "gethostbyname", _raise_network_violation)
    monkeypatch.setattr(socket, "gethostbyname_ex", _raise_network_violation)
    monkeypatch.setattr(socket, "getnameinfo", _raise_network_violation)
    monkeypatch.setattr(socket, "socketpair", _create_internal_socketpair)
    monkeypatch.setattr(socket, "socket", _OfflineSocket)
    monkeypatch.setattr(openai, "OpenAI", _raise_openai_construction_violation)
    monkeypatch.setattr(openai, "AsyncOpenAI", _raise_openai_construction_violation)
    _SESSION_MONKEYPATCH = monkeypatch


def pytest_unconfigure(config: pytest.Config) -> None:
    """Restore the pytest process state without touching user-level settings."""

    del config
    global _SESSION_MONKEYPATCH
    if _SESSION_MONKEYPATCH is not None:
        _SESSION_MONKEYPATCH.undo()
        _SESSION_MONKEYPATCH = None
