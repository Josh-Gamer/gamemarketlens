"""Closed R6 brand resources and their real CSS/manifest dependencies."""

from __future__ import annotations

import re
import struct

STABLE_WEB_FILES = frozenset(
    {
        "gmi-mark.svg",
        "gmi-login-mark.svg",
        "favicon.ico",
        "apple-touch-icon.png",
        "icon-192.png",
        "icon-512.png",
        "icon-maskable-512.png",
        "opengraph.png",
        "site.webmanifest",
    }
)
PUBLIC_PAGES = frozenset(
    {
        "/",
        "/research",
        "/library",
        "/account",
        "/login",
        "/methodology",
        "/administration",
    }
)
REPORT_PAGE = re.compile(r"/reports/report-[0-9a-f]{12}")
_CSS_ASSET = re.compile(r"assets/[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8,64}\.(woff|png|svg)")
_CSS_URL = re.compile(r"url\(\s*[\"']?([^\"'()\s]+)[\"']?\s*\)")
_PNG_SIZES = {
    "apple-touch-icon.png": (180, 180),
    "icon-192.png": (192, 192),
    "icon-512.png": (512, 512),
    "icon-maskable-512.png": (512, 512),
    "opengraph.png": (1200, 630),
}


def css_references(content: bytes) -> set[str]:
    references = set()
    for value in _CSS_URL.findall(content.decode("utf-8", "strict")):
        path = (
            value[1:] if value.startswith("/") else "assets/" + value.removeprefix("./")
        )
        if _CSS_ASSET.fullmatch(path) is None:
            raise ValueError("Unadmitted CSS resource.")
        references.add(path)
    return references


def manifest_references(value: object) -> set[str]:
    icons = [
        {
            "src": "/icon-192.png",
            "sizes": "192x192",
            "type": "image/png",
            "purpose": "any",
        },
        {
            "src": "/icon-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "any",
        },
        {
            "src": "/icon-maskable-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "maskable",
        },
    ]
    if value != {
        "name": "GameMarketLens",
        "short_name": "GameMarketLens",
        "scope": "/",
        "start_url": "/",
        "icons": icons,
    }:
        raise ValueError("Unadmitted Web manifest.")
    return {icon["src"][1:] for icon in icons}


def is_regional_han_font(name: str) -> bool:
    return (
        re.fullmatch(
            r"assets/gml-han-(?:cn|tw)-vf-[0-9]{2}-[A-Za-z0-9_-]{8,64}\.woff", name
        )
        is not None
    )


def validate_presentation_file(name: str, content: bytes) -> None:
    """Validate MIME signatures/dimensions without allocating decoded pixel buffers."""
    if name.endswith(".png"):
        if len(content) < 33 or content[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise ValueError("Invalid public PNG.")
        width, height = struct.unpack_from(">II", content, 16)
        if not (0 < width <= 2400 and 0 < height <= 1600):
            raise ValueError("Unbounded public PNG.")
        if name in _PNG_SIZES and (width, height) != _PNG_SIZES[name]:
            raise ValueError("Incorrect brand PNG size.")
    elif name == "favicon.ico":
        if len(content) < 54 or content[:6] != b"\x00\x00\x01\x00\x03\x00":
            raise ValueError("Invalid public icon.")
        for index, size in enumerate((16, 32, 48)):
            width, height, _colors, reserved, _planes, _bits, length, offset = (
                struct.unpack_from("<BBBBHHII", content, 6 + index * 16)
            )
            if (width, height, reserved) != (size, size, 0) or not (
                54 <= offset < offset + length <= len(content)
            ):
                raise ValueError("Invalid public icon entry.")
    elif name.endswith(".woff"):
        maximum = 1024 * 1024 if is_regional_han_font(name) else 65536
        if not 44 <= len(content) <= maximum or content[:4] != b"wOFF":
            raise ValueError("Invalid public font.")
        length, tables, reserved = struct.unpack_from(">IHH", content, 8)
        if length != len(content) or not 0 < tables <= 64 or reserved != 0:
            raise ValueError("Invalid public font header.")
