"""R6 public brand bytes and genuine reference edges, with closed negative cases."""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.api.web_bundle import WebBundleError, load_protected_bundle

if TYPE_CHECKING:
    from test_web_bundle import CSS, save_descriptor, write_bundle
else:
    from tests.unit.test_web_bundle import CSS, save_descriptor, write_bundle

FONT = "assets/GMLText-Regular-abcdefgh.woff"
PUBLIC = (
    "gmi-login-mark.svg",
    "favicon.ico",
    "apple-touch-icon.png",
    "icon-192.png",
    "icon-512.png",
    "icon-maskable-512.png",
    "opengraph.png",
    "site.webmanifest",
)


def replace_member(
    root: Path, descriptor: dict[str, Any], name: str, content: bytes
) -> None:
    (root / name).write_bytes(content)
    record = next(item for item in descriptor["files"] if item["path"] == name)
    record.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
    save_descriptor(root, descriptor)


def write_brand_bundle(root: Path) -> dict[str, Any]:
    data = write_bundle(root)
    repository = Path(__file__).resolve().parents[3]
    extra = {
        name: (repository / "frontend/public" / name).read_bytes() for name in PUBLIC
    }
    extra[FONT] = (
        repository / "frontend/src/assets/fonts/GMLText-Regular.woff"
    ).read_bytes()
    for name, content in extra.items():
        (root / name).write_bytes(content)
        data["files"].append(
            {
                "path": name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "imports": sorted(
                    ["icon-192.png", "icon-512.png", "icon-maskable-512.png"]
                )
                if name == "site.webmanifest"
                else [],
                "dynamic_imports": [],
            }
        )
    data["files"].sort(key=lambda item: item["path"])
    entry = next(item for item in data["files"] if item["path"] == "index.html")
    entry["imports"] = sorted(
        entry["imports"]
        + [
            "favicon.ico",
            "apple-touch-icon.png",
            "site.webmanifest",
            "opengraph.png",
        ]
    )
    tags = (
        '<link rel="icon" href="/favicon.ico">'
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">'
        '<link rel="manifest" href="/site.webmanifest">'
        '<meta property="og:image" content="/opengraph.png">'
    )
    replace_member(
        root,
        data,
        "index.html",
        (root / "index.html")
        .read_bytes()
        .replace(b"</head>", tags.encode() + b"</head>"),
    )
    css = next(item for item in data["files"] if item["path"] == CSS)
    css["imports"] = [FONT]
    replace_member(root, data, CSS, ('@font-face{src:url("/' + FONT + '")}').encode())
    return data


def test_brand_graph_binds_real_metadata_manifest_and_font_edges(
    tmp_path: Path,
) -> None:
    write_brand_bundle(tmp_path)
    loaded = load_protected_bundle(tmp_path)
    assert len(loaded) == 15
    assert loaded["gmi-login-mark.svg"].media_type == "image/svg+xml"
    assert b'fill="#086a71"' in loaded["gmi-login-mark.svg"].content
    assert loaded[FONT].media_type == "font/woff"
    assert loaded["site.webmanifest"].media_type == "application/manifest+json"
    assert loaded["favicon.ico"].media_type == "image/x-icon"
    assert loaded["opengraph.png"].media_type == "image/png"
    assert len(loaded[FONT].content) < 65536


@pytest.mark.parametrize(
    "failure",
    [
        "css-external",
        "css-private",
        "css-unregistered",
        "metadata-unregistered",
        "metadata-private",
        "manifest-external",
        "manifest-extra",
        "manifest-scope",
        "manifest-size",
        "manifest-duplicate",
        "png-signature",
        "png-size",
        "woff-size",
        "ico-entry",
        "invented-edge",
    ],
)
def test_brand_graph_fails_closed(tmp_path: Path, failure: str) -> None:
    data = write_brand_bundle(tmp_path)
    name = CSS
    content = (tmp_path / name).read_bytes()
    if failure == "css-external":
        content = b'@font-face{src:url("https://external.invalid/font.woff")}'
    elif failure == "css-private":
        content = b'body{background:url("/api/v1/reports/report-000000000001")} '
    elif failure == "css-unregistered":
        content = b'@font-face{src:url("/assets/missing-abcdefgh.woff")}'
    elif failure.startswith("metadata-"):
        name = "index.html"
        target = (
            b"/api/v1/reports/report-000000000001"
            if failure.endswith("private")
            else b"/assets/missing-abcdefgh.png"
        )
        content = (tmp_path / name).read_bytes().replace(b"/opengraph.png", target)
    elif failure.startswith("manifest-"):
        name = "site.webmanifest"
        manifest = json.loads((tmp_path / name).read_bytes())
        if failure == "manifest-external":
            manifest["icons"][0]["src"] = "https://external.invalid/icon.png"
        elif failure == "manifest-extra":
            manifest["serviceworker"] = {"src": "/worker.js"}
        elif failure == "manifest-scope":
            manifest["scope"] = "/api/"
        elif failure == "manifest-size":
            manifest["icons"][0]["sizes"] = "512x512"
        content = json.dumps(manifest).encode()
        if failure == "manifest-duplicate":
            content = content.replace(b"{", b'{"name":"GameMarketLens",', 1)
    elif failure.startswith("png-"):
        name = "opengraph.png"
        content = (tmp_path / name).read_bytes()
        content = (
            b"BAD" + content[3:]
            if failure.endswith("signature")
            else (content[:16] + struct.pack(">I", 999999) + content[20:])
        )
    elif failure == "woff-size":
        name = FONT
        content = (tmp_path / name).read_bytes()
        content = content[:8] + struct.pack(">I", 44) + content[12:]
    elif failure == "ico-entry":
        name = "favicon.ico"
        content = (tmp_path / name).read_bytes()
        content = content[:18] + struct.pack("<I", 999999) + content[22:]
    elif failure == "invented-edge":
        record = next(item for item in data["files"] if item["path"] == CSS)
        record["imports"] = sorted([FONT, "opengraph.png"])
    replace_member(tmp_path, data, name, content)
    with pytest.raises(WebBundleError, match="^Protected web bundle is unavailable.$"):
        load_protected_bundle(tmp_path)
