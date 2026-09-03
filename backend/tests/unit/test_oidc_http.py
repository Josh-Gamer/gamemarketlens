from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from pathlib import Path

import httpx
import pytest

from game_market_intel.authentication.oidc_http import (
    _USER_AGENT,
    OidcHttpClient,
    OidcHttpOutcome,
    OidcHttpRequest,
    OidcHttpResource,
    OidcHttpResponse,
    OidcHttpResponseHeaders,
    OidcHttpResult,
    _CookieIsolatingTransport,
    _OidcCookiePolicyError,
)

_MODULE = (
    Path(__file__).parents[2] / "src/game_market_intel/authentication/oidc_http.py"
)
_BASE_HEADERS = (
    ("Accept", "application/json"),
    ("Accept-Encoding", "identity"),
    ("User-Agent", _USER_AGENT),
)


def _request(
    *,
    resource: OidcHttpResource = OidcHttpResource.DISCOVERY,
    headers: tuple[tuple[str, str], ...] = _BASE_HEADERS,
) -> OidcHttpRequest:
    return OidcHttpRequest(
        "GET", "https://issuer.example/resource", resource, headers, None
    )


def _send(
    handler: Callable[[httpx.Request], httpx.Response] | httpx.AsyncBaseTransport,
    request: OidcHttpRequest | None = None,
) -> OidcHttpResult:
    transport = (
        handler
        if isinstance(handler, httpx.AsyncBaseTransport)
        else httpx.MockTransport(handler)
    )

    async def run() -> OidcHttpResult:
        async with OidcHttpClient(transport=transport) as client:
            return await client.send(request or _request())

    return asyncio.run(run())


def test_record_fields_slots_enums_matrices_and_repr() -> None:
    assert [field.name for field in fields(OidcHttpRequest)] == [
        "method",
        "url",
        "resource",
        "headers",
        "body",
    ]
    assert [field.name for field in fields(OidcHttpResponseHeaders)] == [
        "content_type",
        "cache_control",
        "age",
        "date",
        "expires",
        "etag",
        "last_modified",
    ]
    assert [field.name for field in fields(OidcHttpResponse)] == [
        "status_code",
        "headers",
        "body",
    ]
    assert [field.name for field in fields(OidcHttpResult)] == ["outcome", "response"]
    assert not issubclass(OidcHttpResource, str)
    assert not issubclass(OidcHttpOutcome, str)
    request = _request()
    headers = OidcHttpResponseHeaders(
        "application/json", (), None, None, None, None, None
    )
    response = OidcHttpResponse(200, headers, b"{}")
    assert not hasattr(request, "__dict__")
    assert repr(request) == "<OidcHttpRequest redacted>"
    assert repr(headers) == "<OidcHttpResponseHeaders redacted>"
    assert repr(response) == "<OidcHttpResponse redacted>"
    assert (
        repr(OidcHttpResult(OidcHttpOutcome.RESPONSE, response))
        == "<OidcHttpResult redacted>"
    )
    with pytest.raises((FrozenInstanceError, AttributeError)):
        request.method = "POST"  # type: ignore[misc]
    with pytest.raises(ValueError):
        OidcHttpResult(OidcHttpOutcome.RESPONSE, None)
    with pytest.raises(ValueError):
        OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, response)


@pytest.mark.parametrize(
    "headers",
    [
        (),
        _BASE_HEADERS[:-1],
        (*_BASE_HEADERS, ("Cookie", "secret")),
        (*_BASE_HEADERS, ("Set-Cookie", "secret")),
        (*_BASE_HEADERS, ("Proxy-Authorization", "secret")),
        (*_BASE_HEADERS, ("Host", "issuer.example")),
        (*_BASE_HEADERS, ("Connection", "close")),
        (*_BASE_HEADERS, ("Transfer-Encoding", "chunked")),
        (*_BASE_HEADERS, ("X-Extra", "value")),
        (*_BASE_HEADERS, ("Accept", "application/json")),
        (*_BASE_HEADERS, ("If-None-Match", '"a"'), ("If-Modified-Since", "x")),
        ((*_BASE_HEADERS[:-1], ("User-Agent", "bad\nvalue"))),
    ],
)
def test_request_rejects_forbidden_header_matrices(
    headers: tuple[tuple[str, str], ...],
) -> None:
    with pytest.raises(ValueError, match="^invalid OIDC HTTP input$"):
        _request(headers=headers)


def test_request_canonicalizes_allowed_header_names() -> None:
    request = _request(
        headers=(
            ("accept", "application/json"),
            ("ACCEPT-ENCODING", "identity"),
            ("user-agent", _USER_AGENT),
            ("if-none-match", '"tag"'),
        )
    )
    assert request.headers == (*_BASE_HEADERS, ("If-None-Match", '"tag"'))


@pytest.mark.parametrize(
    ("method", "headers", "body", "valid"),
    [
        ("GET", _BASE_HEADERS, None, True),
        ("GET", (*_BASE_HEADERS, ("Authorization", "Basic abc")), None, False),
        ("GET", _BASE_HEADERS, b"", False),
        (
            "POST",
            (
                *_BASE_HEADERS,
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Authorization", "Basic YTpi"),
            ),
            b"code=value",
            True,
        ),
        ("POST", _BASE_HEADERS, b"code=value", False),
        (
            "POST",
            (
                *_BASE_HEADERS,
                ("Content-Type", "application/json"),
                ("Authorization", "Basic YTpi"),
            ),
            b"{}",
            False,
        ),
        (
            "POST",
            (
                *_BASE_HEADERS,
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Authorization", "Bearer token"),
            ),
            b"x",
            False,
        ),
    ],
)
def test_method_body_and_private_basic_matrices(
    method: str,
    headers: tuple[tuple[str, str], ...],
    body: bytes | None,
    valid: bool,
) -> None:
    if valid:
        assert OidcHttpRequest(
            method, "https://issuer.example", OidcHttpResource.TOKEN, headers, body
        )
    else:
        with pytest.raises(ValueError):
            OidcHttpRequest(
                method, "https://issuer.example", OidcHttpResource.TOKEN, headers, body
            )


@pytest.mark.parametrize(
    "encoding", ["gzip", "deflate", "br", "zstd", "identity, gzip", "unknown"]
)
def test_rejects_prohibited_content_encoding_before_body_read(encoding: str) -> None:
    read = False

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):  # type: ignore[no-untyped-def]
            nonlocal read
            read = True
            yield b"{}"

        async def aclose(self) -> None:
            return None

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Encoding": encoding},
            stream=Stream(),
            request=request,
        )

    assert _send(handler).outcome is OidcHttpOutcome.POLICY_REJECTED
    assert read is False


@pytest.mark.parametrize("encoding", [None, "identity", "IDENTITY"])
def test_accepts_absent_or_identity_encoding(encoding: str | None) -> None:
    response_headers = [] if encoding is None else [("Content-Encoding", encoding)]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers=response_headers, content=b"{}", request=request
        )

    result = _send(handler)
    assert result.outcome is OidcHttpOutcome.RESPONSE
    assert result.response is not None and result.response.body == b"{}"


@pytest.mark.parametrize(
    ("resource", "cap"),
    [
        (OidcHttpResource.DISCOVERY, 65536),
        (OidcHttpResource.JWKS, 262144),
        (OidcHttpResource.TOKEN, 65536),
    ],
)
def test_body_caps_one_under_exact_and_one_over(
    resource: OidcHttpResource, cap: int
) -> None:
    for size, expected in (
        (cap - 1, OidcHttpOutcome.RESPONSE),
        (cap, OidcHttpOutcome.RESPONSE),
        (cap + 1, OidcHttpOutcome.POLICY_REJECTED),
    ):

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, content=b"x" * size, request=request)

        result = _send(handler, _request(resource=resource))
        assert result.outcome is expected
        if expected is OidcHttpOutcome.POLICY_REJECTED:
            assert result.response is None


def test_selected_headers_preserve_cache_lines_and_strip_cookie() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers=[
                ("Content-Type", "application/json"),
                ("Cache-Control", "max-age=30"),
                ("Cache-Control", "must-revalidate"),
                ("ETag", '"safe"'),
                ("Set-Cookie", "private=a"),
                ("Server", "private-server"),
            ],
            content=b"{}",
            request=request,
        )

    result = _send(handler)
    assert result.response is not None
    assert result.response.headers.cache_control == ("max-age=30", "must-revalidate")
    assert result.response.headers.etag == '"safe"'
    assert "private" not in repr(result)


@pytest.mark.parametrize(
    "name",
    [
        "Content-Type",
        "Age",
        "Date",
        "Expires",
        "ETag",
        "Last-Modified",
        "Content-Encoding",
    ],
)
def test_duplicate_singleton_headers_are_rejected(name: str) -> None:
    result = _send(
        lambda request: httpx.Response(
            200,
            headers=[(name, "identity"), (name, "identity")],
            content=b"{}",
            request=request,
        )
    )
    assert result.outcome is OidcHttpOutcome.POLICY_REJECTED


def test_redirect_and_transport_failures_map_to_closed_outcomes() -> None:
    redirect = _send(lambda request: httpx.Response(302, request=request))
    assert redirect.outcome is OidcHttpOutcome.POLICY_REJECTED

    def failure(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("private")

    unavailable = _send(failure)
    assert unavailable.outcome is OidcHttpOutcome.PROVIDER_UNAVAILABLE
    assert "private" not in repr(unavailable)


def test_concurrent_set_cookie_responses_never_mutate_jar_or_next_request() -> None:
    captured: list[tuple[str, str | None]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        name = request.url.path
        captured.append((name, request.headers.get("Cookie")))
        await asyncio.sleep(0)
        return httpx.Response(
            200,
            headers=[("Set-Cookie", f"private={name}"), ("Set-Cookie", "other=value")],
            content=b"{}",
            request=request,
        )

    async def run() -> None:
        transport = httpx.MockTransport(handler)
        async with OidcHttpClient(transport=transport) as client:
            await asyncio.gather(
                client.send(
                    OidcHttpRequest(
                        "GET",
                        "https://issuer.example/a",
                        OidcHttpResource.DISCOVERY,
                        _BASE_HEADERS,
                        None,
                    )
                ),
                client.send(
                    OidcHttpRequest(
                        "GET",
                        "https://issuer.example/b",
                        OidcHttpResource.DISCOVERY,
                        _BASE_HEADERS,
                        None,
                    )
                ),
            )
            await client.send(
                OidcHttpRequest(
                    "GET",
                    "https://issuer.example/c",
                    OidcHttpResource.DISCOVERY,
                    _BASE_HEADERS,
                    None,
                )
            )
            assert len(client._client.cookies) == 0

    asyncio.run(run())
    assert captured == [("/a", None), ("/b", None), ("/c", None)]


def test_transport_decorator_rejects_outbound_cookie_before_delegation() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"{}", request=request)

    async def run() -> None:
        transport = _CookieIsolatingTransport(httpx.MockTransport(handler))
        try:
            request = httpx.Request(
                "GET",
                "https://issuer.example/resource",
                headers={"Cookie": "private=value"},
            )
            with pytest.raises(_OidcCookiePolicyError):
                await transport.handle_async_request(request)
        finally:
            await transport.aclose()

    asyncio.run(run())
    assert calls == 0


class _ClosingTransport(httpx.AsyncBaseTransport):
    def __init__(self) -> None:
        self.closes = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"{}", request=request)

    async def aclose(self) -> None:
        self.closes += 1


def test_close_is_idempotent_and_closes_underlying_once() -> None:
    transport = _ClosingTransport()

    async def run() -> None:
        client = OidcHttpClient(transport=transport)
        await client.aclose()
        await client.aclose()

    asyncio.run(run())
    assert transport.closes == 1


def test_non_exception_base_exception_propagates() -> None:
    class CancellingTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            raise asyncio.CancelledError

    async def run() -> None:
        client = OidcHttpClient(transport=CancellingTransport())
        try:
            with pytest.raises(asyncio.CancelledError):
                await client.send(_request())
        finally:
            await client.aclose()

    asyncio.run(run())


def test_source_owns_fixed_client_and_explicit_raw_send_configuration() -> None:
    source = _MODULE.read_text(encoding="utf-8")
    for fragment in (
        "httpx.AsyncHTTPTransport(",
        "retries=0",
        "verify=True",
        "http1=True",
        "http2=False",
        "max_connections=10",
        "max_keepalive_connections=5",
        "keepalive_expiry=30.0",
        "trust_env=False",
        "follow_redirects=False",
        "connect=3.0",
        "read=5.0",
        "write=5.0",
        "pool=1.0",
        "httpx.Request(",
        "self._client.send(raw_request, stream=True)",
        "response.aiter_raw()",
    ):
        assert fragment in source
    for forbidden in (".get(", ".post(", ".request(", ".build_request("):
        assert forbidden not in inspect.getsource(OidcHttpClient.send)
