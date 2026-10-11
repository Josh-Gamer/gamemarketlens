"""Synthetic bundle fixtures and admission negatives; no existing user files."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from game_market_intel.api import web_bundle
from game_market_intel.api.web_bundle import (
    MAX_DESCRIPTOR_BYTES,
    MAX_FILE_BYTES,
    WEB_DESCRIPTOR,
    WebBundleError,
    bundle_root,
    load_protected_bundle,
)

PRIMARY = "assets/index-abcdefgh.js"
LAZY = "assets/RecentReportsEntry-abcdefgh.js"
CSS = "assets/index-abcdefgh.css"
LAZY_CSS = "assets/RecentReportsEntry-abcdefgh.css"


def write_bundle(
    root: Path, *, label: str = "Synthetic", profile: str = "protected"
) -> dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    (root / "assets").mkdir(exist_ok=True)
    files = {
        "index.html": (
            "<!doctype html><html><head>"
            f'<meta name="gmi-build-profile" content="{profile}">'
            '<link rel="icon" href="/gmi-mark.svg">'
            f'<link rel="stylesheet" href="/{CSS}"></head><body><h1>{label}</h1>'
            f'<script type="module" src="/{PRIMARY}"></script></body></html>'
        ).encode(),
        "gmi-mark.svg": b'<svg xmlns="http://www.w3.org/2000/svg"/>',
        PRIMARY: f'import("./{Path(LAZY).name}");'.encode(),
        LAZY: b"export const recent = true;",
        CSS: b"body{margin:0}",
        LAZY_CSS: b"main{display:block}",
    }
    imports = {"index.html": [PRIMARY, CSS, "gmi-mark.svg"], LAZY: [LAZY_CSS]}
    records = []
    for name, content in sorted(files.items()):
        (root / name).write_bytes(content)
        records.append(
            {
                "path": name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "imports": sorted(imports.get(name, [])),
                "dynamic_imports": [LAZY] if name == PRIMARY else [],
            }
        )
    result = {
        "schema_version": 1,
        "profile": profile,
        "base": "/",
        "entry": "index.html",
        "files": records,
    }
    save_descriptor(root, result)
    return result


def save_descriptor(root: Path, data: dict[str, Any]) -> None:
    (root / WEB_DESCRIPTOR).write_text(json.dumps(data) + "\n", encoding="utf-8")


@pytest.mark.parametrize("count", [64, 65, 66])
def test_finite_reachable_file_inventory(tmp_path: Path, count: int) -> None:
    data = write_bundle(tmp_path)
    primary = next(item for item in data["files"] if item["path"] == PRIMARY)
    for index in range(len(data["files"]), count):
        name = f"assets/extra{index}-abcdefgh.js"
        content = b"export {};"
        (tmp_path / name).write_bytes(content)
        data["files"].append(
            {
                "path": name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "imports": [],
                "dynamic_imports": [],
            }
        )
        primary["dynamic_imports"].append(name)
    primary["dynamic_imports"].sort()
    data["files"].sort(key=lambda item: item["path"])
    save_descriptor(tmp_path, data)
    assert web_bundle.MAX_FILES == 65
    if count <= 65:
        assert len(load_protected_bundle(tmp_path)) == count
    else:
        with pytest.raises(WebBundleError):
            load_protected_bundle(tmp_path)


def test_load_binds_whole_build_and_retains_immutable_bytes(tmp_path: Path) -> None:
    write_bundle(tmp_path)
    loaded = load_protected_bundle(tmp_path)
    assert len(loaded) == 6
    before = loaded[PRIMARY].content
    (tmp_path / PRIMARY).write_bytes(b"changed after startup")
    assert loaded[PRIMARY].content == before
    assert loaded[PRIMARY].sha256 == hashlib.sha256(before).hexdigest()
    assert loaded["index.html"].media_type == "text/html"
    assert loaded["gmi-mark.svg"].media_type == "image/svg+xml"
    assert loaded[CSS].media_type == "text/css"
    with pytest.raises(TypeError):
        loaded[PRIMARY] = loaded[PRIMARY]  # type: ignore[index]
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", True),
        ("schema_version", 2),
        ("profile", "local"),
        ("profile", "unknown"),
        ("profile", None),
        ("base", "/other/"),
        ("entry", "legacy.html"),
        ("files", []),
        ("unknown", "SYNTHETIC-CANARY"),
    ],
)
def test_closed_descriptor_rejects_unknown_and_local(
    tmp_path: Path, field: str, value: Any
) -> None:
    data = write_bundle(tmp_path)
    data[field] = value
    save_descriptor(tmp_path, data)
    with pytest.raises(WebBundleError, match="^Protected web bundle is unavailable.$"):
        load_protected_bundle(tmp_path)


@pytest.mark.parametrize(
    "path",
    [
        "../outside.js",
        "/index.html",
        "C:/index.html",
        "assets\\index-abcdefgh.js",
        "assets/index-abcdefgh.js:private",
        "assets/%2e%2e/secret.js",
        "assets/../index.html",
        "assets/index-abcdefgh.js\x00",
        "assets/index-abcdefgh.js.map",
        ".env",
        "legacy.html",
    ],
)
def test_manifest_paths_rejected_before_content_reads(
    tmp_path: Path, path: str
) -> None:
    data = write_bundle(tmp_path)
    data["files"][0]["path"] = path
    save_descriptor(tmp_path, data)
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


@pytest.mark.parametrize(
    "failure",
    [
        "duplicate",
        "case-conflict",
        "missing",
        "tampered",
        "mixed",
        "orphan",
        "bad-hash",
        "bad-size",
        "bool-size",
        "extra-field",
        "missing-field",
        "too-many",
        "duplicate-import",
        "self-import",
        "missing-import",
        "invalid-import",
        "unsorted",
    ],
)
def test_file_and_graph_contract_failures(tmp_path: Path, failure: str) -> None:
    data = write_bundle(tmp_path)
    first = data["files"][0]
    if failure == "duplicate":
        data["files"].append(dict(first))
    elif failure == "case-conflict":
        data["files"].append({**first, "path": first["path"].upper()})
    elif failure == "missing":
        (tmp_path / LAZY_CSS).unlink()
    elif failure == "tampered":
        (tmp_path / PRIMARY).write_bytes(b"TAMPERED")
    elif failure == "mixed":
        (tmp_path / PRIMARY).write_bytes(b"M" * (tmp_path / PRIMARY).stat().st_size)
    elif failure == "orphan":
        (tmp_path / "assets/orphan-abcdefgh.js").write_bytes(b"orphan")
    elif failure == "bad-hash":
        first["sha256"] = "0" * 64
    elif failure == "bad-size":
        first["bytes"] = -1
    elif failure == "bool-size":
        first["bytes"] = True
    elif failure == "extra-field":
        first["extra"] = "not-allowed"
    elif failure == "missing-field":
        del first["sha256"]
    elif failure == "too-many":
        data["files"] *= 12
    elif failure == "duplicate-import":
        first["imports"] = [PRIMARY, PRIMARY]
    elif failure == "self-import":
        first["imports"] = [first["path"]]
    elif failure == "missing-import":
        first["imports"] = ["assets/missing-abcdefgh.js"]
    elif failure == "invalid-import":
        first["imports"] = [False]
    elif failure == "unsorted":
        data["files"].reverse()
    save_descriptor(tmp_path, data)
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


@pytest.mark.parametrize(
    "failure",
    ["descriptor-size", "file-size", "json-depth", "json-duplicate", "directory"],
)
def test_bounded_input_and_regular_file_requirement(
    tmp_path: Path, failure: str
) -> None:
    write_bundle(tmp_path)
    if failure == "descriptor-size":
        (tmp_path / WEB_DESCRIPTOR).write_bytes(b" " * (MAX_DESCRIPTOR_BYTES + 1))
    elif failure == "file-size":
        with (tmp_path / PRIMARY).open("wb") as stream:
            stream.truncate(MAX_FILE_BYTES + 1)
    elif failure == "json-depth":
        (tmp_path / WEB_DESCRIPTOR).write_text("[" * 100 + "]" * 100, encoding="utf-8")
    elif failure == "json-duplicate":
        raw = (tmp_path / WEB_DESCRIPTOR).read_text(encoding="utf-8")
        (tmp_path / WEB_DESCRIPTOR).write_text(
            raw.replace('{"schema_version":', '{"profile":"local","schema_version":'),
            encoding="utf-8",
        )
    elif failure == "directory":
        (tmp_path / PRIMARY).unlink()
        (tmp_path / PRIMARY).mkdir()
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


def test_unknown_sensitive_name_is_not_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    (tmp_path / ".env").write_bytes(b"SYNTHETIC-CANARY")
    reader = Mock(side_effect=AssertionError("No file content may be read."))
    monkeypatch.setattr(web_bundle, "_read_regular", reader)
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)
    reader.assert_not_called()


def test_hardlink_to_task_fixture_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "bundle"
    write_bundle(root)
    outside = tmp_path / "synthetic-outside"
    outside.write_bytes(b"task fixture")
    (root / PRIMARY).unlink()
    os.link(outside, root / PRIMARY)
    with pytest.raises(WebBundleError):
        load_protected_bundle(root)


@pytest.mark.parametrize(
    "html",
    [
        '<meta name="gmi-build-profile" content="local">',
        "",
        '<meta name="gmi-build-profile" content="protected">' * 2,
        '<meta name="gmi-build-profile" content="protected" content="local">',
        '<base href="/"><meta name="gmi-build-profile" content="protected">',
    ],
)
def test_profile_and_html_binding_cannot_be_relabelled(
    tmp_path: Path, html: str
) -> None:
    data = write_bundle(tmp_path)
    path = tmp_path / "index.html"
    content = path.read_bytes().replace(
        b'<meta name="gmi-build-profile" content="protected">', html.encode()
    )
    path.write_bytes(content)
    record = next(item for item in data["files"] if item["path"] == "index.html")
    record.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
    save_descriptor(tmp_path, data)
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


def test_html_references_must_match_build_graph(tmp_path: Path) -> None:
    data = write_bundle(tmp_path)
    record = next(item for item in data["files"] if item["path"] == "index.html")
    record["imports"].append(LAZY)
    record["imports"].sort()
    save_descriptor(tmp_path, data)
    with pytest.raises(WebBundleError):
        load_protected_bundle(tmp_path)


def test_file_replacement_between_stat_and_open_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    path = tmp_path / PRIMARY
    replacement = tmp_path / "replacement"
    replacement.write_bytes(b"X" * path.stat().st_size)
    original_open = os.open

    def swap_then_open(selected: Path, flags: int) -> int:
        if selected == path:
            os.replace(replacement, path)
        return original_open(selected, flags)

    monkeypatch.setattr(os, "open", swap_then_open)
    with pytest.raises(WebBundleError):
        web_bundle._read_regular(path, MAX_FILE_BYTES)


def test_directory_link_to_task_fixture_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "bundle"
    outside = tmp_path / "outside"
    write_bundle(outside)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(outside), str(root))
    else:
        root.symlink_to(outside, target_is_directory=True)
    try:
        with pytest.raises(WebBundleError):
            load_protected_bundle(root)
    finally:
        if sys.platform == "win32":
            root.rmdir()
        else:
            root.unlink()


@pytest.mark.parametrize(
    "value", [None, "", "relative", "../outside", "bad\x00path", "\ud800"]
)
def test_root_configuration_is_explicit_and_bounded(value: object) -> None:
    with pytest.raises(WebBundleError):
        bundle_root(value)
