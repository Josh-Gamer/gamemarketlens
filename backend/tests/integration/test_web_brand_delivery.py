"""R6 named-page refresh, real public brand MIME, and private-cache boundaries."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient

from game_market_intel.api.protected_web_app import create_protected_web_app

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_protected_web_app import ORIGIN, inputs
    from test_web_brand import FONT, PUBLIC, write_brand_bundle
else:
    from tests.integration.test_protected_web_app import ORIGIN, inputs
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_brand import FONT, PUBLIC, write_brand_bundle
CACHE = ("cache-control", "cdn-cache-control", "cloudflare-cdn-cache-control")


def test_named_pages_are_public_generic_shells_and_not_private_reports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_brand_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with TestClient(app, base_url=ORIGIN) as client:
        shell = client.get("/").content
        for path in (
            "/research",
            "/library",
            "/account",
            "/login",
            "/methodology",
            "/administration",
            "/reports/report-000000000001",
        ):
            for method in ("GET", "HEAD"):
                response = client.request(method, path)
                assert response.status_code == 200
                assert response.headers["content-type"].startswith("text/html")
                assert response.content == (shell if method == "GET" else b"")
                assert all(response.headers[key] == "no-store" for key in CACHE)
                assert "set-cookie" not in response.headers
            assert client.post(path).status_code == 405
        assert b"report-000000000001" not in shell
        assert client.get("/api/v1/reports/report-000000000001").status_code != 200
        for path in (
            "/reports/not-a-report",
            "/reports/report-000000000001/pdf",
            "/api/missing",
            "/assets/missing-abcdefgh.png",
            "/favicon-missing.ico",
            "/assets/missing-abcdefgh.woff",
            "/worker.js",
            "/site-other.webmanifest",
        ):
            response = client.get(path, follow_redirects=False)
            assert response.status_code == 404
            assert b"<html" not in response.content
            assert all(response.headers[key] == "no-store" for key in CACHE)


def test_brand_mime_head_and_cache_are_bound_to_admitted_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_brand_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())
    with TestClient(app, base_url=ORIGIN) as client:
        for name in (*PUBLIC, FONT):
            expected = (tmp_path / name).read_bytes()
            mime = (
                "font/woff"
                if name.endswith(".woff")
                else "application/manifest+json"
                if name.endswith(".webmanifest")
                else "image/svg+xml"
                if name.endswith(".svg")
                else "image/x-icon"
                if name.endswith(".ico")
                else "image/png"
            )
            for method in ("GET", "HEAD"):
                response = client.request(method, "/" + name)
                assert response.status_code == 200
                assert response.headers["content-type"].split(";")[0] == mime
                assert response.headers["content-length"] == str(len(expected))
                assert response.content == (expected if method == "GET" else b"")
                cache = (
                    "public, max-age=31536000, immutable"
                    if name == FONT
                    else "no-store"
                )
                assert all(response.headers[key] == cache for key in CACHE)
                assert response.headers["x-content-type-options"] == "nosniff"
                assert "set-cookie" not in response.headers
