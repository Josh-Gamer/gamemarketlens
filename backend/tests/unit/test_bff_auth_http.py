from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qsl, urlsplit

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from starlette.types import Message, Scope

if TYPE_CHECKING:
    from test_bff_auth_api import (
        COOKIE,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        ProtocolTransport,
        client_for,
    )
    from test_bff_auth_api import key as key
else:
    from tests.integration.test_bff_auth_api import (
        COOKIE,
        ORIGIN,
        SAME_ORIGIN,
        TX,
        AuthMemory,
        ProtocolTransport,
        client_for,
    )
    from tests.integration.test_bff_auth_api import key as key

BASE = [
    (b"host", b"app.example.test"),
    (b"origin", ORIGIN.encode()),
    (b"sec-fetch-site", b"same-origin"),
    (b"content-type", b"application/json"),
]
NAV = [
    (b"host", b"app.example.test"),
    (b"sec-fetch-mode", b"navigate"),
    (b"sec-fetch-dest", b"document"),
    (b"sec-fetch-site", b"cross-site"),
]


async def raw_request(
    app: FastAPI,
    headers: list[tuple[bytes, bytes]],
    *,
    method: str = "POST",
    path: str = "/api/v1/auth/sign-up",
    body: bytes = b"{}",
    query: bytes = b"",
    version: str = "1.1",
    scheme: str = "https",
    raw_path: bytes | None = None,
    chunks: list[Message] | None = None,
) -> tuple[int, list[tuple[bytes, bytes]], bytes, int]:
    reads = 0
    sent: list[Message] = []

    async def receive() -> Message:
        nonlocal reads
        reads += 1
        return (
            chunks.pop(0)
            if chunks is not None
            else {"type": "http.request", "body": body, "more_body": False}
        )

    async def send(message: Message) -> None:
        sent.append(message)

    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": version,
        "method": method,
        "scheme": scheme,
        "path": path,
        "raw_path": path.encode() if raw_path is None else raw_path,
        "root_path": "",
        "query_string": query,
        "headers": headers,
        "client": ("127.0.0.1", 1000),
        "server": ("app.example.test", 443),
    }
    await app(scope, receive, send)
    result = sent[0]
    headers_out = result["headers"]
    safe = dict(headers_out)
    assert safe[b"cache-control"] == b"no-store" and safe[b"pragma"] == b"no-cache"
    assert (
        safe[b"x-content-type-options"] == b"nosniff"
        and safe[b"referrer-policy"] == b"no-referrer"
    )
    assert b"access-control-allow-origin" not in safe
    return (
        result["status"],
        headers_out,
        b"".join(m.get("body", b"") for m in sent[1:]),
        reads,
    )


@pytest.mark.parametrize(
    "header,value",
    [
        (b"host", b"app.example.test"),
        (b"origin", ORIGIN.encode()),
        (b"sec-fetch-site", b"same-origin"),
        (b"content-type", b"application/json"),
        (b"content-length", b"2"),
    ],
    ids=lambda _: "header",
)
def test_duplicate_headers_no_body_or_service(
    key: rsa.RSAPrivateKey, header: bytes, value: bytes
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        headers = (
            BASE + [(header, value)]
            if header != b"content-length"
            else BASE + [(header, value), (header, value)]
        )
        async with app.router.lifespan_context(app):
            status, _, _, reads = await raw_request(app, headers)
            assert (
                status == 400
                and reads == 0
                and memory.uow_count == 0
                and not provider.calls
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    "extra",
    [
        (b"authorization", b"Bearer synthetic"),
        (b"transfer-encoding", b"chunked"),
        (b"content-encoding", b"gzip"),
        (b"x-http-method-override", b"GET"),
        (b"content-length", b"02"),
        (b"content-length", b"1025"),
        (b"bad header", b"x"),
        (b"x-extra", b"\r\n"),
    ],
    ids=lambda _: "metadata",
)
def test_invalid_metadata_is_pre_service(
    key: rsa.RSAPrivateKey, extra: tuple[bytes, bytes]
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        async with app.router.lifespan_context(app):
            status, _, _, reads = await raw_request(app, BASE + [extra])
            assert (
                status in (400, 413)
                and reads == 0
                and memory.uow_count == 0
                and not provider.calls
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"null",
        b"true",
        b'{"email":"synthetic@example.test"}',
        b'{"next":"/"}',
        b'{"connection":1}',
        b'{"ui_locale":false}',
        b'{"ui_locale":[]}',
        b'{"ui_locale":{"x":"en"}}',
        b'{"ui_locale":"en","ui_locale":"zh-CN"}',
        b'{"ui_locale":"en","scope":"admin"}',
        b'{"a":1,"a":1}',
        b"NaN",
        b"\xef\xbb\xbf{}",
        b"\xff",
        b" " * 1025,
    ],
    ids=lambda _: "body",
)
def test_strict_body_never_starts_provider(key: rsa.RSAPrivateKey, body: bytes) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        async with app.router.lifespan_context(app):
            status, _, _, _ = await raw_request(app, BASE, body=body)
            assert status in (400, 413) and memory.uow_count == 0 and not provider.calls

    asyncio.run(run())


@pytest.mark.parametrize("path", ["/api/v1/auth/sign-in", "/api/v1/auth/sign-up"])
@pytest.mark.parametrize(
    "payload,expected",
    [
        ({}, "en"),
        ({"ui_locale": "en"}, "en"),
        ({"ui_locale": "zh-CN"}, "zh-CN"),
        ({"ui_locale": "zh-TW"}, "zh-TW"),
        ({"ui_locale": None}, "en"),
        ({"ui_locale": "fr"}, "en"),
        ({"ui_locale": "zh-TW&scope=admin"}, "en"),
    ],
)
def test_website_locale_reaches_shared_authorization(
    key: rsa.RSAPrivateKey, path: str, payload: dict[str, str | None], expected: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        async with app.router.lifespan_context(app):
            status, headers, body, _ = await raw_request(
                app, BASE, path=path, body=json.dumps(payload).encode()
            )
            assert status == 200
            params = dict(
                parse_qsl(urlsplit(json.loads(body)["data"]["authorization_url"]).query)
            )
            assert params["ui_locales"] == expected
            assert params["scope"] == "openid email"
            assert params["code_challenge_method"] == "S256"
            assert len(params["state"]) == len(params["nonce"]) == 43
            assert len(params["code_challenge"]) == 43
            assert any(name == b"set-cookie" for name, _ in headers)
            assert memory.uow_count > 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    [
        "origin",
        "site",
        "referer",
        "media",
        "query",
        "host",
        "scheme",
        "target",
        "framing",
        "disconnect",
        "header_count",
        "header_bytes",
    ],
)
def test_transport_origin_and_budget_negatives(
    key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        headers = list(BASE)
        kwargs: dict[str, Any] = {}
        if case == "origin":
            headers[1] = (b"origin", b"https://wrong.invalid")
            headers.append((b"referer", ORIGIN.encode()))
        elif case == "site":
            headers[2] = (b"sec-fetch-site", b"cross-site")
        elif case == "referer":
            headers.pop(1)
        elif case == "media":
            headers[3] = (b"content-type", b"application/json;charset=utf-8")
        elif case == "query":
            kwargs["query"] = b"next=x"
        elif case == "host":
            headers[0] = (b"host", b"wrong.invalid")
        elif case == "scheme":
            kwargs["scheme"] = "http"
        elif case == "target":
            kwargs["raw_path"] = b"/api/v1/auth/%73ign-up"
        elif case == "framing":
            headers.append((b"content-length", b"3"))
        elif case == "disconnect":
            kwargs["chunks"] = [{"type": "http.disconnect"}]
        elif case == "header_count":
            headers.extend((b"x-" + str(i).encode(), b"x") for i in range(125))
        elif case == "header_bytes":
            headers.append((b"x-large", b"x" * 32768))
        async with app.router.lifespan_context(app):
            status, out, _, _ = await raw_request(app, headers, **kwargs)
            assert status in (400, 403, 413) and not any(
                n == b"set-cookie" for n, _ in out
            )
            assert memory.uow_count == 0 and not provider.calls

    asyncio.run(run())


@pytest.mark.parametrize("name", [TX, COOKIE])
@pytest.mark.parametrize("version", ["1.1", "2"])
def test_duplicate_security_cookie_rejected_even_equal(
    key: rsa.RSAPrivateKey, name: str, version: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        fields = [(b"cookie", (name + "=same; " + name + "=same").encode())]
        if version == "2":
            fields = [(b"cookie", (name + "=same").encode())] * 2
        async with app.router.lifespan_context(app):
            status, _, _, _ = await raw_request(app, BASE + fields, version=version)
            assert status == 400 and not provider.calls and memory.uow_count == 0

    asyncio.run(run())


def test_http2_segments_and_referer_fallback_with_json_whitespace(
    key: rsa.RSAPrivateKey,
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        headers = [item for item in BASE if item[0] != b"origin"] + [
            (b"referer", (ORIGIN + "/").encode()),
            (b"cookie", b"irrelevant=a"),
            (b"cookie", b"__Host-gmi_session=invalid"),
        ]
        async with app.router.lifespan_context(app):
            status, out, payload, _ = await raw_request(
                app, headers, body=b" \n{ \t}\r", version="2"
            )
            assert (
                status == 200
                and len(memory.attempts) == 1
                and provider.token_count == 0
            )
            assert len([value for name, value in out if name == b"set-cookie"]) == 1
            assert json.loads(payload)["data"]["outcome"] == "authorization_started"

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    [
        "missing_cookie",
        "navigation",
        "mode",
        "dest",
        "site",
        "body",
        "query",
        "iss",
        "cookies",
        "origin_forgery",
    ],
)
def test_callback_input_rejects_without_authentication(
    key: rsa.RSAPrivateKey, case: str
) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        app = memory.auth_app(provider)
        headers = list(NAV)
        kwargs: dict[str, Any] = {
            "method": "GET",
            "path": "/api/v1/auth/callback",
            "body": b"",
            "query": b"state=invalid&code=synthetic",
        }
        if case == "navigation":
            headers = [(b"host", b"app.example.test")]
        elif case == "mode":
            headers[1] = (b"sec-fetch-mode", b"cors")
        elif case == "dest":
            headers[2] = (b"sec-fetch-dest", b"empty")
        elif case == "site":
            headers[3] = (b"sec-fetch-site", b"invalid")
        elif case == "body":
            kwargs["body"] = b"{}"
        elif case == "query":
            kwargs["query"] = b"state=%ff&code=synthetic"
        elif case == "iss":
            kwargs["query"] = b"state=invalid&code=x&iss=https://wrong.invalid"
        elif case == "cookies":
            headers.append(
                (b"cookie", b"__Host-gmi_oidc_tx=same; __Host-gmi_oidc_tx=same")
            )
        elif case == "origin_forgery":
            headers.append((b"origin", ORIGIN.encode()))
        async with app.router.lifespan_context(app):
            status, out, _, _ = await raw_request(app, headers, **kwargs)
            expected = (
                401
                if case in {"missing_cookie", "query", "iss", "origin_forgery"}
                else 400
            )
            assert status == expected and b"location" not in dict(out)
            assert memory.uow_count == 0 and not provider.calls
            assert all(
                not value.startswith(COOKIE.encode() + b"=")
                for name, value in out
                if name == b"set-cookie"
            )

    asyncio.run(run())


def test_exact_a1_parameters_and_single_slot_cookie(key: rsa.RSAPrivateKey) -> None:
    async def run() -> None:
        memory = AuthMemory()
        provider = ProtocolTransport(key, memory)
        async with client_for(memory, provider) as client:
            for route in ("sign-in", "sign-up"):
                response = await client.post(
                    "/api/v1/auth/" + route, headers=SAME_ORIGIN, json={}
                )
                assert response.status_code == 200
                pairs = parse_qsl(
                    urlsplit(response.json()["data"]["authorization_url"]).query
                )
                expected = (
                    ["connection", "ui_locales"]
                    + (["screen_hint", "prompt"] if route == "sign-up" else [])
                    + [
                        "response_type",
                        "client_id",
                        "redirect_uri",
                        "scope",
                        "state",
                        "nonce",
                        "code_challenge",
                        "code_challenge_method",
                    ]
                )
                assert [name for name, _ in pairs] == expected
                values = dict(pairs)
                assert (
                    values["scope"] == "openid email"
                    and values["code_challenge_method"] == "S256"
                )
                cookie = response.headers["set-cookie"]
                for attribute in (
                    "Path=/",
                    "Secure",
                    "HttpOnly",
                    "SameSite=Lax",
                    "Max-Age=480",
                    "Expires=",
                ):
                    assert attribute in cookie
                assert "Domain=" not in cookie and provider.token_count == 0
            assert len(memory.attempts) == 2 and len(client.cookies) == 1

    asyncio.run(run())
