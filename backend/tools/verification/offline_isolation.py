"""Shared provider-environment and process-guard authority for offline verification."""

from __future__ import annotations

import os
import socket
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import MappingProxyType
from typing import NoReturn

import openai

PROVIDER_ENV_NAMES: tuple[str, ...] = (
    "GMI_PROVIDER",
    "OPENAI_MODEL",
    "GMI_RESEARCH_REPORT_PROVIDER",
    "GMI_RESEARCH_REPORT_OPENAI_MODEL",
    "OPENAI_API_KEY",
    "GMI_IGDB_CLIENT_ID",
    "GMI_IGDB_CLIENT_SECRET",
)

HOSTILE_SYNTHETIC_PROVIDER_ENV: Mapping[str, str] = MappingProxyType(
    {
        "GMI_PROVIDER": "openai",
        "OPENAI_MODEL": "synthetic-analysis-model",
        "GMI_RESEARCH_REPORT_PROVIDER": "openai",
        "GMI_RESEARCH_REPORT_OPENAI_MODEL": "synthetic-report-model",
        "OPENAI_API_KEY": "synthetic-not-a-secret",
        "GMI_IGDB_CLIENT_ID": "synthetic-client",
        "GMI_IGDB_CLIENT_SECRET": "synthetic-secret",
    }
)

OFFLINE_NETWORK_BLOCK_MESSAGE = (
    "Offline CLI verification blocked outbound network activity."
)
OFFLINE_OPENAI_BLOCK_MESSAGE = (
    "Offline CLI verification blocked real OpenAI client construction."
)

_PYTHON_ENV_NAMES = frozenset(("PYTHONHOME", "PYTHONPATH"))
_PROXY_ENV_NAMES = frozenset(
    (
        "ALL_PROXY",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
    )
)
_ORIGINAL_SOCKET = socket.socket


class OfflineIsolationViolation(RuntimeError):
    """Fail closed before a verification process can use a provider or network."""


def build_offline_child_environment(
    backend_root: Path,
    *,
    base_environment: Mapping[str, str] | None = None,
    provider_overrides: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build one child-only environment without retaining ambient provider values."""

    root = backend_root.resolve()
    source = os.environ if base_environment is None else base_environment
    child_environment: dict[str, str] = {}
    for name in source:
        normalized_name = name.upper()
        if normalized_name.startswith(("GMI_", "OPENAI_")):
            continue
        if normalized_name in _PYTHON_ENV_NAMES | _PROXY_ENV_NAMES:
            continue
        child_environment[name] = source[name]

    child_environment.update(
        {
            "GMI_PROVIDER": "mock",
            "GMI_RESEARCH_REPORT_PROVIDER": "mock",
            "PYTHONPATH": str(root),
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
        }
    )
    if provider_overrides:
        allowed_names = set(PROVIDER_ENV_NAMES)
        for name, value in provider_overrides.items():
            if name not in allowed_names:
                raise ValueError(
                    "Provider overrides must use canonical test-owned names."
                )
            child_environment[name] = value
    return child_environment


def assert_canonical_offline_child_environment(
    environment: Mapping[str, str],
    backend_root: Path,
) -> None:
    """Prove the canonical verifier child received only mock provider authority."""

    allowed_provider_values = {
        "GMI_PROVIDER": "mock",
        "GMI_RESEARCH_REPORT_PROVIDER": "mock",
    }
    for name in environment:
        normalized_name = name.upper()
        if normalized_name.startswith(("GMI_", "OPENAI_")):
            if name not in allowed_provider_values:
                raise OfflineIsolationViolation(
                    "Offline CLI verification received unexpected provider state."
                )
    for name, expected_value in allowed_provider_values.items():
        if environment.get(name) != expected_value:
            raise OfflineIsolationViolation(
                "Offline CLI verification did not receive mock provider authority."
            )
    for name in PROVIDER_ENV_NAMES:
        if name not in allowed_provider_values and name in environment:
            raise OfflineIsolationViolation(
                "Offline CLI verification received forbidden provider state."
            )
    if environment.get("PYTHONPATH") != str(backend_root.resolve()):
        raise OfflineIsolationViolation(
            "Offline CLI verification received an invalid Python path boundary."
        )
    if any(name in environment for name in _PYTHON_ENV_NAMES - {"PYTHONPATH"}):
        raise OfflineIsolationViolation(
            "Offline CLI verification received an invalid Python home boundary."
        )


def _raise_network_violation(*_args: object, **_kwargs: object) -> NoReturn:
    raise OfflineIsolationViolation(OFFLINE_NETWORK_BLOCK_MESSAGE)


def _raise_openai_violation(*_args: object, **_kwargs: object) -> NoReturn:
    raise OfflineIsolationViolation(OFFLINE_OPENAI_BLOCK_MESSAGE)


def create_internal_socketpair(
    family: int = socket.AF_INET,
    type: int = socket.SOCK_STREAM,
    proto: int = 0,
) -> tuple[socket.socket, socket.socket]:
    """Create only the validated private loopback pair Windows event loops require."""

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


@contextmanager
def installed_offline_cli_guards() -> Iterator[None]:
    """Install process-only guards and restore the exact prior process state."""

    socket_attributes = {
        "create_connection": socket.create_connection,
        "getaddrinfo": socket.getaddrinfo,
        "gethostbyname": socket.gethostbyname,
        "gethostbyname_ex": socket.gethostbyname_ex,
        "getnameinfo": socket.getnameinfo,
        "socketpair": socket.socketpair,
        "socket": socket.socket,
    }
    openai_attributes = {
        "OpenAI": openai.OpenAI,
        "AsyncOpenAI": openai.AsyncOpenAI,
    }
    try:
        for name in (
            "create_connection",
            "getaddrinfo",
            "gethostbyname",
            "gethostbyname_ex",
            "getnameinfo",
        ):
            setattr(socket, name, _raise_network_violation)
        setattr(socket, "socketpair", create_internal_socketpair)
        setattr(socket, "socket", _OfflineSocket)
        setattr(openai, "OpenAI", _raise_openai_violation)
        setattr(openai, "AsyncOpenAI", _raise_openai_violation)
        yield
    finally:
        for name, value in socket_attributes.items():
            setattr(socket, name, value)
        for name, value in openai_attributes.items():
            setattr(openai, name, value)


def attest_offline_cli_guards() -> None:
    """Run local probes that succeed only when both fail-closed guards are active."""

    try:
        socket.getaddrinfo("synthetic-guard-target.invalid", 443)
    except OfflineIsolationViolation as exc:
        if str(exc) != OFFLINE_NETWORK_BLOCK_MESSAGE:
            raise OfflineIsolationViolation(
                "Offline CLI network guard self-attestation failed."
            ) from None
        if "synthetic-guard-target" in str(exc):
            raise OfflineIsolationViolation(
                "Offline CLI network guard disclosed its probe target."
            ) from None
    else:
        raise OfflineIsolationViolation(
            "Offline CLI network guard self-attestation failed."
        )

    try:
        openai.OpenAI(api_key="synthetic-guard-key")
    except OfflineIsolationViolation as exc:
        if str(exc) != OFFLINE_OPENAI_BLOCK_MESSAGE:
            raise OfflineIsolationViolation(
                "Offline CLI OpenAI guard self-attestation failed."
            ) from None
        if "synthetic-guard-key" in str(exc):
            raise OfflineIsolationViolation(
                "Offline CLI OpenAI guard disclosed its probe key."
            ) from None
    else:
        raise OfflineIsolationViolation(
            "Offline CLI OpenAI guard self-attestation failed."
        )
