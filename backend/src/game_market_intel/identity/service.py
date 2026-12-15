"""Provider-neutral identity service with strict request-scoped Model D cleanup."""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass, field
from typing import Any, Literal, NoReturn, Protocol, runtime_checkable

from pydantic import ValidationError

from game_market_intel import igdb_maintenance
from game_market_intel.identity.igdb import IgdbIdentityAdapter, IgdbProjectionError
from game_market_intel.identity.models import (
    MAX_PROJECTED_RESPONSE_BYTES,
    IdentityErrorCategory,
    IdentityResolveData,
    IdentityResolveRequest,
    normalize_bounded_text,
)
from game_market_intel.identity.transport import (
    GAMES_RESPONSE_BYTES,
    REVOKE_RESPONSE_BYTES,
    TOKEN_RESPONSE_BYTES,
    VALIDATE_RESPONSE_BYTES,
    IdentityHttpResponse,
    IdentityTransport,
    IdentityTransportResponseInvalidError,
    IdentityTransportTimeoutError,
    IdentityTransportUpstreamError,
)

TOKEN_TIMEOUT_SECONDS = 4.0
VALIDATE_TIMEOUT_SECONDS = 3.0
GAMES_TIMEOUT_SECONDS = 8.0
REVOKE_TIMEOUT_SECONDS = 4.0
OVERALL_TIMEOUT_SECONDS = 20.0

_TOKEN_LATCHED_MESSAGE = (
    "Game identity lookup is disabled because token issuance or cleanup could not "
    "be confirmed safely. Restart the backend process before another lookup. Restart "
    "does not prove that an uncertain upstream token was revoked or expired."
)
_TOKEN_TIMEOUT_MESSAGE = (
    "IGDB could not obtain a trusted token issuance result before the bounded timeout. "
    "No retry was attempted. Restart the backend process before another lookup. "
    "Restart does not prove that an uncertain upstream token was revoked or expired."
)
_TOKEN_UPSTREAM_MESSAGE = (
    "IGDB could not obtain a trusted upstream token issuance response. No retry was "
    "attempted. Restart the backend process before another lookup. Restart does not "
    "prove that an uncertain upstream token was revoked or expired."
)
_TOKEN_RESPONSE_INVALID_MESSAGE = (
    "IGDB received an invalid bounded token-stage response, so token issuance could "
    "not be confirmed safely. No retry was attempted. Restart the backend process "
    "before another lookup. Restart does not prove that an uncertain upstream token "
    "was revoked or expired."
)
_TOKEN_UNEXPECTED_MESSAGE = (
    "IGDB could not obtain a trusted token-stage result. No retry was attempted. "
    "Restart the backend process before another lookup. Restart does not prove that "
    "an uncertain upstream token was revoked or expired."
)
_AUTHENTICATION_REJECTED_MESSAGE = (
    "The identity provider rejected the backend authentication request."
)
_CLEANUP_UNCERTAIN_MESSAGE = (
    "Token cleanup could not be confirmed. No identity candidates were published, "
    "and lookup is disabled until the backend process is restarted."
)
_MAINTENANCE_MESSAGE = "IGDB access is paused for maintenance."
_AGGREGATE_SAFE_ERROR_MESSAGES = frozenset(
    {
        _MAINTENANCE_MESSAGE,
        _TOKEN_LATCHED_MESSAGE,
        _TOKEN_TIMEOUT_MESSAGE,
        _TOKEN_UPSTREAM_MESSAGE,
        _TOKEN_RESPONSE_INVALID_MESSAGE,
        _TOKEN_UNEXPECTED_MESSAGE,
        _AUTHENTICATION_REJECTED_MESSAGE,
        _CLEANUP_UNCERTAIN_MESSAGE,
    }
)


@dataclass(frozen=True)
class IdentityCredentials:
    client_id: str
    client_secret: str = field(repr=False)


@dataclass(frozen=True)
class IdentityServiceWarning:
    category: Literal["identity_no_matches"]
    message: str


@dataclass(frozen=True)
class IdentityServiceResult:
    data: IdentityResolveData
    warnings: tuple[IdentityServiceWarning, ...] = ()


@dataclass(frozen=True)
class _IdentityServiceErrorFields(Exception):
    category: IdentityErrorCategory
    message: str
    status_code: int
    field: str | None = None


class IdentityServiceError(_IdentityServiceErrorFields):
    """Keep error fields frozen while allowing traceback updates on context exit."""


@runtime_checkable
class _ObservedTokenTransport(Protocol):
    """Optional handoff when a durable observation fails after a reply."""

    async def acquire_observed_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
        interrupted: Callable[[IdentityHttpResponse], None],
    ) -> IdentityHttpResponse: ...


class IdentityResolverService:
    """Resolve one volatile identity under the process guard and latch."""

    def __init__(
        self,
        transport: IdentityTransport,
        credentials: IdentityCredentials | None,
        *,
        adapter: IgdbIdentityAdapter | None = None,
        clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], float] = time.time,
        projection_error_observer: Callable[[str], None] | None = None,
        source_scope: Callable[[], AbstractAsyncContextManager[None]] | None = None,
    ) -> None:
        self._source_scope = source_scope or nullcontext
        self._transport = transport
        self._credentials = credentials
        self._adapter = adapter or IgdbIdentityAdapter()
        self._deadline_clock = clock
        self._utc_clock = utc_clock
        self._projection_error_observer = projection_error_observer
        self._active_guard = threading.Lock()
        self._authentication_uncertain = False

    async def resolve(self, request: IdentityResolveRequest) -> IdentityServiceResult:
        if not self._active_guard.acquire(blocking=False):
            raise IdentityServiceError(
                "identity_busy",
                (
                    "Another game identity lookup is active. Wait for it to finish "
                    "or cancel it."
                ),
                409,
            )
        try:
            if self._authentication_uncertain:
                raise IdentityServiceError(
                    "identity_cleanup_uncertain",
                    _TOKEN_LATCHED_MESSAGE,
                    503,
                )
            if igdb_maintenance.issuance.held():
                raise IdentityServiceError(
                    "identity_configuration",
                    _MAINTENANCE_MESSAGE,
                    503,
                )
            if self._credentials is None:
                # Local maintenance does not establish a credential failure.
                raise IdentityServiceError(
                    "identity_configuration",
                    (
                        "Game identity lookup is not configured. Set both backend-only "
                        "IGDB "
                        "credential settings and restart the local backend."
                    ),
                    503,
                )
            # Queue outside the provider's existing operation clock; the scope
            # retains ownership through token revocation and cancellation cleanup.
            async with self._source_scope():
                return await self._resolve_with_credentials(request, self._credentials)
        finally:
            self._active_guard.release()

    def _latch(self) -> None:
        self._authentication_uncertain = True

    def _remaining_timeout(self, deadline: float, stage_cap: float) -> float:
        remaining = deadline - self._deadline_clock()
        if remaining <= 0:
            raise IdentityServiceError(
                "identity_timeout",
                "The bounded game identity lookup exceeded its overall deadline.",
                503,
            )
        return min(stage_cap, remaining)

    async def _call_stage(
        self,
        factory: Callable[[float], Awaitable[IdentityHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> IdentityHttpResponse:
        timeout_seconds = self._remaining_timeout(deadline, stage_cap)
        try:
            return await asyncio.wait_for(
                factory(timeout_seconds),
                timeout=timeout_seconds,
            )
        except TimeoutError as exc:
            raise IdentityTransportTimeoutError from exc

    async def _acquire_token(
        self,
        credentials: IdentityCredentials,
        deadline: float,
    ) -> str:
        # Only this acquisition owns the transient response. Cleanup runs
        # outside the provider lock under the original overall deadline.
        orphan: list[IdentityHttpResponse] = []
        try:
            return await self._request_token(credentials, deadline, orphan.append)
        except (asyncio.CancelledError, IdentityServiceError) as error:
            if orphan:
                try:
                    token = self._trusted_token(orphan.pop())
                    await self._revoke_with_cancellation_cleanup(
                        credentials, token, deadline
                    )
                except IdentityServiceError:
                    if not isinstance(error, asyncio.CancelledError):
                        raise
            raise
        finally:
            orphan.clear()

    async def _request_token(
        self,
        credentials: IdentityCredentials,
        deadline: float,
        interrupted: Callable[[IdentityHttpResponse], None],
    ) -> str:
        def acquire(timeout: float) -> Awaitable[IdentityHttpResponse]:
            if isinstance(self._transport, _ObservedTokenTransport):
                return self._transport.acquire_observed_token(
                    credentials.client_id,
                    credentials.client_secret,
                    timeout_seconds=timeout,
                    interrupted=interrupted,
                )
            return self._transport.acquire_app_token(
                credentials.client_id,
                credentials.client_secret,
                timeout_seconds=timeout,
            )

        try:
            response = await self._call_stage(
                acquire,
                deadline=deadline,
                stage_cap=TOKEN_TIMEOUT_SECONDS,
            )
        except asyncio.CancelledError:
            self._latch()
            raise
        except IdentityTransportTimeoutError as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_timeout",
                _TOKEN_TIMEOUT_MESSAGE,
                503,
            ) from exc
        except IdentityTransportUpstreamError as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_upstream",
                _TOKEN_UPSTREAM_MESSAGE,
                503,
            ) from exc
        except IdentityTransportResponseInvalidError as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_response_invalid",
                _TOKEN_RESPONSE_INVALID_MESSAGE,
                502,
            ) from exc
        except Exception as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_upstream",
                _TOKEN_UNEXPECTED_MESSAGE,
                503,
            ) from exc
        if response.status_code != 200:
            _validate_response_bytes(response, TOKEN_RESPONSE_BYTES)
            _raise_http_failure("token", response.status_code)
        return self._trusted_token(response)

    def _trusted_token(self, response: IdentityHttpResponse) -> str:
        try:
            _validate_response_bytes(response, TOKEN_RESPONSE_BYTES)
            payload = _json_payload(response)
            token = _validate_token_payload(payload)
        except IdentityServiceError as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_response_invalid",
                _TOKEN_RESPONSE_INVALID_MESSAGE,
                502,
            ) from exc
        return token

    async def _validate_token(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.validate_app_token(
                    token,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=VALIDATE_TIMEOUT_SECONDS,
            )
        except IdentityTransportTimeoutError as exc:
            raise IdentityServiceError(
                "identity_timeout",
                (
                    "Token validation exceeded its bounded timeout. No retry was "
                    "attempted."
                ),
                503,
            ) from exc
        except IdentityTransportUpstreamError as exc:
            raise IdentityServiceError(
                "identity_upstream",
                (
                    "Token validation failed at the identity provider. No retry was "
                    "attempted."
                ),
                503,
            ) from exc
        except IdentityTransportResponseInvalidError as exc:
            raise IdentityServiceError(
                "identity_response_invalid",
                "Token validation returned an invalid bounded response.",
                502,
            ) from exc
        _validate_response_bytes(response, VALIDATE_RESPONSE_BYTES)
        if response.status_code != 200:
            _raise_http_failure("validate", response.status_code)
        _validate_validation_payload(_json_payload(response), credentials.client_id)

    async def _query_games(
        self,
        request: IdentityResolveRequest,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> list[Any]:
        query = self._adapter.build_query(request)
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.query_games(
                    credentials.client_id,
                    token,
                    query,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=GAMES_TIMEOUT_SECONDS,
            )
        except IdentityTransportTimeoutError as exc:
            raise IdentityServiceError(
                "identity_timeout",
                (
                    "The IGDB identity query exceeded its bounded timeout. No retry "
                    "was attempted."
                ),
                503,
            ) from exc
        except IdentityTransportUpstreamError as exc:
            raise IdentityServiceError(
                "identity_upstream",
                (
                    "IGDB could not complete the bounded identity query. No retry was "
                    "attempted."
                ),
                503,
            ) from exc
        except IdentityTransportResponseInvalidError as exc:
            raise IdentityServiceError(
                "identity_response_invalid",
                (
                    "IGDB returned an invalid bounded response; no candidates were "
                    "published."
                ),
                502,
            ) from exc
        _validate_response_bytes(response, GAMES_RESPONSE_BYTES)
        if response.status_code != 200:
            _raise_http_failure("games", response.status_code)
        payload = _json_payload(response)
        if type(payload) is not list:
            raise IdentityServiceError(
                "identity_response_invalid",
                (
                    "IGDB returned an invalid identity response; no candidates were "
                    "published."
                ),
                502,
            )
        return payload

    async def _revoke_token(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        try:
            response = await self._call_stage(
                lambda timeout: self._transport.revoke_app_token(
                    credentials.client_id,
                    token,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=REVOKE_TIMEOUT_SECONDS,
            )
            if not confirmed_revocation(response):
                raise IdentityTransportResponseInvalidError
        except asyncio.CancelledError:
            self._latch()
            raise
        except (
            IdentityTransportTimeoutError,
            IdentityTransportUpstreamError,
            IdentityTransportResponseInvalidError,
            IdentityServiceError,
        ) as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_cleanup_uncertain",
                _CLEANUP_UNCERTAIN_MESSAGE,
                503,
            ) from exc
        except Exception as exc:
            self._latch()
            raise IdentityServiceError(
                "identity_cleanup_uncertain",
                _CLEANUP_UNCERTAIN_MESSAGE,
                503,
            ) from exc

    async def _revoke_with_cancellation_cleanup(
        self,
        credentials: IdentityCredentials,
        token: str,
        deadline: float,
    ) -> None:
        # The task is request-scoped: every branch below awaits it before returning.
        cleanup = asyncio.create_task(self._revoke_token(credentials, token, deadline))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cleanup.cancel()
                try:
                    await cleanup
                except asyncio.CancelledError:
                    pass
                self._latch()
                raise
            except IdentityServiceError:
                pass
            raise

    async def _resolve_with_credentials(
        self,
        request: IdentityResolveRequest,
        credentials: IdentityCredentials,
    ) -> IdentityServiceResult:
        evaluation_instant = self._utc_clock()
        deadline = self._deadline_clock() + OVERALL_TIMEOUT_SECONDS
        token = await self._acquire_token(credentials, deadline)
        pending_error: BaseException | None = None
        data: IdentityResolveData | None = None
        try:
            await self._validate_token(credentials, token, deadline)
            payload = await self._query_games(
                request,
                credentials,
                token,
                deadline,
            )
            try:
                candidates = self._adapter.project_candidates(
                    payload,
                    request,
                    evaluation_instant=evaluation_instant,
                )
                data = IdentityResolveData(
                    request_mode=request.mode,
                    candidates=candidates,
                )
                if (
                    len(data.model_dump_json().encode("utf-8"))
                    > MAX_PROJECTED_RESPONSE_BYTES
                ):
                    raise IgdbProjectionError("projected_response_bytes")
            except (IgdbProjectionError, ValidationError, UnicodeError) as exc:
                if self._projection_error_observer is not None:
                    code = (
                        exc.code
                        if isinstance(exc, IgdbProjectionError)
                        else "model_validation"
                        if isinstance(exc, ValidationError)
                        else "unicode"
                    )
                    self._projection_error_observer(code)
                raise IdentityServiceError(
                    "identity_response_invalid",
                    (
                        "IGDB returned an invalid identity response; no candidates "
                        "were published."
                    ),
                    502,
                ) from exc
        except BaseException as exc:
            pending_error = exc
        try:
            await self._revoke_with_cancellation_cleanup(credentials, token, deadline)
        except asyncio.CancelledError:
            raise
        except IdentityServiceError:
            raise
        if pending_error is not None:
            raise pending_error
        if data is None:
            raise IdentityServiceError(
                "identity_response_invalid",
                (
                    "IGDB returned an invalid identity response; no candidates were "
                    "published."
                ),
                502,
            )
        return identity_result(data)


def identity_result(data: IdentityResolveData) -> IdentityServiceResult:
    """Present the same warnings for direct and reviewed source turns."""
    warnings = (
        (
            IdentityServiceWarning(
                "identity_no_matches",
                (
                    "IGDB returned no matching identities. Refine the name or "
                    "enter an exact IGDB ID."
                ),
            ),
        )
        if not data.candidates
        else ()
    )
    return IdentityServiceResult(data=data, warnings=warnings)


def _validate_response_bytes(response: IdentityHttpResponse, cap: int) -> None:
    if response.content_length is not None:
        try:
            declared = int(response.content_length, 10)
        except ValueError as exc:
            raise IdentityServiceError(
                "identity_response_invalid",
                "An upstream identity response declared an invalid length.",
                502,
            ) from exc
        if declared < 0 or declared > cap:
            raise IdentityServiceError(
                "identity_response_invalid",
                "An upstream identity response exceeded its byte limit.",
                502,
            )
    if len(response.body) > cap:
        raise IdentityServiceError(
            "identity_response_invalid",
            "An upstream identity response exceeded its byte limit.",
            502,
        )


def confirmed_revocation(response: IdentityHttpResponse) -> bool:
    """Use one acceptance rule at the durable and in-memory boundaries."""
    try:
        _validate_response_bytes(response, REVOKE_RESPONSE_BYTES)
    except IdentityServiceError:
        return False
    return response.status_code == 200


def _json_payload(response: IdentityHttpResponse) -> Any:
    media_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise IdentityServiceError(
            "identity_response_invalid",
            "An upstream identity response used an unexpected media type.",
            502,
        )
    try:
        decoded = response.body.decode("utf-8", "strict")
        return json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IdentityServiceError(
            "identity_response_invalid",
            "An upstream identity response was not valid bounded JSON.",
            502,
        ) from exc


def _validate_token_string(value: Any) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    try:
        encoded = value.encode("utf-8", "strict")
    except UnicodeEncodeError as exc:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        ) from exc
    if len(value) > 2048 or len(encoded) > 8192:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    if any(ord(character) <= 0x20 or ord(character) == 0x7F for character in value):
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    return value


def _validate_token_payload(payload: Any) -> str:
    if type(payload) is not dict or frozenset(payload) != frozenset(
        {"access_token", "expires_in", "token_type"}
    ):
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    token = _validate_token_string(payload["access_token"])
    if type(payload["expires_in"]) is not int or payload["expires_in"] < 1:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    if (
        type(payload["token_type"]) is not str
        or payload["token_type"].casefold() != "bearer"
    ):
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid bounded app-token response.",
            502,
        )
    return token


def project_identity_service_error_message(error: IdentityServiceError) -> str | None:
    """Return only a fixed service-owned message approved for aggregate display."""

    if error.message in _AGGREGATE_SAFE_ERROR_MESSAGES:
        return error.message
    return None


def _validate_validation_payload(payload: Any, expected_client_id: str) -> None:
    if type(payload) is not dict:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    keys = frozenset(payload)
    allowed = frozenset({"client_id", "scopes", "expires_in", "login", "user_id"})
    required = frozenset({"client_id", "scopes", "expires_in"})
    if not required.issubset(keys) or not keys.issubset(allowed):
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    if (
        type(payload["client_id"]) is not str
        or payload["client_id"] != expected_client_id
    ):
        raise IdentityServiceError(
            "identity_authentication",
            "The validated app token does not match the configured Twitch client.",
            502,
        )
    if type(payload["expires_in"]) is not int or payload["expires_in"] < 1:
        raise IdentityServiceError(
            "identity_authentication",
            "The validated app token has an invalid expiry.",
            502,
        )
    if payload.get("login") is not None or payload.get("user_id") is not None:
        raise IdentityServiceError(
            "identity_authentication",
            "The validated token is not a server-to-server app token.",
            502,
        )
    raw_scopes = payload["scopes"]
    if raw_scopes is None:
        scopes: list[Any] = []
    elif type(raw_scopes) is list:
        scopes = raw_scopes
    else:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    if len(scopes) > 32:
        raise IdentityServiceError(
            "identity_response_invalid",
            "Twitch returned an invalid token-validation response.",
            502,
        )
    for scope in scopes:
        try:
            normalize_bounded_text(
                scope,
                minimum_scalars=1,
                maximum_scalars=128,
                maximum_bytes=512,
            )
        except ValueError as exc:
            raise IdentityServiceError(
                "identity_response_invalid",
                "Twitch returned an invalid token-validation response.",
                502,
            ) from exc


def _raise_http_failure(
    stage: Literal["token", "validate", "games"], status: int
) -> NoReturn:
    if status == 429:
        raise IdentityServiceError(
            "identity_rate_limited",
            (
                "The identity provider rate-limited this bounded lookup. No retry "
                "was attempted."
            ),
            503,
        )
    if stage in {"token", "validate"} and status in {400, 401, 403}:
        raise IdentityServiceError(
            "identity_authentication",
            _AUTHENTICATION_REJECTED_MESSAGE,
            502,
        )
    if stage == "games" and status in {401, 403}:
        raise IdentityServiceError(
            "identity_authentication",
            "IGDB rejected the validated app token. No retry was attempted.",
            502,
        )
    raise IdentityServiceError(
        "identity_upstream",
        (
            "The identity provider could not complete the bounded lookup. No retry "
            "was attempted."
        ),
        503 if status >= 500 else 502,
    )
