"""Browser/CDN cache safety, including downloads, redirects and outer failures."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import httpx2
import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from starlette.responses import RedirectResponse, Response

from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.api.web_cache import PUBLIC_ASSET_CACHE

if TYPE_CHECKING:
    from test_bff_application_resources import ResourceProbe
    from test_protected_web_app import ORIGIN, inputs
    from test_web_bundle import PRIMARY, write_bundle
else:
    from tests.integration.test_protected_web_app import ORIGIN, inputs
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_web_bundle import PRIMARY, write_bundle

CACHE_HEADERS = ("cache-control", "cdn-cache-control", "cloudflare-cdn-cache-control")


def private(response: httpx2.Response) -> None:
    assert all(response.headers[name] == "no-store" for name in CACHE_HEADERS)


# Complete Common static files list in Render's September 25, 2026 documentation,
# plus non-cacheable JSON/Markdown to check the default-private invariant.
@pytest.mark.parametrize(
    "extension",
    (
        "7z avi avif bin bmp bz2 class css csv dmg doc docx eot ejs eps exe flac "
        "gif gz ico iso jar jpeg jpg js mid midi mkv mp3 mp4 ogg otf pdf pict "
        "pls png ppt pptx ps rar svg svgz swf tar tif tiff ttf webm webp woff "
        "woff2 xls xlsx zip zst json md"
    ).split(),
)
@pytest.mark.parametrize(
    "status",
    [200, 206, 301, 302, 303, 400, 401, 403, 404, 405, 409, 410, 429, 500, 503],
)
def test_private_response_overrides_even_higher_priority_cache_headers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extension: str, status: int
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())

    async def download(request: Request) -> Response:
        return Response(
            request.headers.get("x-synthetic-owner", "anonymous"),
            status_code=status,
            headers={
                "Content-Disposition": f'attachment; filename="report.{extension}"',
                "Cache-Control": "public, max-age=9999",
                "CDN-Cache-Control": "public, max-age=9999",
                "Cloudflare-CDN-Cache-Control": "public, max-age=9999",
                "Location": "/",
            },
        )

    app.add_route("/download." + extension, download, methods=["GET", "HEAD"])
    with TestClient(app, base_url=ORIGIN) as client:
        for owner in ("synthetic-A", "synthetic-B"):
            response = client.get(
                "/download." + extension,
                headers={"x-synthetic-owner": owner},
                follow_redirects=False,
            )
            assert response.status_code == status and response.text == owner
            private(response)
        private(client.head("/download." + extension, follow_redirects=False))


def test_actual_static_shell_errors_redirect_and_server_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = create_protected_web_app(inputs(tmp_path), factories=probe.factories())

    async def redirect(request: Request) -> Response:
        del request
        return RedirectResponse("/api/v1/session", status_code=303)

    async def fail(request: Request) -> Response:
        del request
        raise RuntimeError("SYNTHETIC-PRIVATE-ERROR")

    app.add_route("/redirect.csv", redirect)
    app.add_route("/fail.js", fail)
    app.add_middleware(RenderFreeIngress, host=ORIGIN.removeprefix("https://"))
    with TestClient(
        app, base_url=ORIGIN.replace("https:", "http:"), raise_server_exceptions=False
    ) as client:
        for method in ("GET", "HEAD"):
            response = client.request(method, "/" + PRIMARY)
            assert response.status_code == 200
            assert all(response.headers[h] == PUBLIC_ASSET_CACHE for h in CACHE_HEADERS)
            assert "set-cookie" not in response.headers
        for path in (
            "/",
            "/gmi-mark.svg",
            "/api/v1/session",
            "/api/v1/reports",
            "/assets/unknown-abcdefgh.js",
            "/missing.csv",
            "/redirect.csv",
        ):
            private(client.get(path, follow_redirects=False))
        private(client.post("/" + PRIMARY))
        private(client.get("/" + PRIMARY, headers={"Host": "internal:10000"}))
        private(client.post("/api/v1/research-reports/synthetic"))
        failed = client.get("/fail.js")
        private(failed)
        assert failed.status_code == 500
        assert "SYNTHETIC" not in failed.text


def test_new_build_old_page_and_rollback_do_not_mix_resource_versions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json

    from game_market_intel.api.web_bundle import WEB_DESCRIPTOR

    old_root, new_root = tmp_path / "old", tmp_path / "new"
    old_descriptor = write_bundle(old_root, label="Old build")
    new_root.mkdir()
    (new_root / "assets").mkdir()
    records = []
    for record in old_descriptor["files"]:
        name = record["path"].replace("abcdefgh", "ijklmnop")
        content = (old_root / record["path"]).read_bytes()
        content = content.replace(b"abcdefgh", b"ijklmnop")
        content = content.replace(b"Old build", b"New build")
        (new_root / name).write_bytes(content)
        records.append(
            {
                **record,
                "path": name,
                "bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "imports": [
                    x.replace("abcdefgh", "ijklmnop") for x in record["imports"]
                ],
                "dynamic_imports": [
                    x.replace("abcdefgh", "ijklmnop") for x in record["dynamic_imports"]
                ],
            }
        )
    (new_root / WEB_DESCRIPTOR).write_text(
        json.dumps({**old_descriptor, "files": records}), encoding="utf-8"
    )
    probe = ResourceProbe(monkeypatch)
    old_app = create_protected_web_app(inputs(old_root), factories=probe.factories())
    new_app = create_protected_web_app(inputs(new_root), factories=probe.factories())
    with TestClient(old_app, base_url=ORIGIN) as old_client:
        old_asset = old_client.get("/" + PRIMARY)
        old_shell = old_client.get("/")
        private(old_shell)
        assert b"Old build" in old_shell.content
        with TestClient(new_app, base_url=ORIGIN) as new_client:
            new_shell = new_client.get("/")
            private(new_shell)
            assert b"New build" in new_shell.content
            assert b"abcdefgh" not in new_shell.content
            missing_old = new_client.get("/" + PRIMARY)
            assert missing_old.status_code == 404
            private(missing_old)
            new_asset = new_client.get("/" + PRIMARY.replace("abcdefgh", "ijklmnop"))
            assert new_asset.status_code == 200
            assert new_asset.content != old_asset.content
            # A cached old file stays immutable; a missing old lazy file requires
            # the existing load-error boundary and a fresh shell on reload.
            assert old_client.get("/" + PRIMARY).content == old_asset.content
        # Rollback restores the old graph. A new-page missing chunk is uncached.
        assert old_client.get("/").content == old_shell.content
        missing_new = old_client.get("/" + PRIMARY.replace("abcdefgh", "ijklmnop"))
        assert missing_new.status_code == 404
        private(missing_new)
