"""Finite, immutable protected-build admission and public static delivery."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from types import MappingProxyType
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from starlette.responses import Response

from game_market_intel.api.bff_report_history_http import safe_report_error
from game_market_intel.api.web_cache import PUBLIC_ASSET_CACHE, PUBLIC_ASSET_MARKER
from game_market_intel.api.web_presentation import (
    PUBLIC_PAGES,
    REPORT_PAGE,
    STABLE_WEB_FILES,
    css_references,
    is_regional_han_font,
    manifest_references,
    validate_presentation_file,
)

WEB_BUNDLE_ROOT = "GMI_WEB_BUNDLE_ROOT"
WEB_DESCRIPTOR = "gmi-web-bundle.json"
MAX_FILES = 65
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_TOTAL_BYTES = 24 * 1024 * 1024
MAX_OTHER_BYTES = 8 * 1024 * 1024
MAX_REGIONAL_FONT_BYTES = 18 * 1024 * 1024
MAX_REGIONAL_FONT_FILE_BYTES = 1024 * 1024
MAX_DESCRIPTOR_BYTES = 64 * 1024
_ASSET = re.compile(r"assets/[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8,64}\.(js|css|svg|png|woff)")
_MIME = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".webmanifest": "application/manifest+json",
}


class WebBundleError(ValueError):
    """One fixed failure category; no path, content or nested exception."""


def _invalid() -> WebBundleError:
    return WebBundleError("Protected web bundle is unavailable.")


def bundle_root(value: object) -> Path:
    if (
        type(value) is not str
        or not value
        or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)
    ):
        raise _invalid()
    try:
        if len(value.encode("utf-8", "strict")) > 4096:
            raise _invalid()
    except UnicodeError:
        raise _invalid() from None
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or "." in path.parts:
        raise _invalid()
    # The configured root may have a Windows drive. Members never may.
    if os.name == "nt" and (str(path).startswith("\\\\") or ":" in str(path)[2:]):
        raise _invalid()
    return path


def _public_path(value: object) -> bool:
    return (
        type(value) is str
        and len(value) <= 180
        and (
            value == "index.html"
            or value in STABLE_WEB_FILES
            or _ASSET.fullmatch(value) is not None
        )
    )


def _metadata(path: Path, *, directory: bool = False) -> os.stat_result:
    info = path.lstat()
    if (
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode))
        or (not directory and info.st_nlink != 1)
    ):
        raise _invalid()
    return info


def _read_regular(path: Path, maximum: int) -> bytes:
    before = _metadata(path)
    if not 0 < before.st_size <= maximum:
        raise _invalid()
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or (opened.st_dev, opened.st_ino, opened.st_size)
            != (before.st_dev, before.st_ino, before.st_size)
        ):
            raise _invalid()
        if sys.platform == "win32":
            # Check the opened handle before reading. A changed parent junction
            # cannot redirect an admitted name to an outside file's contents.
            import ctypes
            import msvcrt
            from ctypes import wintypes

            final_name = ctypes.WinDLL(
                "kernel32", use_last_error=True
            ).GetFinalPathNameByHandleW
            final_name.argtypes = [
                wintypes.HANDLE,
                wintypes.LPWSTR,
                wintypes.DWORD,
                wintypes.DWORD,
            ]
            final_name.restype = wintypes.DWORD
            buffer = ctypes.create_unicode_buffer(32768)
            length = final_name(
                msvcrt.get_osfhandle(descriptor), buffer, len(buffer), 0
            )
            if not 0 < length < len(buffer):
                raise _invalid()
            actual = buffer.value.removeprefix("\\\\?\\")
            if os.path.normcase(actual) != os.path.normcase(str(path)):
                raise _invalid()
        for ancestor in (path.parent, *path.parent.parents):
            _metadata(ancestor, directory=True)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(descriptor)
        if (
            len(raw) != before.st_size
            or len(raw) > maximum
            or after.st_size != opened.st_size
            or after.st_mtime_ns != opened.st_mtime_ns
        ):
            raise _invalid()
        return raw
    finally:
        os.close(descriptor)


def _inventory(root: Path) -> set[str]:
    for ancestor in (root, *root.parents):
        _metadata(ancestor, directory=True)
    names: set[str] = set()
    pending = [(root, "")]
    while pending:
        directory, prefix = pending.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                name = prefix + entry.name
                path = directory / entry.name
                if name in {"assets", ".vite"}:
                    _metadata(path, directory=True)
                    pending.append((path, name + "/"))
                else:
                    if not (
                        _public_path(name)
                        or name in {WEB_DESCRIPTOR, ".vite/manifest.json"}
                    ):
                        raise _invalid()
                    info = _metadata(path)
                    cap = (
                        MAX_DESCRIPTOR_BYTES
                        if name.endswith(".json")
                        else MAX_FILE_BYTES
                    )
                    if not 0 < info.st_size <= cap:
                        raise _invalid()
                    names.add(name)
                    if len(names) > MAX_FILES + 2:
                        raise _invalid()
    if len({name.casefold() for name in names}) != len(names):
        raise _invalid()
    return names


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _invalid()
        result[key] = value
    return result


def _json(raw: bytes) -> Any:
    text = raw.decode("utf-8", "strict")
    depth = 0
    quoted = escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 5:
                raise _invalid()
        elif char in "]}":
            depth -= 1
    return json.loads(text, object_pairs_hook=_unique)


class _HtmlReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paths: set[str] = set()
        self.profiles: list[str | None] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if len(values) != len(attrs):
            raise _invalid()
        if tag == "base" or (
            tag == "script"
            and (values.get("type") != "module" or not values.get("src"))
        ):
            raise _invalid()
        if tag == "meta" and values.get("name") == "gmi-build-profile":
            self.profiles.append(values.get("content"))
        for name, value in attrs:
            if name in {"src", "href"} or (
                tag == "meta"
                and values.get("property") == "og:image"
                and name == "content"
            ):
                if (
                    not value
                    or not value.startswith("/")
                    or not _public_path(value[1:])
                ):
                    raise _invalid()
                self.paths.add(value[1:])


@dataclass(frozen=True, slots=True)
class WebFile:
    content: bytes
    media_type: str
    sha256: str


def load_protected_bundle(root: Path) -> Mapping[str, WebFile]:
    """Validate a whole build, then retain only immutable admitted public bytes."""
    try:
        names = _inventory(root)
        data = _json(_read_regular(root / WEB_DESCRIPTOR, MAX_DESCRIPTOR_BYTES))
        if (
            type(data) is not dict
            or data.keys() != {"schema_version", "profile", "base", "entry", "files"}
            or type(data["schema_version"]) is not int
            or data["schema_version"] != 1
            or data["profile"] != "protected"
            or data["base"] != "/"
            or data["entry"] != "index.html"
            or type(data["files"]) is not list
            or not 4 <= len(data["files"]) <= MAX_FILES
        ):
            raise _invalid()
        records: dict[str, Any] = {}
        total = regional_fonts = other = 0
        for record in data["files"]:
            if (
                type(record) is not dict
                or record.keys()
                != {"path", "bytes", "sha256", "imports", "dynamic_imports"}
                or not _public_path(record["path"])
                or type(record["bytes"]) is not int
                or not 0 < record["bytes"] <= MAX_FILE_BYTES
                or type(record["sha256"]) is not str
                or re.fullmatch(r"[0-9a-f]{64}", record["sha256"]) is None
            ):
                raise _invalid()
            name = record["path"]
            if name in records:
                raise _invalid()
            for field in ("imports", "dynamic_imports"):
                refs = record[field]
                if (
                    type(refs) is not list
                    or len(refs) > MAX_FILES
                    or any(not _public_path(ref) for ref in refs)
                    or refs != sorted(set(refs))
                    or name in refs
                ):
                    raise _invalid()
            total += record["bytes"]
            if is_regional_han_font(name):
                if record["bytes"] > MAX_REGIONAL_FONT_FILE_BYTES:
                    raise _invalid()
                regional_fonts += record["bytes"]
            else:
                other += record["bytes"]
            records[name] = record
        if (
            list(records) != sorted(records)
            or total > MAX_TOTAL_BYTES
            or regional_fonts > MAX_REGIONAL_FONT_BYTES
            or other > MAX_OTHER_BYTES
            or not {"index.html", "gmi-mark.svg"} <= records.keys()
            or names - {WEB_DESCRIPTOR, ".vite/manifest.json"} != records.keys()
        ):
            raise _invalid()
        seen: set[str] = set()
        pending = ["index.html"]
        # This exact brand asset is consumed by the hosted Auth0 page.
        if "gmi-login-mark.svg" in records:
            pending.append("gmi-login-mark.svg")
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            if name not in records:
                raise _invalid()
            seen.add(name)
            pending.extend(records[name]["imports"] + records[name]["dynamic_imports"])
        if seen != records.keys():
            raise _invalid()
        loaded: dict[str, WebFile] = {}
        for name, record in records.items():
            content = _read_regular(root / name, record["bytes"])
            digest = hashlib.sha256(content).hexdigest()
            if len(content) != record["bytes"] or digest != record["sha256"]:
                raise _invalid()
            validate_presentation_file(name, content)
            expected_refs = (
                css_references(content)
                if name.endswith(".css")
                else manifest_references(_json(content))
                if name == "site.webmanifest"
                else None
            )
            if expected_refs is not None and (
                expected_refs != set(record["imports"]) or record["dynamic_imports"]
            ):
                raise _invalid()
            loaded[name] = WebFile(content, _MIME[Path(name).suffix], digest)
        html = _HtmlReferences()
        html.feed(loaded["index.html"].content.decode("utf-8", "strict"))
        html.close()
        if (
            html.profiles != ["protected"]
            or html.paths != set(records["index.html"]["imports"])
            or records["index.html"]["dynamic_imports"]
            or not any(p.endswith(".js") for p in html.paths)
        ):
            raise _invalid()
        return MappingProxyType(loaded)
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
        raise _invalid() from None


class WebBundleResources:
    """One static owner per app, populated only after full startup succeeds."""

    def __init__(self, expected_origin: str) -> None:
        self.files: Mapping[str, WebFile] | None = None
        self._host = urlsplit(expected_origin).netloc.encode("ascii")

    async def respond(self, request: Request) -> Response:
        path = request.scope["path"]
        raw = request.scope.get("raw_path")
        hosts = [value for key, value in request.scope["headers"] if key == b"host"]
        if (
            request.scope["scheme"] != "https"
            or hosts != [self._host]
            or type(raw) is not bytes
            or raw != path.encode("ascii", "replace")
        ):
            return safe_report_error(404, "not_found")
        shell = path in PUBLIC_PAGES or REPORT_PAGE.fullmatch(path) is not None
        name = "index.html" if shell else path.removeprefix("/")
        selected = self.files.get(name) if self.files is not None else None
        if selected is None:
            return safe_report_error(404, "not_found")
        public = _ASSET.fullmatch(name) is not None
        request.scope[PUBLIC_ASSET_MARKER] = public
        return Response(
            b"" if request.method == "HEAD" else selected.content,
            media_type=selected.media_type,
            headers={
                "Content-Length": str(len(selected.content)),
                # Only admitted content-hashed public assets survive reloads.
                # The shell and stable-name mark must follow the current build.
                "Cache-Control": PUBLIC_ASSET_CACHE if public else "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "same-origin",
            },
        )

    def attach(self, app: FastAPI) -> None:
        # Only named product pages and a strict report-id shape receive the shell.
        paths = (
            *sorted(PUBLIC_PAGES),
            "/reports/{report_id}",
            *("/" + name for name in sorted(STABLE_WEB_FILES)),
            "/assets/{asset_name:path}",
        )
        for path in paths:
            app.add_route(
                path, self.respond, methods=["GET", "HEAD"], include_in_schema=False
            )
