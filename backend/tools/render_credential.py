"""The fifth GML slot. No other WinCred entry, network or API introspection."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from hmac import compare_digest
from uuid import uuid4

from . import project_credentials as vault
from .database_diagnostics import Denied
from .database_plan import digest

PURPOSE = "gml-render-deployments-instances-read-v1"
READ = ("services:read", "deploys:read")


@dataclass(frozen=True, slots=True)
class Scope:
    workspace: str
    service: str
    purpose: str

    def name(self) -> str:
        if (
            not re.fullmatch("tea-[a-z0-9]{10,60}", self.workspace)
            or not re.fullmatch("srv-[a-z0-9]{10,60}", self.service)
            or self.purpose != PURPOSE
        ):
            raise Denied
        pin = digest([self.workspace, self.service, self.purpose, READ])
        return f"GameMarketLens/v1/{pin}/Render-Observer-Read"


@dataclass(frozen=True, slots=True)
class Entry:
    """Nonsecret local revision. Rotation always invalidates the old review."""

    scope: Scope
    revision: str

    def pin(self) -> str:
        if not re.fullmatch("[0-9a-f]{32}", self.revision) or self.revision == "0" * 32:
            raise Denied
        return digest([self.scope.name(), self.revision])


def _check(value: bytearray) -> None:
    if not re.fullmatch(rb"rnd_[A-Za-z0-9_-]{12,508}", value):
        raise vault.Invalid


@contextmanager
def _open(scope: Scope) -> Iterator[tuple[Entry, bytearray]]:
    name = scope.name()
    data = vault._Windows().read(name)
    try:
        prefix = name.encode("ascii") + b"\0"
        start = len(prefix)
        if (
            not data.startswith(prefix)
            or data[start + 32 : start + 33] != b"\0"
            or not re.fullmatch(rb"[0-9a-f]{32}", data[start : start + 32])
        ):
            raise vault.Invalid
        entry = Entry(scope, data[start : start + 32].decode("ascii"))
        entry.pin()
        value = data[start + 33 :]
        try:
            _check(value)
            yield entry, value
        finally:
            vault._wipe(value)
    finally:
        vault._wipe(data)


def current(scope: Scope) -> Entry:
    with _open(scope) as (entry, _):
        return entry


def status(scope: Scope) -> str:
    try:
        current(scope)
        return "已保存，本机可读。远端权限需独立核实。"
    except vault.Missing:
        return "未保存"
    except vault.Unavailable:
        return "凭据管理器不可用"
    except Denied:
        return "条目不匹配，请核对或替换"


def save(
    scope: Scope, text: str, *, confirmed: tuple[str, ...], replace: bool = False
) -> Entry:
    """Local masked input only. This attestation does not authorize any GET."""
    name = scope.name()
    if (
        confirmed != READ
        or type(text) is not str
        or not text.isascii()
        or type(replace) is not bool
    ):
        raise Denied
    try:
        current(scope)
    except vault.Missing:
        if replace:
            raise Denied from None
    except vault.Invalid:
        if not replace:
            raise
    else:
        if not replace:
            raise Denied
    entry = Entry(scope, uuid4().hex)
    value = bytearray(text, "ascii")
    try:
        _check(value)
        payload = bytearray(name + "\0" + entry.revision + "\0", "ascii")
        try:
            payload.extend(value)
            vault._Windows().write(name, payload)
        finally:
            vault._wipe(payload)
        with _open(scope) as (observed, stored):
            if observed != entry or not compare_digest(value, stored):
                raise vault.Invalid
        return entry
    finally:
        vault._wipe(value)


def clear(scope: Scope) -> None:
    vault._Windows().remove(scope.name())
    try:
        current(scope)
    except vault.Missing:
        return
    raise vault.Unavailable
