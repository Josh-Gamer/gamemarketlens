"""HTTP boundary for restricted study collectors.

Only the fixed identity query, the confirmed store's initial quote, or an
existing joint request is eligible. Each call uses its own committed permit.
Never persist a body, request, cookie, token or header in the receipt.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from contextlib import nullcontext

import httpx

from game_market_intel.identity.transport import (
    GAMES_URL,
    REVOKE_URL,
    TOKEN_URL,
    VALIDATE_URL,
)
from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.services.experiment_native_request import Route
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.experiment_timing import Budget, Wire
from game_market_intel.source_scheduling import SOURCE_TURN
from game_market_intel.sources.igdb_game_profile import (
    GAMES_TIMEOUT_SECONDS,
    OVERALL_TIMEOUT_SECONDS,
    REVOKE_TIMEOUT_SECONDS,
    TOKEN_TIMEOUT_SECONDS,
    VALIDATE_TIMEOUT_SECONDS,
)
from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.itad_projection import as_object, valid_uuid
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.sources.joint_transport import CollectorTransport

PROFILE_LIMITS = Budget(
    overall=OVERALL_TIMEOUT_SECONDS,
    cleanup=REVOKE_TIMEOUT_SECONDS,
    stages=(
        ("token", TOKEN_TIMEOUT_SECONDS),
        ("validate", VALIDATE_TIMEOUT_SECONDS),
        ("games", GAMES_TIMEOUT_SECONDS),
    ),
)


def _expiry(data: bytes, start: float, stage: str) -> float:
    """Shorten only. Full response and client validation stay with the adapter."""
    try:
        payload = json.loads(data.decode("utf-8"))
        ttl = payload.get("expires_in") if isinstance(payload, dict) else None
        if type(ttl) is int and ttl > 0:
            if stage == "validate" and payload.get("scopes") not in (None, []):
                return start
            return start + min(ttl, PROFILE_LIMITS.overall)
    except (ValueError, RecursionError):
        pass
    # Do not discard the response needed by the adapter for revocation.
    return start


def _identity(request: httpx.Request, query: bytes) -> str:
    pair = (request.method, str(request.url))
    if pair == ("POST", GAMES_URL) and request.content == query:
        return "games"
    if pair == ("GET", VALIDATE_URL) and not request.content:
        return "validate"
    if pair in (("POST", TOKEN_URL), ("POST", REVOKE_URL)):
        params = httpx.QueryParams(request.content.decode("ascii"))
        token = pair[1] == TOKEN_URL
        fields = (
            {"client_id", "client_secret", "grant_type"}
            if token
            else {"client_id", "token"}
        )
        if (
            set(params) == fields
            and len(params.multi_items()) == len(fields)
            and all(params.values())
            and (not token or params["grant_type"] == "client_credentials")
        ):
            return "token" if token else "revoke"
    raise JointStop("identity_conflict")


def _price(request: httpx.Request, steam: int, price_id: str | None) -> str:
    url = request.url
    params = dict(url.params)
    if (
        url.host != "api.isthereanydeal.com"
        or not request.headers.get("ITAD-API-Key")
        or len(params) != len(url.params.multi_items())
    ):
        raise JointStop("internal_contract")
    if request.method == "GET" and not request.content:
        if (
            price_id is None
            and url.path == "/games/lookup/v1"
            and params == {"appid": str(steam)}
        ):
            return "lookup"
        if price_id and url.path == "/games/info/v2" and params == {"id": price_id}:
            return "info"
    if (
        price_id
        and request.method == "POST"
        and url.path == "/games/prices/v3"
        and params
        == dict(
            country="US", shops="61,35", capacity="2", deals="false", vouchers="false"
        )
        and json.loads(request.content) == [price_id]
    ):
        return "prices"
    raise JointStop("identity_conflict")


async def _read(response: httpx.Response, maximum: int) -> bytes:
    if (
        response.headers.get("content-encoding", "identity").strip().lower()
        != "identity"
    ):
        raise JointStop("internal_contract")
    if response.is_stream_consumed:
        if len(response.content) > maximum:
            raise JointStop("internal_contract")
        return response.content
    data = bytearray()
    async for chunk in response.aiter_raw():
        if len(data) + len(chunk) > maximum:
            raise JointStop("internal_contract")
        data.extend(chunk)
    return bytes(data)


class StudyTransport(CollectorTransport):
    """Collectors may open several clients inside a single source turn."""

    def __init__(
        self,
        gate: Supply,
        stream: Stream,
        *,
        query: str | None = None,
        steam: int | None = None,
        scope: JointScope | None = None,
        route: Route | None = None,
        synthetic: bool,
        check: Callable[[], None],
        mock: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if (
            type(synthetic) is not bool
            or (synthetic and not isinstance(mock, httpx.MockTransport))
            or (not synthetic and mock is not None)
        ):
            raise JointStop("internal_contract")
        if route is not None:
            valid = (
                query is None
                and route.proof(
                    gate.worker, gate.first, stream, scope=scope, steam=steam
                )
                == gate.proof
            )
        elif gate.first == 14:
            valid = (
                stream == "itad"
                and type(steam) is int
                and 0 < steam <= 4294967295
                and query is None
                and scope is None
            )
        elif gate.first in (1, 17, 21, 25, 29, 33, 37):
            valid = stream == "igdb" and bool(query) and steam is None and scope is None
        else:
            valid = (
                scope is not None
                and query is None
                and steam is None
                and stream
                == {5: "igdb", 9: "steam_store", 10: "steam_reviews"}.get(gate.first)
                and scope.sha256 == gate.proof
                and stream in scope.requested_streams
            )
        if not valid:
            raise JointStop("identity_conflict")
        self._gate = gate
        self._check = check
        self._stream = stream
        self._query = query.encode("utf-8") if query else None
        self._scope = scope
        self._steam = steam
        self._price_id: str | None = (
            route.mapping.itad_id if route and route.mapping and steam else None
        )
        self._lock = asyncio.Lock()
        self._closed = False
        self._expires: float | None = None
        self._inner = (
            mock
            if mock is not None
            else httpx.AsyncHTTPTransport(retries=0, trust_env=False)
        )

    async def aclose(self) -> None:
        # The whole group, not an individual HTTPX client, owns this resource.
        return None

    async def close_owned(self) -> None:
        if not self._closed:
            self._closed = True
            await self._inner.aclose()

    def _bound(self, request: httpx.Request) -> tuple[str, int]:
        url = request.url
        if (
            self._closed
            or url.scheme != "https"
            or url.port not in (None, 443)
            or url.username
            or url.password
            or url.fragment
            or request.headers.get("host") != url.host
            or "cookie" in request.headers
            or "proxy-authorization" in request.headers
            or len(request.content) > 8192
        ):
            raise JointStop("internal_contract")
        if self._scope is not None:
            return request_boundary(self._stream, self._scope, request)
        try:
            if self._query is not None:
                stage = _identity(request, self._query)
            elif self._steam is not None:
                stage = _price(request, self._steam, self._price_id)
            else:
                raise JointStop("internal_contract")
        except (ValueError, UnicodeError, RecursionError):
            raise JointStop("internal_contract") from None
        _, call = self._gate.position(stage)
        return stage, call.maximum

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        async with self._lock:
            key, maximum = self._bound(request)
            timer = self._gate.timing
            cleanup = key == "revoke"
            with timer.measure("cleanup") if cleanup else nullcontext():
                return await self._exchange(request, key, maximum)

    async def _exchange(
        self, request: httpx.Request, key: str, maximum: int
    ) -> httpx.Response:
        timer = self._gate.timing
        start = timer.clock()
        profile = 17 <= self._gate.first <= 37 and key != "revoke"
        turn = SOURCE_TURN.get()
        if turn is None:
            raise JointStop("internal_contract")
        timer.slot, _ = self._gate.position(key)
        request.headers["Accept-Encoding"] = "identity"
        if key != "revoke":
            self._check()
        if "trace" in request.extensions:
            raise JointStop("internal_contract")
        if profile:
            timer.remaining(
                PROFILE_LIMITS,
                key,
                start,
                turn.deadline,
                issued=False,
                valid_until=self._expires,
            )
        permit = await self._gate.issue(key, maximum)
        if key != "revoke":
            self._check()
        self._gate.require_dispatch()
        limit = (
            timer.remaining(
                PROFILE_LIMITS,
                key,
                start,
                turn.deadline,
                issued=True,
                valid_until=self._expires,
            )
            if profile
            else None
        )
        wire = Wire(timer)
        request.extensions["trace"] = wire.trace
        try:
            with timer.measure("network"):
                async with asyncio.timeout(limit):
                    response = await self._inner.handle_async_request(request)
                    try:
                        data = await _read(response, maximum)
                    finally:
                        await response.aclose()
        except BaseException as exc:
            wire.finish(exc)
            raise
        finally:
            request.extensions.pop("trace", None)
        wire.finish(None)
        status = response.status_code
        if profile and status == 200 and key in ("token", "validate"):
            expires = _expiry(data, start, key)
            self._expires = min(self._expires or expires, expires)
        try:
            await self._gate.observe(permit, status, len(data), True)
        except Exception:
            # Keep a received token available for its one mandatory cleanup.
            # An unconfirmed observation still blocks all other work.
            if key != "token" or status != 200:
                raise
        if key == "lookup" and status == 200:
            result = as_object(bounded_json(data))
            if result.get("found") is not True:
                raise JointStop("identity_conflict")
            self._price_id = valid_uuid(as_object(result["game"])["id"])
        return httpx.Response(
            status,
            headers=response.headers,
            stream=httpx.ByteStream(data),
            request=request,
        )
