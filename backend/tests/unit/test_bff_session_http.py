from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, cast

import pytest
from starlette.types import Message, Scope
from test_bff_session_runtime import ORIGIN, empty_runtime

from game_market_intel.api import bff_session_http as subject
from game_market_intel.api.bff_session_app import create_session_bff_app
from game_market_intel.api.bff_session_runtime import (
    BffSessionHttpConfig,
    BffSessionRuntime,
)

BASE = [
    (b"host", b"app.example.test"),
    (b"origin", ORIGIN.encode()),
    (b"sec-fetch-site", b"same-origin"),
]
MUTATION = [
    (b"content-type", b"application/json"),
    (b"x-gmi-csrf", b"c1.c." + b"a" * 43),
]


def raw_request(
    headers: list[tuple[bytes, bytes]],
    *,
    body: bytes = b"",
    method: str = "GET",
    path: str = "/api/v1/session",
    version: str = "1.1",
    scheme: str = "https",
    query: bytes = b"",
    chunks: list[Message] | None = None,
    stall: bool = False,
    raw_path: bytes | None = None,
) -> tuple[int, dict[str, Any], list[tuple[bytes, bytes]], int, list[str]]:
    ledger: list[str] = []
    reads = 0
    sent: list[Message] = []

    @asynccontextmanager
    async def resources() -> AsyncIterator[BffSessionRuntime]:
        yield empty_runtime(ledger)

    app = create_session_bff_app(
        BffSessionHttpConfig("auth0", ORIGIN), runtime_factory=resources
    )

    async def run() -> None:
        nonlocal reads

        async def receive() -> Message:
            nonlocal reads
            reads += 1
            if stall:
                await asyncio.Event().wait()
            if chunks is not None:
                return chunks.pop(0)
            return {"type": "http.request", "body": body, "more_body": False}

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
        async with app.router.lifespan_context(app):
            await app(scope, receive, send)

    asyncio.run(run())
    start = sent[0]
    payload = b"".join(m.get("body", b"") for m in sent[1:])
    assert start["type"] == "http.response.start"
    assert len(payload) <= subject.MAX_RESPONSE_BYTES
    result = json.loads(payload)
    assert set(result) == {"data", "warnings", "errors"}
    response_headers = start["headers"]
    assert dict(response_headers)[b"cache-control"] == b"no-store"
    assert dict(response_headers)[b"pragma"] == b"no-cache"
    assert dict(response_headers)[b"x-content-type-options"] == b"nosniff"
    assert dict(response_headers)[b"referrer-policy"] == b"no-referrer"
    assert dict(response_headers)[b"vary"] == b"Cookie, Origin"
    assert b"access-control-allow-origin" not in dict(response_headers)
    return start["status"], result, response_headers, reads, ledger


@pytest.mark.parametrize(
    "header,value",
    [
        (b"host", b"app.example.test"),
        (b"origin", ORIGIN.encode()),
        (b"referer", ORIGIN.encode()),
        (b"sec-fetch-site", b"same-origin"),
        (b"content-type", b"application/json"),
        (b"x-gmi-csrf", b"c1.c." + b"a" * 43),
        (b"content-length", b"2"),
    ],
)
def test_duplicate_critical_headers_reject_before_body_and_services(
    header: bytes, value: bytes
) -> None:
    headers = [(k, v) for k, v in BASE + MUTATION if k != header]
    headers += [(header, value), (header.upper(), value)]
    status, _, response_headers, reads, ledger = raw_request(
        headers, method="POST", path="/api/v1/session/rotate", body=b"{}"
    )
    assert status == 400 and reads == 0 and ledger == []
    assert b"set-cookie" not in dict(response_headers)


@pytest.mark.parametrize(
    "fields,version,status,clear",
    [
        ([(b"cookie", b"a=1"), (b"cookie", b"b=2")], "2", 200, False),
        ([(b"cookie", b"a=1"), (b"cookie", b"b=2")], "1.1", 400, False),
        ([(b"cookie", b"__Host-gmi_session=")], "1.1", 200, True),
        ([(b"cookie", b"__Host-gmi_session=bad")], "1.1", 200, True),
        ([(b"cookie", b'__Host-gmi_session="bad"')], "1.1", 200, True),
        ([(b"cookie", b"__Host-gmi_session=%73%31.invalid")], "1.1", 200, True),
        (
            [(b"cookie", b"__Host-gmi_session=bad; __Host-gmi_session=bad")],
            "1.1",
            400,
            False,
        ),
        (
            [
                (b"cookie", b"__Host-gmi_session=bad"),
                (b"cookie", b"__Host-gmi_session=bad"),
            ],
            "2",
            400,
            False,
        ),
        ([(b"cookie", b"a=1, __Host-gmi_session=bad")], "2", 400, False),
    ],
)
def test_cookie_segmentation_and_duplicate_credential_policy(
    fields: list[tuple[bytes, bytes]], version: str, status: int, clear: bool
) -> None:
    actual, data, headers, reads, ledger = raw_request(BASE + fields, version=version)
    assert actual == status
    assert (b"set-cookie" in dict(headers)) is clear
    assert "uow" not in ledger
    if status == 400:
        assert reads == 0 and ledger == []
    else:
        assert data["data"]["authenticated"] is False
    if clear:
        value = dict(headers)[b"set-cookie"]
        for part in (
            b"Secure",
            b"HttpOnly",
            b"Path=/",
            b"SameSite=Lax",
            b"Max-Age=0",
            b"Expires=Thu, 01 Jan 1970",
        ):
            assert part in value
        assert b"Domain" not in value


@pytest.mark.parametrize(
    "headers",
    [
        BASE[:1],
        [(b"host", b"evil.example.test")] + BASE[1:],
        [BASE[0], (b"origin", b"null"), (b"referer", ORIGIN.encode()), BASE[2]],
        [
            BASE[0],
            (b"origin", b"https://evil.example.test"),
            (b"referer", ORIGIN.encode()),
            BASE[2],
        ],
        [BASE[0], BASE[1], (b"sec-fetch-site", b"same-site")],
        [BASE[0], BASE[1], (b"sec-fetch-site", b"cross-site")],
        [BASE[0], BASE[1], (b"sec-fetch-site", b"none")],
        BASE + [(b"authorization", b"Bearer private")],
        BASE + [(b"transfer-encoding", b"chunked")],
        BASE + [(b"content-encoding", b"gzip")],
        BASE + [(b"x-http-method-override", b"POST")],
        BASE + [(b"x-bad", b"bad\r\nheader")],
        BASE + [(b"content-type", b"application/json")],
        BASE + [(b"content-length", b"1")],
        BASE + [(b"content-length", b"00")],
        BASE + [(b"content-length", b"-1")],
    ],
)
def test_metadata_rejection_has_no_body_or_service_work(
    headers: list[tuple[bytes, bytes]],
) -> None:
    status, _, response, reads, ledger = raw_request(headers)
    assert status in (400, 403) and reads == 0 and ledger == []
    assert b"set-cookie" not in dict(response)


def test_target_query_and_untrusted_proxy_headers() -> None:
    for options in (
        {"scheme": "http"},
        {"query": b"owner_id=900"},
        {"raw_path": b"/api/v1/%73ession"},
    ):
        status, _, _, reads, ledger = raw_request(
            BASE
            + [
                (b"x-forwarded-proto", b"https"),
                (b"forwarded", b"host=app.example.test;proto=https"),
            ],
            **options,
        )
        assert status == 400 and reads == 0 and ledger == []
    headers = [BASE[0], (b"referer", ORIGIN.encode() + b"/account"), BASE[2]]
    assert raw_request(headers)[0] == 200


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"null",
        b"0",
        b"true",
        b'""',
        b'{"x":1}',
        b'{"x":1,"x":2}',
        b'{"x":NaN}',
        b"Infinity",
        b"\xef\xbb\xbf{}",
        b"\xff{}",
        b"{} {}",
        b"{\xc2\xa0}",
    ],
)
def test_strict_empty_json_language_rejects_without_service(body: bytes) -> None:
    status, _, _, reads, ledger = raw_request(
        BASE + MUTATION, method="POST", path="/api/v1/session/rotate", body=body
    )
    assert status == 400 and reads == 1 and ledger == ["uuid"]


@pytest.mark.parametrize(
    "value",
    [
        b"application/json;charset=utf-8",
        b"application/json; charset=utf-8",
        b"text/plain",
        b"application/x-www-form-urlencoded",
        b"application/json, application/json",
        b" application/json",
    ],
)
def test_content_type_and_csrf_preflight_precedes_body(value: bytes) -> None:
    headers = BASE + [(b"content-type", value), MUTATION[1]]
    status, _, _, reads, ledger = raw_request(
        headers, method="POST", path="/api/v1/session/rotate", body=b"{}"
    )
    assert status == 403 and reads == 0 and ledger == ["uuid"]


@pytest.mark.parametrize("value", [None, b"", b"bad", b"a" * 64])
def test_missing_or_unbounded_csrf_never_reads_body(value: bytes | None) -> None:
    headers = BASE + [MUTATION[0]] + ([] if value is None else [(b"x-gmi-csrf", value)])
    status, _, _, reads, ledger = raw_request(
        headers, method="POST", path="/api/v1/auth/logout", body=b"{}"
    )
    assert status == 403 and reads == 0 and ledger == ["uuid"]


def test_exact_body_boundaries_framing_get_body_and_disconnect() -> None:
    for body in (b"{}", b" \r\n{\t} ", b"{}" + b" " * 1022):
        status, _, _, _, ledger = raw_request(
            BASE + MUTATION + [(b"content-length", str(len(body)).encode())],
            method="POST",
            path="/api/v1/auth/logout",
            body=body,
        )
        assert status == 401 and ledger.count("clock") == 1 and "uow" not in ledger
    status, _, _, reads, ledger = raw_request(
        BASE + MUTATION + [(b"content-length", b"1025")],
        method="POST",
        path="/api/v1/auth/logout",
        body=b"{}",
    )
    assert status == 413 and reads == 0 and ledger == []
    for headers, chunks, expected in (
        (
            BASE + MUTATION,
            [
                {"type": "http.request", "body": b"{" * 600, "more_body": True},
                {"type": "http.request", "body": b"}" * 425},
            ],
            413,
        ),
        (
            BASE + MUTATION + [(b"content-length", b"3")],
            [{"type": "http.request", "body": b"{}"}],
            400,
        ),
        (BASE + MUTATION, [{"type": "http.disconnect"}], 400),
    ):
        status, _, _, _, ledger = raw_request(
            headers,
            method="POST",
            path="/api/v1/auth/logout",
            chunks=cast(list[Message], chunks),
        )
        assert status == expected and ledger == ["uuid"]
    assert raw_request(BASE, body=b"{}")[0] == 400


def test_complete_body_deadline_is_five_seconds_without_service() -> None:
    assert subject.BODY_DEADLINE_SECONDS == 5
    status, _, _, reads, ledger = raw_request(
        BASE + MUTATION, method="POST", path="/api/v1/auth/logout", stall=True
    )
    assert status == 408 and reads == 1 and ledger == ["uuid"]


def test_exact_header_cookie_budgets_reject_without_truncation() -> None:
    assert (
        subject.MAX_HEADER_FIELDS,
        subject.MAX_HEADER_BYTES,
        subject.MAX_COOKIE_BYTES,
        subject.MAX_COOKIE_PAIRS,
        subject.MAX_BODY_BYTES,
        subject.MAX_RESPONSE_BYTES,
    ) == (128, 32768, 8192, 128, 1024, 16384)
    headers = BASE + [(f"x-{i}".encode(), b"v") for i in range(125)]
    assert raw_request(headers)[0] == 200
    assert raw_request(headers + [(b"last", b"v")])[0] == 400
    remaining = 32768 - sum(len(k) + len(v) for k, v in BASE) - len(b"filler")
    assert raw_request(BASE + [(b"filler", b"a" * remaining)])[0] == 200
    assert raw_request(BASE + [(b"filler", b"a" * (remaining + 1))])[0] == 400
    assert raw_request(BASE + [(b"cookie", b"x=" + b"a" * 8190)])[0] == 200
    assert raw_request(BASE + [(b"cookie", b"x=" + b"a" * 8191)])[0] == 400
    assert raw_request(BASE + [(b"cookie", b"; ".join([b"x=1"] * 128))])[0] == 200
    assert raw_request(BASE + [(b"cookie", b"; ".join([b"x=1"] * 129))])[0] == 400


@pytest.mark.parametrize(
    "method,path,status",
    [
        ("GET", "/api/v1/session/", 404),
        ("HEAD", "/api/v1/session", 405),
        ("OPTIONS", "/api/v1/session", 405),
        ("GET", "/api/v1/session/csrf", 404),
        ("POST", "/api/v1/auth/sign-in", 404),
        ("GET", "/api/v1/auth/callback", 404),
    ],
)
def test_no_extra_routes_redirects_or_automatic_methods(
    method: str, path: str, status: int
) -> None:
    actual, _, headers, reads, ledger = raw_request(BASE, method=method, path=path)
    assert actual == status and reads == 0 and ledger == []
    assert b"location" not in dict(headers)


@pytest.mark.parametrize(
    "identifier",
    [
        "bad",
        "00000000000000000000000000000001",
        "00000000-0000-0000-0000-00000000000A",
        "{00000000-0000-0000-0000-000000000001}",
        "\u00e9",
    ],
)
def test_delete_requires_exact_canonical_uuid(identifier: str) -> None:
    status, _, _, reads, ledger = raw_request(
        BASE + MUTATION,
        method="DELETE",
        path="/api/v1/sessions/" + identifier,
        body=b"{}",
    )
    assert status == 400 and reads == 0 and ledger == []
