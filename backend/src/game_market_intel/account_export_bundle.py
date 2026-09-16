"""Small Windows/local-NTFS staging and no-clobber publication boundary."""

from __future__ import annotations

import ctypes
import hashlib
import os
import re
import stat
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from game_market_intel.account_export import (
    ExportBundle,
    ExportError,
    ExportReceipt,
    PublishedExportError,
)
from game_market_intel.account_export_projection import MAX_BYTES

_FIXED = frozenset(
    {
        "manifest.json",
        "account.json",
        "sessions.json",
        "reports.json",
        "cost.json",
        "authentication_attempts.json",
        "security_audit_events.json",
    }
)


def validate_members(members: dict[str, bytes]) -> None:
    if not _FIXED.issubset(members) or any(
        name not in _FIXED
        and re.fullmatch(
            r"artifacts/report-[0-9a-f]{12}/report\.(md|json)",
            name,
        )
        is None
        for name in members
    ):
        raise ExportError("integrity")
    if any(type(value) is not bytes for value in members.values()):
        raise ExportError("integrity")
    if sum(map(len, members.values())) > MAX_BYTES:
        raise ExportError("limit_exceeded")


@contextmanager
def _directory_guard(directory: Path) -> Iterator[None]:
    # Scope deliberately excludes network drives, non-NTFS and POSIX publication.
    # Directory handles deny rename/deletion while staging and publishing. Opening
    # each component without following reparse points avoids ancestor redirection.
    if (
        os.name != "nt"
        or not directory.is_absolute()
        or directory.drive.startswith("\\\\")
    ):
        raise ExportError("output_unavailable")
    if any(part in (".", "..") for part in directory.parts):
        raise ExportError("output_unavailable")
    kernel: Any = getattr(ctypes, "WinDLL")("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = ctypes.c_int
    kernel.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    kernel.GetDriveTypeW.restype = ctypes.c_uint32
    kernel.GetVolumeInformationW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_uint32,
    ]
    kernel.GetVolumeInformationW.restype = ctypes.c_int
    root = directory.anchor
    fs = ctypes.create_unicode_buffer(32)
    if (
        kernel.GetDriveTypeW(root) != 3
        or not kernel.GetVolumeInformationW(
            root,
            None,
            0,
            None,
            None,
            None,
            fs,
            32,
        )
        or fs.value != "NTFS"
    ):
        raise ExportError("output_unavailable")
    handles: list[int] = []
    try:
        for component in (*reversed(directory.parents), directory):
            handle = kernel.CreateFileW(
                str(component),
                0x80,
                0x1 | 0x2,
                None,
                3,
                0x02000000 | 0x00200000,
                None,
            )
            if handle == ctypes.c_void_p(-1).value:
                raise ExportError("output_unavailable")
            handles.append(handle)
            info = component.lstat()
            if not stat.S_ISDIR(info.st_mode) or (
                getattr(info, "st_file_attributes", 0) & 0x400
            ):
                raise ExportError("output_unavailable")
        yield
    finally:
        for handle in reversed(handles):
            kernel.CloseHandle(handle)


def _verify_archive(path: Path, members: dict[str, bytes]) -> tuple[int, str]:
    with zipfile.ZipFile(path, "r") as archive:
        listed = archive.infolist()
        if (
            len(listed) != len(members)
            or {item.filename for item in listed} != members.keys()
        ):
            raise ExportError("integrity")
        if sum(item.file_size for item in listed) > MAX_BYTES:
            raise ExportError("limit_exceeded")
        for item in listed:
            expected = members[item.filename]
            if item.file_size != len(expected) or archive.read(item) != expected:
                raise ExportError("integrity")
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(65536):
            digest.update(block)
            size += len(block)
    return size, digest.hexdigest()


def publish_bundle(bundle: ExportBundle, directory: Path) -> ExportReceipt:
    validate_members(bundle.members)
    temporary = directory / (".gmi-export-" + bundle.export_id.hex + ".tmp")
    final = directory / ("gmi-export-" + bundle.export_id.hex + ".zip")
    owns_temporary = False
    published: PublishedExportError | None = None
    try:
        with _directory_guard(directory):
            try:
                with temporary.open("xb") as stream:
                    owns_temporary = True
                    with zipfile.ZipFile(
                        stream,
                        "w",
                        compression=zipfile.ZIP_DEFLATED,
                        allowZip64=False,
                    ) as archive:
                        for name, content in sorted(bundle.members.items()):
                            archive.writestr(name, content)
                    stream.flush()
                    os.fsync(stream.fileno())
                size, digest = _verify_archive(temporary, bundle.members)
                # Prepare safe immutable metadata before irreversible publication.
                receipt = ExportReceipt(
                    bundle.export_id, bundle.record_count, size, digest
                )
                incomplete = PublishedExportError(receipt)
                # Windows MoveFile semantics: an existing destination fails. No
                # exists-then-overwrite, replace(), copy, or cross-volume fallback.
                os.rename(temporary, final)
                published = incomplete
                owns_temporary = False
                return receipt
            finally:
                if owns_temporary:
                    try:
                        temporary.unlink()
                        owns_temporary = False
                    except OSError:
                        pass
    except BaseException as error:
        if published is not None:
            raise published from None
        category = (
            "interrupted"
            if isinstance(error, KeyboardInterrupt)
            else "output_unavailable"
        )
        if isinstance(error, ExportError):
            raise ExportError(error.category, cleanup_pending=owns_temporary) from None
        if category == "interrupted":
            raise ExportError("interrupted", cleanup_pending=owns_temporary) from None
        raise ExportError(
            "output_unavailable", cleanup_pending=owns_temporary
        ) from None
