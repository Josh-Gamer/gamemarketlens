"""Canonical Render origin admission using the existing factory and fixtures."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api import render_entry

if TYPE_CHECKING:
    from test_bff_application_config import CANARY, DisabledInputs
    from test_bff_application_resources import ResourceProbe
    from test_render_entry import HOST, ORIGIN, render_inputs
    from test_web_bundle import CSS, PRIMARY, write_bundle
else:
    from tests.unit.test_bff_application_config import CANARY, DisabledInputs
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_render_entry import HOST, ORIGIN, render_inputs
    from tests.unit.test_web_bundle import CSS, PRIMARY, write_bundle

CUSTOM_HOST = "gmi.example.test"
CUSTOM_ORIGIN = "https://" + CUSTOM_HOST


@pytest.mark.parametrize(
    ("field", "value"),
    [
        *[
            ("GMI_BFF_EXPECTED_ORIGIN", origin)
            for origin in (
                "",
                "*",
                "https://*.example.test",
                "http://gmi.example.test",
                "https://user:password@gmi.example.test",
                CUSTOM_ORIGIN + ":443",
                CUSTOM_ORIGIN + ":8443",
                CUSTOM_ORIGIN + "/",
                CUSTOM_ORIGIN + "/path",
                CUSTOM_ORIGIN + "?q=1",
                CUSTOM_ORIGIN + "#fragment",
                CUSTOM_ORIGIN + "?",
                CUSTOM_ORIGIN + "#",
                "https://gmi%2eexample.test",
                "https://gmi.example.test%2f",
                "https://gmi.example.test\\other",
                "https://gmi.example.test.",
                "https://GMI.example.test",
                "https://gmi.例子.test",
                "https://127.0.0.1",
                "https://[::1]",
                "https://localhost",
                CUSTOM_ORIGIN + ",https://other.example.test",
                CUSTOM_ORIGIN + "\n",
                "https://onrender.com",
                ORIGIN,
                "https://other.onrender.com",
                CANARY,
            )
        ],
        ("GMI_RENDER_INGRESS", "tls-only-free"),
        ("GMI_RENDER_INGRESS", "custom"),
        ("GMI_RENDER_INGRESS", "tls-only-free-custom-origin "),
        ("RENDER", "false"),
        ("RENDER_EXTERNAL_HOSTNAME", CUSTOM_HOST),
        ("RENDER_EXTERNAL_HOSTNAME", HOST + ".attacker.test"),
        ("RENDER_EXTERNAL_HOSTNAME", "*.onrender.com"),
        ("RENDER_EXTERNAL_HOSTNAME", HOST + ":443"),
        ("RENDER_EXTERNAL_HOSTNAME", HOST.upper()),
        ("PGSSLROOTCERT", "system"),
        *[
            ("GMI_BFF_CALLBACK_URI", callback)
            for callback in (
                ORIGIN + "/api/v1/auth/callback",
                CUSTOM_ORIGIN + "/api/v1/auth/%63allback",
                CUSTOM_ORIGIN + "/api/v1/auth/callback?code=synthetic",
                CUSTOM_ORIGIN + ":443/api/v1/auth/callback",
                "https://other.example.test/api/v1/auth/callback",
            )
        ],
    ],
)
def test_invalid_custom_configuration_fails_before_resources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str, value: str
) -> None:
    values = render_inputs(tmp_path, custom=True)
    values[field] = value
    probe = ResourceProbe(monkeypatch)
    with pytest.raises(render_entry.RenderPreparationError) as caught:
        render_entry.prepare_render_app(values, factories=probe.factories())
    assert str(caught.value) == "Render preparation configuration invalid."
    assert not probe.events


@pytest.mark.parametrize("field", tuple(render_inputs(Path("/synthetic"), custom=True)))
def test_custom_missing_fields_never_read_ambient(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    values = render_inputs(tmp_path, custom=True)
    monkeypatch.setenv(field, values.pop(field))
    probe = ResourceProbe(monkeypatch)
    if field == "GMI_BFF_MODE":
        assert render_entry.prepare_render_app(values).routes == []
    elif field in {"GMI_BFF_IGDB_CLIENT_ID", "GMI_BFF_IGDB_CLIENT_SECRET"}:
        # Closed production startup does not require or read image credentials.
        render_entry.prepare_render_app(values, factories=probe.factories())
    else:
        with pytest.raises(render_entry.RenderPreparationError):
            render_entry.prepare_render_app(values, factories=probe.factories())
    assert not probe.events


@pytest.mark.parametrize(
    "hosts",
    [
        [],
        [b""],
        [HOST.encode()],
        [b"attacker.test"],
        [CUSTOM_HOST.upper().encode()],
        [(CUSTOM_HOST + ".").encode()],
        [(CUSTOM_HOST + ":443").encode()],
        [(CUSTOM_HOST + ":8443").encode()],
        [b"*.example.test"],
        [b"www.gmi.example.test"],
        [b"user@gmi.example.test"],
        [b"gmi%2eexample.test"],
        [b"gmi.example.test/path"],
        [b"gmi.example.test?query"],
        [b" gmi.example.test"],
        [b"gmi.example.test,attacker.test"],
        [CUSTOM_HOST.encode(), CUSTOM_HOST.encode()],
        [CUSTOM_HOST.encode(), HOST.encode()],
    ],
)
@pytest.mark.parametrize("scheme", ["http", "https"])
def test_raw_invalid_host_cannot_be_admitted_by_forwarding_headers(
    hosts: list[bytes], scheme: str
) -> None:
    async def run() -> None:
        messages: list[Message] = []

        async def child(scope: Scope, receive: Receive, send: Send) -> None:
            raise AssertionError("Rejected request reached application.")

        async def receive() -> Message:
            raise AssertionError("Rejected request consumed body.")

        async def send(message: Message) -> None:
            messages.append(message)

        scope: Scope = {
            "type": "http",
            "scheme": scheme,
            "method": "POST",
            "path": "/api/v1/auth/callback",
            "raw_path": b"/api/v1/auth/callback",
            "query_string": b"code=synthetic&state=synthetic",
            "headers": [
                *[(b"host", host) for host in hosts],
                (b"forwarded", b"host=gmi.example.test;proto=https"),
                (b"x-forwarded-host", CUSTOM_HOST.encode()),
                (b"x-forwarded-proto", b"https"),
            ],
        }
        await render_entry.RenderFreeIngress(child, host=CUSTOM_HOST)(
            scope, receive, send
        )
        assert messages[0]["status"] == 404
        headers = dict(messages[0]["headers"])
        assert headers[b"cache-control"] == b"no-store"
        assert b"location" not in headers and b"set-cookie" not in headers
        assert json.loads(messages[1]["body"]) == {"detail": "Not found."}

    asyncio.run(run())


@pytest.mark.parametrize("scheme", ["http", "https", "ws"])
def test_custom_ingress_preserves_scope_or_rejects_wrong_scheme(scheme: str) -> None:
    async def run() -> None:
        observed: list[Scope] = []
        messages: list[Message] = []
        scope: Scope = {
            "type": "http",
            "scheme": scheme,
            "method": "GET",
            "path": "/assets/index-abcdefgh.js",
            "raw_path": b"/%61ssets/index-abcdefgh.js",
            "query_string": b"synthetic=1",
            "headers": [(b"host", CUSTOM_HOST.encode()), (b"x-forwarded-for", b"fake")],
            "client": ("192.0.2.1", 1234),
        }

        async def child(value: Scope, receive: Receive, send: Send) -> None:
            observed.append(value)

        async def receive() -> Message:
            raise AssertionError("Must not consume a body.")

        async def send(message: Message) -> None:
            messages.append(message)

        await render_entry.RenderFreeIngress(child, host=CUSTOM_HOST)(
            scope, receive, send
        )
        if scheme == "http":
            assert observed == [{**scope, "scheme": "https"}]
            assert not messages
        else:
            assert not observed and messages[0]["status"] == 404
        assert scope["scheme"] == scheme

    asyncio.run(run())


def test_custom_static_bootstrap_and_old_host_never_redirect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    app = render_entry.prepare_render_app(
        render_inputs(tmp_path, custom=True), factories=probe.factories()
    )
    with TestClient(app, base_url="http://" + CUSTOM_HOST) as client:
        for path in (PRIMARY, CSS):
            response = client.get("/" + path)
            assert response.status_code == 200
            assert response.content == (tmp_path / path).read_bytes()
        same_origin = {"Origin": CUSTOM_ORIGIN, "Sec-Fetch-Site": "same-origin"}
        response = client.get("/api/v1/session", headers=same_origin)
        assert response.status_code == 200
        assert response.json()["data"]["authenticated"] is False
        for headers in (
            {"Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"},
            {"X-Forwarded-Origin": CUSTOM_ORIGIN, "Sec-Fetch-Site": "same-origin"},
        ):
            assert client.get("/api/v1/session", headers=headers).status_code == 403
        for path, expected in (
            ("/%61ssets/index-abcdefgh.js", 404),
            ("/api/v1/%73ession", 400),
            ("/api/v1/%72esearch-reports/igdb-game-profile", 503),
        ):
            response = client.get(path, headers=same_origin)
            assert response.status_code == expected
            assert "location" not in response.headers
        for method in ("GET", "POST", "DELETE"):
            for path in ("/", "/api/v1/auth/callback", "/api/v1/session"):
                response = client.request(
                    method,
                    path + "?code=synthetic&state=synthetic",
                    headers={"Host": HOST, **same_origin},
                    follow_redirects=False,
                )
                assert response.status_code == 404
                assert response.json() == {"detail": "Not found."}
                assert "location" not in response.headers
                assert "set-cookie" not in response.headers
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]


def test_import_and_disabled_mode_do_not_read_custom_or_ambient_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    spec = importlib.util.spec_from_file_location(
        "_gmi_render_import_probe", render_entry.__file__
    )
    assert spec is not None and spec.loader is not None
    isolated_module = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as isolated:
        isolated.setattr(os, "environ", DisabledInputs())
        spec.loader.exec_module(isolated_module)
    probe = ResourceProbe(monkeypatch)
    app = render_entry.prepare_render_app(
        {
            "GMI_BFF_MODE": "disabled",
            "GMI_RENDER_INGRESS": "tls-only-free-custom-origin",
            "GMI_BFF_EXPECTED_ORIGIN": CANARY,
        },
        factories=probe.factories(),
    )
    with TestClient(app) as client:
        assert app.routes == [] and client.get("/").status_code == 404
    assert probe.events == []
