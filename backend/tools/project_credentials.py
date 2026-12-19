"""Windows user-local storage. Render has a separate mapping and administration."""

from __future__ import annotations

import ctypes as ct
import re
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from enum import StrEnum
from hmac import compare_digest
from typing import TYPE_CHECKING

from tools.database_diagnostics import Denied, Role
from tools.database_plan import digest

if TYPE_CHECKING:
    from tools.database_session import Target


class Api(StrEnum):
    HISTORY = "OpenAI-Responses-Read"


type Slot = Role | Api
SLOTS: tuple[Slot, ...] = (*Role, Api.HISTORY)
_GENERIC = 1
_LOCAL_MACHINE = 2
_NOT_FOUND = 1168
_MAX = 2560
_USER = "GameMarketLens"


class Unavailable(Denied):
    """No fallback storage. No OS diagnostics containing caller data."""


class Missing(Denied):
    """Initialize just this entry."""


class Invalid(Denied):
    """Stored identity or contents do not match."""


class _Credential(ct.Structure):
    _fields_ = [
        ("Flags", ct.c_uint32),
        ("Type", ct.c_uint32),
        ("TargetName", ct.c_wchar_p),
        ("Comment", ct.c_wchar_p),
        ("LastWritten", ct.c_uint32 * 2),
        ("CredentialBlobSize", ct.c_uint32),
        ("CredentialBlob", ct.c_void_p),
        ("Persist", ct.c_uint32),
        ("AttributeCount", ct.c_uint32),
        ("Attributes", ct.c_void_p),
        ("TargetAlias", ct.c_wchar_p),
        ("UserName", ct.c_wchar_p),
    ]


_Ptr = ct.POINTER(_Credential)


class _Windows:
    """WinCred only. No enumeration, broker, subprocess or credential export."""

    if TYPE_CHECKING and sys.platform != "win32":
        # No WinDLL on other platforms. Construction always fails there.
        _get: Callable[[str, int, int, object], int]
        _set: Callable[[object, int], int]
        _free: Callable[[object], None]
        _delete: Callable[[str, int, int], int]

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise Unavailable
        try:
            # LOAD_LIBRARY_SEARCH_SYSTEM32
            lib = ct.WinDLL("advapi32.dll", use_last_error=True, winmode=0x800)
            self._get = lib.CredReadW
            self._set = lib.CredWriteW
            self._delete = lib.CredDeleteW
            self._free = lib.CredFree
            self._get.argtypes = [
                ct.c_wchar_p,
                ct.c_uint32,
                ct.c_uint32,
                ct.POINTER(_Ptr),
            ]
            self._set.argtypes = [_Ptr, ct.c_uint32]
            self._delete.argtypes = [ct.c_wchar_p, ct.c_uint32, ct.c_uint32]
            self._free.argtypes = [ct.c_void_p]
            self._free.restype = None
        except (AttributeError, OSError):
            raise Unavailable from None

    @staticmethod
    def _validate(name: str) -> None:
        if not re.fullmatch(
            r"GameMarketLens/v1/[0-9a-f]{64}/"
            r"(?:Migration|Operator|Owner|OpenAI-Responses-Read|Render-Observer-Read)",
            name,
        ):
            raise Denied

    def read(self, name: str) -> bytearray:
        self._validate(name)
        result = _Ptr()
        if not self._get(name, _GENERIC, 0, ct.byref(result)):
            if sys.platform == "win32" and ct.get_last_error() == _NOT_FOUND:
                raise Missing
            raise Unavailable
        try:
            record = result.contents
            n = record.CredentialBlobSize
            address = record.CredentialBlob
            if (
                record.Type != _GENERIC
                or record.Persist != _LOCAL_MACHINE
                or record.TargetName != name
                or record.UserName != _USER
                or not address
                or not 0 < n <= _MAX
            ):
                raise Invalid
            try:
                return bytearray((ct.c_ubyte * n).from_address(address))
            finally:
                ct.memset(address, 0, n)
        finally:
            self._free(result)

    def write(self, name: str, payload: bytearray) -> None:
        self._validate(name)
        if not 0 < len(payload) <= _MAX:
            raise Invalid
        data = (ct.c_ubyte * len(payload)).from_buffer(payload)
        record = _Credential(
            Type=_GENERIC,
            TargetName=name,
            UserName=_USER,
            CredentialBlobSize=len(payload),
            CredentialBlob=ct.addressof(data),
            Persist=_LOCAL_MACHINE,
        )
        if not self._set(ct.byref(record), 0):
            raise Unavailable

    def remove(self, name: str) -> None:
        self._validate(name)
        if not self._delete(name, _GENERIC, 0):
            if sys.platform == "win32" and ct.get_last_error() == _NOT_FOUND:
                return
            raise Unavailable


def _name(target: Target, slot: Slot) -> str:
    if not isinstance(slot, (Role, Api)):
        raise Denied
    return f"GameMarketLens/v1/{digest(vars(target))}/{slot.value}"


def _valid(slot: Slot, value: bytearray) -> bool:
    if slot is Api.HISTORY:
        return re.fullmatch(rb"sk-proj-[a-zA-Z0-9_-]{32,480}", value) is not None
    try:
        text = value.decode("utf-8")
    except UnicodeError:
        return False
    return 0 < len(text) <= 1024 and text.isprintable()


def _wipe(value: bytearray) -> None:
    value[:] = bytes(len(value))


@contextmanager
def _use(target: Target, slot: Slot) -> Iterator[bytearray]:
    """Only inside an authorized operation or the local management UI."""
    name = _name(target, slot)
    data = _Windows().read(name)
    try:
        prefix = name.encode("ascii") + b"\0"
        if not data.startswith(prefix):
            raise Invalid
        value = data[len(prefix) :]
        try:
            if not _valid(slot, value):
                raise Invalid
            yield value
        finally:
            _wipe(value)
    finally:
        _wipe(data)


def status(target: Target, slot: Slot) -> str:
    try:
        with _use(target, slot):
            return "已保存，本机可读，未验证远端"
    except Missing:
        return "未保存"
    except Invalid:
        return "条目不匹配，请核对或替换"
    except Unavailable:
        return "凭据管理器不可用"


def save(
    target: Target,
    slot: Slot,
    text: str,
    *,
    replace: bool = False,
    readonly_project: bool = False,
) -> None:
    """Interactive management only. Only the password is needed after URL binding."""
    from tools.database_session import _password

    name = _name(target, slot)
    if slot is Api.HISTORY:
        if readonly_project is not True or not text.isascii():
            raise Denied
        value = bytearray(text, "ascii")
    else:
        value = _password(target, slot, text)
    try:
        if not _valid(slot, value) or len(name) + 1 + len(value) > _MAX:
            raise Denied
        for other in SLOTS:
            try:
                with _use(target, other) as existing:
                    if other is slot:
                        if not replace:
                            raise Denied
                    elif compare_digest(value, existing):
                        raise Denied
            except Missing:
                continue
            except Invalid:
                if other is slot and not replace:
                    raise
        payload = bytearray(name, "ascii") + b"\0"
        payload.extend(value)
        try:
            _Windows().write(name, payload)
        finally:
            _wipe(payload)
        with _use(target, slot) as stored:
            if not compare_digest(stored, value):
                raise Invalid
    finally:
        _wipe(value)


def clear(target: Target, slot: Slot) -> None:
    name = _name(target, slot)
    _Windows().remove(name)
    try:
        with _use(target, slot):
            raise Unavailable
    except Missing:
        return
