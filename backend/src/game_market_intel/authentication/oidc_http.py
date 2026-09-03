"""Cookie-isolated bounded asynchronous HTTP for provider-neutral OIDC."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from enum import Enum
from typing import Literal

import httpx

_INPUT_ERROR = "invalid OIDC HTTP input"
_USER_AGENT = "GameMarketIntelligenceAgent-OIDC/0.1"
_OPERATION_TIMEOUT_SECONDS = 10.0
_BODY_CAPS: dict[OidcHttpResource, int]
_CANONICAL_HEADERS = {
    "accept": "Accept",
    "accept-encoding": "Accept-Encoding",
    "user-agent": "User-Agent",
    "content-type": "Content-Type",
    "authorization": "Authorization",
    "if-none-match": "If-None-Match",
    "if-modified-since": "If-Modified-Since",
}
_SINGLETON_RESPONSE_HEADERS = frozenset(
    {
        b"content-type",
        b"age",
        b"date",
        b"expires",
        b"etag",
        b"last-modified",
        b"content-encoding",
    }
)


def _invalid_input() -> ValueError:
    return ValueError(_INPUT_ERROR)


def _has_control(value: str) -> bool:
    return any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


class _OidcCookiePolicyError(Exception):
    pass


class OidcHttpResource(Enum):
    DISCOVERY = "discovery"
    JWKS = "jwks"
    TOKEN = "token"


_BODY_CAPS = {
    OidcHttpResource.DISCOVERY: 65536,
    OidcHttpResource.JWKS: 262144,
    OidcHttpResource.TOKEN: 65536,
}


@dataclass(frozen=True, slots=True, repr=False)
class OidcHttpRequest:
    method: str
    url: str
    resource: OidcHttpResource
    headers: tuple[tuple[str, str], ...]
    body: bytes | None

    def __post_init__(self) -> None:
        if (
            type(self.method) is not str
            or self.method not in {"GET", "POST"}
            or type(self.url) is not str
            or not self.url
            or _has_control(self.url)
            or type(self.resource) is not OidcHttpResource
            or type(self.headers) is not tuple
        ):
            raise _invalid_input()
        normalized: list[tuple[str, str]] = []
        seen: set[str] = set()
        values: dict[str, str] = {}
        for pair in self.headers:
            if type(pair) is not tuple or len(pair) != 2:
                raise _invalid_input()
            name, value = pair
            if (
                type(name) is not str
                or type(value) is not str
                or not name
                or _has_control(name)
                or _has_control(value)
            ):
                raise _invalid_input()
            folded = name.casefold()
            canonical = _CANONICAL_HEADERS.get(folded)
            if canonical is None or folded in seen:
                raise _invalid_input()
            seen.add(folded)
            values[folded] = value
            normalized.append((canonical, value))
        if (
            values.get("accept") != "application/json"
            or values.get("accept-encoding") != "identity"
            or values.get("user-agent") != _USER_AGENT
            or ("if-none-match" in values and "if-modified-since" in values)
        ):
            raise _invalid_input()
        body: bytes | None
        if self.method == "GET":
            if (
                self.body is not None
                or "authorization" in values
                or "content-type" in values
            ):
                raise _invalid_input()
            body = None
        else:
            authorization = values.get("authorization")
            if (
                type(self.body) is not bytes
                or values.get("content-type") != "application/x-www-form-urlencoded"
                or authorization is None
                or not authorization.startswith("Basic ")
                or len(authorization) <= len("Basic ")
                or not authorization.isascii()
                or " " in authorization[len("Basic ") :]
            ):
                raise _invalid_input()
            body = _copy_bytes(self.body)
        object.__setattr__(self, "headers", tuple(normalized))
        object.__setattr__(self, "body", body)

    def __repr__(self) -> str:
        return "<OidcHttpRequest redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcHttpResponseHeaders:
    content_type: str | None
    cache_control: tuple[str, ...]
    age: str | None
    date: str | None
    expires: str | None
    etag: str | None
    last_modified: str | None

    def __post_init__(self) -> None:
        if type(self.cache_control) is not tuple or any(
            type(value) is not str for value in self.cache_control
        ):
            raise _invalid_input()
        for value in (
            self.content_type,
            self.age,
            self.date,
            self.expires,
            self.etag,
            self.last_modified,
        ):
            if value is not None and type(value) is not str:
                raise _invalid_input()
        object.__setattr__(self, "cache_control", tuple(self.cache_control))

    def __repr__(self) -> str:
        return "<OidcHttpResponseHeaders redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcHttpResponse:
    status_code: int
    headers: OidcHttpResponseHeaders
    body: bytes

    def __post_init__(self) -> None:
        if (
            type(self.status_code) is not int
            or not 100 <= self.status_code <= 999
            or type(self.headers) is not OidcHttpResponseHeaders
            or type(self.body) is not bytes
        ):
            raise _invalid_input()
        object.__setattr__(self, "body", _copy_bytes(self.body))

    def __repr__(self) -> str:
        return "<OidcHttpResponse redacted>"


class OidcHttpOutcome(Enum):
    RESPONSE = "response"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    POLICY_REJECTED = "policy_rejected"


@dataclass(frozen=True, slots=True, repr=False)
class OidcHttpResult:
    outcome: OidcHttpOutcome
    response: OidcHttpResponse | None

    def __post_init__(self) -> None:
        valid_response = (
            type(self.outcome) is OidcHttpOutcome
            and self.outcome is OidcHttpOutcome.RESPONSE
            and type(self.response) is OidcHttpResponse
        )
        valid_failure = (
            type(self.outcome) is OidcHttpOutcome
            and self.outcome
            in {
                OidcHttpOutcome.PROVIDER_UNAVAILABLE,
                OidcHttpOutcome.POLICY_REJECTED,
            }
            and self.response is None
        )
        if not (valid_response or valid_failure):
            raise _invalid_input()

    def __repr__(self) -> str:
        return "<OidcHttpResult redacted>"


class _CookieIsolatingTransport(httpx.AsyncBaseTransport):
    __slots__ = ("_closed", "_transport")

    def __init__(self, transport: httpx.AsyncBaseTransport) -> None:
        self._transport = transport
        self._closed = False

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if any(name.lower() == b"cookie" for name, _value in request.headers.raw):
            raise _OidcCookiePolicyError
        response = await self._transport.handle_async_request(request)
        if "set-cookie" in response.headers:
            del response.headers["set-cookie"]
        if response.is_stream_consumed:
            body = _copy_bytes(response.content)
            status_code = response.status_code
            headers = tuple(response.headers.raw)
            extensions = dict(response.extensions)
            await response.aclose()
            response = httpx.Response(
                status_code,
                headers=headers,
                stream=httpx.ByteStream(body),
                extensions=extensions,
            )
        return response

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._transport.aclose()


def _decode_header(value: bytes) -> str:
    try:
        decoded = value.decode("ascii", "strict")
    except UnicodeError:
        raise _invalid_input() from None
    if _has_control(decoded):
        raise _invalid_input()
    return decoded


def _selected_headers(response: httpx.Response) -> OidcHttpResponseHeaders:
    fields: dict[bytes, list[bytes]] = {}
    for raw_name, raw_value in response.headers.raw:
        name = raw_name.lower()
        if name in _SINGLETON_RESPONSE_HEADERS or name == b"cache-control":
            fields.setdefault(name, []).append(raw_value)
    if any(len(fields.get(name, ())) > 1 for name in _SINGLETON_RESPONSE_HEADERS):
        raise _invalid_input()
    encoding_values = fields.get(b"content-encoding", [])
    if encoding_values:
        if _decode_header(encoding_values[0]).casefold() != "identity":
            raise _invalid_input()
    cache_values = tuple(
        _decode_header(value) for value in fields.get(b"cache-control", [])
    )
    if sum(len(value.encode("ascii")) for value in cache_values) > 4096:
        raise _invalid_input()

    def singleton(name: bytes) -> str | None:
        values = fields.get(name, [])
        return _decode_header(values[0]) if values else None

    return OidcHttpResponseHeaders(
        singleton(b"content-type"),
        cache_values,
        singleton(b"age"),
        singleton(b"date"),
        singleton(b"expires"),
        singleton(b"etag"),
        singleton(b"last-modified"),
    )


class OidcHttpClient:
    """One long-lived OIDC-specific HTTP client with strict response policy."""

    __slots__ = ("_client", "_closed", "_transport")

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if transport is not None and not isinstance(
            transport, httpx.AsyncBaseTransport
        ):
            raise _invalid_input()
        limits = httpx.Limits(
            max_connections=10,
            max_keepalive_connections=5,
            keepalive_expiry=30.0,
        )
        underlying = transport or httpx.AsyncHTTPTransport(
            retries=0,
            verify=True,
            http1=True,
            http2=False,
            limits=limits,
        )
        self._transport = _CookieIsolatingTransport(underlying)
        self._client = httpx.AsyncClient(
            transport=self._transport,
            trust_env=False,
            follow_redirects=False,
            http1=True,
            http2=False,
            timeout=httpx.Timeout(connect=3.0, read=5.0, write=5.0, pool=1.0),
            limits=limits,
            headers={},
            cookies=None,
            auth=None,
        )
        self._closed = False

    def __repr__(self) -> str:
        return "OidcHttpClient()"

    async def send(self, request: OidcHttpRequest) -> OidcHttpResult:
        if type(request) is not OidcHttpRequest:
            raise _invalid_input()
        if self._closed:
            return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)

        async def operation() -> OidcHttpResult:
            raw_request = httpx.Request(
                method=request.method,
                url=request.url,
                headers=request.headers,
                content=request.body,
            )
            response: httpx.Response | None = None
            try:
                response = await self._client.send(raw_request, stream=True)
                if 300 <= response.status_code <= 399 and response.status_code != 304:
                    return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)
                try:
                    selected = _selected_headers(response)
                except ValueError:
                    return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)
                cap = _BODY_CAPS[request.resource]
                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_raw():
                    if type(chunk) is not bytes or not math.isfinite(float(len(chunk))):
                        return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)
                    if len(chunk) > cap - total:
                        chunks.clear()
                        return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)
                    chunks.append(_copy_bytes(chunk))
                    total += len(chunk)
                body = b"".join(chunks)
                return OidcHttpResult(
                    OidcHttpOutcome.RESPONSE,
                    OidcHttpResponse(response.status_code, selected, body),
                )
            finally:
                if response is not None:
                    await response.aclose()

        try:
            return await asyncio.wait_for(
                operation(), timeout=_OPERATION_TIMEOUT_SECONDS
            )
        except _OidcCookiePolicyError:
            return OidcHttpResult(OidcHttpOutcome.POLICY_REJECTED, None)
        except Exception:
            return OidcHttpResult(OidcHttpOutcome.PROVIDER_UNAVAILABLE, None)

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self._client.aclose()

    async def __aenter__(self) -> OidcHttpClient:
        return self

    async def __aexit__(
        self,
        _exc_type: object,
        _exc_value: object,
        _traceback: object,
    ) -> Literal[False]:
        await self.aclose()
        return False
