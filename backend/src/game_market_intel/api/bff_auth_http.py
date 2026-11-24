"""Bounded authentication and public capability routes over Runtime 1 through 4."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import replace
from functools import partial
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from game_market_intel.api.bff_administration_identity import (
    AdministrationRequestDenied,
)
from game_market_intel.api.bff_auth_admission import AuthAdmissionRejected
from game_market_intel.api.bff_auth_models import (
    MAX_QUERY_BYTES,
    BffAuthenticationCapabilities,
    BffAuthenticationEnvelope,
    BffAuthError,
    BffAuthErrorCode,
    BffAuthorizationStartedData,
    BffCapabilitiesEnvelope,
    callback_request,
)
from game_market_intel.api.bff_auth_runtime import (
    CALLBACK_PATH,
    BffAuthenticationRuntime,
)
from game_market_intel.api.bff_http_common import (
    MAX_RESPONSE_BYTES,
    SECURITY_HEADERS,
    SESSION_COOKIE_NAME,
    TRANSACTION_COOKIE_NAME,
    RejectedRequest,
    await_owned,
    await_worker,
    bounded_body,
    clear_cookie,
    content_length,
    cookie_values,
    raw_headers,
    replacement_cookie,
)
from game_market_intel.api.bff_session_http import _intent_response, _intent_uuid
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.callback_brand import CSP as CALLBACK_CSP
from game_market_intel.api.callback_brand import callback_document
from game_market_intel.api.callback_password_copy import (
    CallbackLanguage,
    callback_language,
    password_failure_copy,
)
from game_market_intel.authentication.auth0_profile import (
    adapt_auth0_authorization_request,
)
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationRequestMetadata,
    http_origin_matches,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
    OidcAuthorizationAdaptationResult,
)
from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcCallbackOutcome,
    OidcCallbackRequest,
    OidcCallbackResult,
)
from game_market_intel.authentication.oidc_discovery import (
    ValidatedOidcDiscoveryMetadata,
)
from game_market_intel.authentication.oidc_handoff import (
    ApplicationSessionCredentialIntent,
    OidcAuthenticationHandoffOutcome,
    OidcAuthenticationHandoffRequest,
    OidcAuthenticationHandoffResult,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationOutcome,
    OidcInitiationRequest,
    OidcInitiationResult,
)
from game_market_intel.authentication.oidc_provider import (
    OidcDiscoveryPreflightResult,
    OidcProtocolOutcome,
)
from game_market_intel.authentication.research_session_policy import V4
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
    RevocationIntentResult,
)
from game_market_intel.storage.postgresql.administration import (
    AdministrationAccessDenied,
)

AUTHENTICATION_OPERATIONS = (
    ("POST", "/api/v1/auth/sign-up"),
    ("POST", "/api/v1/auth/sign-in"),
    ("GET", CALLBACK_PATH),
    ("GET", "/api/v1/auth/capabilities"),
)
type BorrowAuthenticationRuntime = Callable[
    [], AbstractAsyncContextManager[BffAuthenticationRuntime]
]
_ERROR = "Authentication response is unavailable."


def _response(
    data: BffAuthorizationStartedData | None = None,
    *,
    status: int = 200,
    error: BffAuthErrorCode | None = None,
    cookies: tuple[str, ...] = (),
    redirect: bool = False,
    redirect_path: Literal["/", "/administration"] = "/",
) -> Response:
    if redirect:
        body = b""
    else:
        envelope = BffAuthenticationEnvelope(
            data=data, errors=() if error is None else (BffAuthError(code=error),)
        )
        body = json.dumps(
            envelope.model_dump(mode="json"),
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    if len(body) > MAX_RESPONSE_BYTES or len(cookies) > 2:
        raise ValueError(_ERROR)
    headers = dict(SECURITY_HEADERS)
    headers["Vary"] = "Cookie, Origin, Sec-Fetch-Site, Sec-Fetch-Mode, Sec-Fetch-Dest"
    if redirect:
        if status != 303 or redirect_path not in ("/", "/administration"):
            raise ValueError(_ERROR)
        headers["Location"] = redirect_path
    encoded_cookies: list[tuple[bytes, bytes]] = []
    for cookie in cookies:
        if not cookie.isascii() or any(
            ord(char) < 32 or ord(char) > 126 for char in cookie
        ):
            raise ValueError(_ERROR)
        encoded_cookies.append((b"set-cookie", cookie.encode("ascii")))
    response = Response(
        body,
        status_code=status,
        headers=headers,
        media_type=None if redirect else "application/json",
    )
    response.raw_headers.extend(encoded_cookies)
    return response


def safe_auth_error(
    status: int, code: BffAuthErrorCode, *, clear_transaction: bool = False
) -> Response:
    # Independently assembled fallback never publishes an application credential.
    headers = dict(SECURITY_HEADERS)
    headers["Vary"] = "Cookie, Origin, Sec-Fetch-Site, Sec-Fetch-Mode, Sec-Fetch-Dest"
    if clear_transaction:
        headers["Set-Cookie"] = clear_cookie(TRANSACTION_COOKIE_NAME)
    return Response(
        BffAuthenticationEnvelope(
            data=None, errors=(BffAuthError(code=code),)
        ).model_dump_json(),
        status_code=status,
        media_type="application/json",
        headers=headers,
    )


def callback_failure(
    status: Literal[401, 503],
    *,
    password_evidence: bool | None = None,
    language: CallbackLanguage = "en",
) -> Response:
    """Fixed navigation only; no runtime, private values or retryable operation."""
    if (
        type(status) is not int
        or status not in (401, 503)
        or (password_evidence is not None and status != 503)
    ):
        raise ValueError(_ERROR)
    title, message = (
        (
            "Sign-in could not be completed",
            "Sign-in could not be completed. "
            "Return to GameMarketLens and try signing in again.",
        )
        if status == 401
        else (
            "Service temporarily unavailable",
            "The service is temporarily unavailable. "
            "Return to GameMarketLens and try again later.",
        )
    )
    headers = dict(SECURITY_HEADERS)
    headers["Vary"] = "Cookie, Origin, Sec-Fetch-Site, Sec-Fetch-Mode, Sec-Fetch-Dest"
    headers["Set-Cookie"] = clear_cookie(TRANSACTION_COOKIE_NAME)
    headers["Content-Security-Policy"] = CALLBACK_CSP
    login_label = None
    if password_evidence is not None:
        title, message, login_label = password_failure_copy(password_evidence, language)
        headers["Vary"] += ", Accept-Language"
    return Response(
        callback_document(title, message, language=language, login_label=login_label),
        status_code=status,
        media_type="text/html",
        headers=headers,
    )


def _target(
    request: Request, origin: str, path: str
) -> tuple[dict[bytes, str], list[bytes]]:
    headers, cookies = raw_headers(request)
    scope = request.scope
    host = headers.get(b"host")
    if (
        scope.get("scheme") != "https"
        or scope.get("root_path", "")
        or scope.get("path") != path
        or scope.get("raw_path", path.encode("ascii")) != path.encode("ascii")
        or host is None
        or not http_origin_matches(
            origin, origin="https://" + host, referer=None, sec_fetch_site="same-origin"
        )
    ):
        raise RejectedRequest()
    return headers, cookies


def _validated_metadata(
    value: OidcDiscoveryPreflightResult, runtime: BffAuthenticationRuntime
) -> ValidatedOidcDiscoveryMetadata:
    config = runtime.config.provider_configuration
    assert config is not None
    if type(value) is not OidcDiscoveryPreflightResult:
        raise ValueError(_ERROR)
    result = replace(value)
    if (
        result.outcome is not OidcProtocolOutcome.AVAILABLE
        or type(result.metadata) is not ValidatedOidcDiscoveryMetadata
    ):
        raise ValueError(_ERROR)
    metadata = replace(result.metadata)
    if metadata.issuer != config.provider_issuer:
        raise ValueError(_ERROR)
    for uri in (
        metadata.issuer,
        metadata.authorization_endpoint,
        metadata.token_endpoint,
        metadata.jwks_uri,
    ):
        runtime.endpoint_origin_policy._validate_uri(uri, allow_query=False)
        if any(char in uri for char in "?#"):
            raise ValueError(_ERROR)
    return metadata


async def _initiate(
    runtime: BffAuthenticationRuntime,
    intent: Literal["sign_in", "sign_up"],
    revocation_intent: RevocationIntentCommand | None = None,
    ui_locale: str | None = None,
    *,
    keep_device: bool = False,
    administration_proof: BusinessSessionAuthorization | None = None,
) -> Response:
    administration = runtime.administration
    if keep_device and (
        not runtime.config.device_login_enabled
        or intent != "sign_in"
        or revocation_intent is not None
        or administration_proof is not None
    ):
        raise RejectedRequest()
    if administration_proof is not None and (
        administration is None or intent != "sign_in" or revocation_intent is not None
    ):
        raise ValueError(_ERROR)
    with runtime.admission.admit("initiation"):
        metadata = _validated_metadata(
            await runtime.provider_adapter.preflight_authorization(), runtime
        )
        destination = "research_device" if keep_device else "research"
        if administration_proof is not None:
            destination = (
                "administration_device"
                if administration_proof.policy_version == V4
                else "administration"
            )
        request = OidcInitiationRequest(
            intent,
            destination,
            runtime.session.correlation_id(),
            revocation_intent,
        )
        result = await await_worker(partial(runtime.initiation.initiate, request))
        if type(result) is not OidcInitiationResult:
            raise ValueError(_ERROR)
        result = replace(result)
        if result.outcome is not OidcInitiationOutcome.STARTED:
            raise ValueError(_ERROR)
        authorization = result.authorization_request_intent
        transaction = result.transaction_cookie_intent
        assert authorization is not None and transaction is not None
        generic = runtime.provider_adapter.adapt_authorization(
            metadata=metadata, initiation_intent=authorization
        )
        profile = runtime.config.profile
        assert profile is not None
        decorated = adapt_auth0_authorization_request(
            profile=profile,
            generic_result=generic,
            initiation_intent=authorization,
            controlled_account_activation=runtime.config.controlled_account_activation,
            fresh_authentication=runtime.config.password_candidate,
            ui_locale=ui_locale,
        )
        if type(decorated) is not OidcAuthorizationAdaptationResult:
            raise ValueError(_ERROR)
        decorated = replace(decorated)
        if decorated.outcome is not OidcAuthorizationAdaptationOutcome.AVAILABLE:
            raise ValueError(_ERROR)
        redirect = decorated.redirect_intent
        assert redirect is not None
        redirect = replace(redirect)
        if redirect.authorization_endpoint != metadata.authorization_endpoint:
            raise ValueError(_ERROR)
        url = (
            redirect.authorization_endpoint
            + "?"
            + urlencode(redirect.parameters, encoding="utf-8", errors="strict")
        )
        data = BffAuthorizationStartedData(authorization_url=url)
        if administration_proof is not None:
            if administration is None or result.authorization_attempt_id is None:
                raise ValueError(_ERROR)
            await await_worker(
                partial(
                    administration.begin,
                    administration_proof,
                    result.authorization_attempt_id,
                    runtime.session.correlation_id(),
                )
            )
        transaction = replace(transaction)
        cookie = replacement_cookie(
            TRANSACTION_COOKIE_NAME,
            transaction.cookie_value,
            transaction.expires_at,
            runtime.session.completed_at(),
        )
        return _response(data, cookies=(cookie,))


async def _callback(
    runtime: BffAuthenticationRuntime,
    request: OidcCallbackRequest,
    language: CallbackLanguage = "en",
) -> Response:
    with runtime.admission.admit("callback"):
        result = await runtime.callback.complete_callback(request)
        if type(result) is not OidcCallbackResult:
            return callback_failure(503)
        result = replace(result)
        if result.outcome is OidcCallbackOutcome.RESTART_REQUIRED:
            return callback_failure(401)
        if (
            result.outcome is not OidcCallbackOutcome.HANDOFF_READY
            or type(request) is not OidcAuthorizationCodeCallbackRequest
        ):
            return callback_failure(503)
        material = result.handoff_material
        assert material is not None
        material = replace(material, identity=replace(material.identity))
        administration = runtime.administration
        destination = material.return_destination
        management = destination in {"administration", "administration_device"}
        if management:
            if administration is None or material.intent != "sign_in":
                return callback_failure(503)
        elif destination == "research_device":
            if not runtime.config.device_login_enabled or material.intent != "sign_in":
                return callback_failure(503)
        elif destination != "research":
            return callback_failure(503)
        completed = await await_worker(
            partial(
                runtime.handoff.complete_handoff,
                OidcAuthenticationHandoffRequest(
                    material, SafeBrowserClientMetadata(None, None)
                ),
            )
        )
        if type(completed) is not OidcAuthenticationHandoffResult:
            return callback_failure(503)
        completed = replace(completed)
        if completed.outcome is OidcAuthenticationHandoffOutcome.RESTART_REQUIRED:
            return callback_failure(401)
        if completed.outcome in {
            OidcAuthenticationHandoffOutcome.PASSWORD_EVIDENCE_UNAVAILABLE,
            OidcAuthenticationHandoffOutcome.PASSWORD_VERIFICATION_UNAVAILABLE,
        }:
            logging.getLogger(__name__).warning(
                "callback_password_check_incomplete reason=%s", completed.outcome.value
            )
            return callback_failure(
                503,
                password_evidence=(
                    completed.outcome
                    is OidcAuthenticationHandoffOutcome.PASSWORD_EVIDENCE_UNAVAILABLE
                ),
                language=language,
            )
        credential = completed.session_credential_intent
        if (
            completed.outcome is not OidcAuthenticationHandoffOutcome.SESSION_READY
            or completed.return_destination != destination
            or type(credential) is not ApplicationSessionCredentialIntent
        ):
            return callback_failure(503)
        credential = replace(credential)
        if management:
            assert administration is not None
            try:
                await await_worker(
                    partial(
                        administration.complete,
                        credential.session_cookie_value,
                        material,
                        runtime.session.correlation_id(),
                    )
                )
            except (AdministrationRequestDenied, AdministrationAccessDenied):
                return callback_failure(401)
        cookie = replacement_cookie(
            SESSION_COOKIE_NAME,
            credential.session_cookie_value,
            credential.absolute_expires_at,
            runtime.session.completed_at(),
        )
        return _response(
            status=303,
            redirect=True,
            redirect_path="/administration" if management else "/",
            cookies=(clear_cookie(TRANSACTION_COOKIE_NAME), cookie),
        )


def build_bff_authentication_router(
    *,
    expected_origin: str,
    borrow_runtime: BorrowAuthenticationRuntime,
    public_sign_up_enabled: bool = False,
    administration_enabled: bool = False,
    device_login_enabled: bool = False,
    password_candidate: bool = False,
) -> APIRouter:
    if (
        not canonical_origin(expected_origin)
        or not callable(borrow_runtime)
        or type(public_sign_up_enabled) is not bool
        or type(administration_enabled) is not bool
        or type(device_login_enabled) is not bool
        or (device_login_enabled and not password_candidate)
        or type(password_candidate) is not bool
    ):
        raise ValueError(_ERROR)
    router = APIRouter(redirect_slashes=False)
    capabilities = BffCapabilitiesEnvelope(
        data=BffAuthenticationCapabilities(
            public_sign_up_enabled=public_sign_up_enabled,
            device_login_enabled=True if device_login_enabled else None,
        )
    ).model_dump_json(exclude_none=True)

    async def capabilities_handler(request: Request) -> Response:
        try:
            headers, _ = _target(request, expected_origin, "/api/v1/auth/capabilities")
            if (
                request.method != "GET"
                or request.scope.get("query_string", b"")
                or b"content-type" in headers
                or content_length(headers) not in (None, 0)
            ):
                raise RejectedRequest()
            if not http_origin_matches(
                expected_origin,
                origin=headers.get(b"origin"),
                referer=headers.get(b"referer"),
                sec_fetch_site=headers.get(b"sec-fetch-site"),
            ):
                raise RejectedRequest(403)
            # Configuration only: never receive a body or borrow a runtime.
            return Response(
                capabilities, media_type="application/json", headers=SECURITY_HEADERS
            )
        except RejectedRequest as error:
            return safe_auth_error(
                error.status,
                "forbidden" if error.status == 403 else "invalid_request",
            )

    router.add_api_route(
        "/api/v1/auth/capabilities",
        capabilities_handler,
        methods=["GET"],
        response_model=None,
        name="authentication_capabilities",
    )

    def initiation_handler(
        intent: Literal["sign_in", "sign_up"], path: str
    ) -> Callable[[Request], object]:
        async def handle(request: Request) -> Response:
            try:
                async with borrow_runtime() as runtime:
                    runtime.require_available()
                    if runtime.config.expected_origin != expected_origin:
                        raise ValueError(_ERROR)
                    headers, cookies = _target(request, expected_origin, path)
                    if (
                        request.scope.get("query_string", b"")
                        or headers.get(b"content-type", "").lower()
                        != "application/json"
                    ):
                        raise RejectedRequest()
                    selected_cookies = cookie_values(
                        cookies,
                        str(request.scope.get("http_version", "1.1")),
                        names=(SESSION_COOKIE_NAME, TRANSACTION_COOKIE_NAME),
                    )
                    if not http_origin_matches(
                        expected_origin,
                        origin=headers.get(b"origin"),
                        referer=headers.get(b"referer"),
                        sec_fetch_site=headers.get(b"sec-fetch-site"),
                    ):
                        raise RejectedRequest(403)
                    payload = await bounded_body(
                        request,
                        content_length(headers),
                        mutation=True,
                        fields=frozenset(
                            {"revocation_intent_id", "session_duration", "ui_locale"}
                        )
                        if intent == "sign_in"
                        else frozenset({"ui_locale"}),
                    )
                    keep_device = "session_duration" in payload
                    if keep_device and (
                        payload["session_duration"] != "seven_days"
                        or not device_login_enabled
                        or "revocation_intent_id" in payload
                    ):
                        raise RejectedRequest()
                    binding: RevocationIntentCommand | None = None
                    if "revocation_intent_id" in payload:
                        intent_id = _intent_uuid(payload["revocation_intent_id"])
                        metadata = SessionMutationRequestMetadata(
                            method=request.method,
                            origin=headers.get(b"origin"),
                            referer=headers.get(b"referer"),
                            sec_fetch_site=headers.get(b"sec-fetch-site"),
                            content_type=headers.get(b"content-type"),
                            csrf_token=headers.get(b"x-gmi-csrf"),
                            session_cookie=selected_cookies.get(SESSION_COOKIE_NAME),
                            correlation_id=runtime.session.correlation_id(),
                        )
                        checked = await await_worker(
                            partial(
                                runtime.session.revocation_intents.reauthentication_binding,
                                metadata,
                                intent_id,
                            )
                        )
                        if isinstance(checked, RevocationIntentResult):
                            return _intent_response(checked)
                        binding = checked
                    return await await_owned(
                        lambda: _initiate(
                            runtime,
                            intent,
                            binding,
                            payload.get("ui_locale"),
                            keep_device=keep_device,
                        )
                    )
            except RejectedRequest as error:
                return safe_auth_error(
                    error.status,
                    "forbidden" if error.status == 403 else "invalid_request",
                )
            except AuthAdmissionRejected as error:
                return safe_auth_error(
                    error.status,
                    "rate_limited" if error.status == 429 else "service_unavailable",
                )
            except ClientDisconnect:
                return safe_auth_error(400, "invalid_request")
            except Exception:
                return safe_auth_error(503, "service_unavailable")

        return handle

    async def callback_handler(request: Request) -> Response:
        owned_target = False
        try:
            # Validate configured ownership and ingress before borrowing resources.
            headers, cookies = _target(request, expected_origin, CALLBACK_PATH)
            owned_target = True
            length = content_length(headers)
            if (
                b"content-type" in headers
                or length not in (None, 0)
                or headers.get(b"sec-fetch-mode") != "navigate"
                or headers.get(b"sec-fetch-dest") != "document"
                or headers.get(b"sec-fetch-site")
                not in ("same-origin", "same-site", "cross-site", "none")
            ):
                raise RejectedRequest()
            selected = cookie_values(
                cookies,
                str(request.scope.get("http_version", "1.1")),
                names=(SESSION_COOKIE_NAME, TRANSACTION_COOKIE_NAME),
            )
            query = request.scope.get("query_string", b"")
            if len(query) > MAX_QUERY_BYTES:
                raise RejectedRequest(413)
            await bounded_body(request, length, mutation=False)
            transaction = selected.get(TRANSACTION_COOKIE_NAME)
            if not query or transaction is None:
                return callback_failure(401)
            async with borrow_runtime() as runtime:
                runtime.require_available()
                if runtime.config.expected_origin != expected_origin:
                    raise ValueError(_ERROR)
                provider = runtime.config.provider_configuration
                assert provider is not None
                correlation_id = runtime.session.correlation_id()
                try:
                    value = callback_request(
                        query,
                        transaction_cookie=transaction,
                        issuer=provider.provider_issuer,
                        correlation_id=correlation_id,
                    )
                except ValueError:
                    return callback_failure(401)
                language = callback_language(headers.get(b"accept-language"))
                return await await_owned(lambda: _callback(runtime, value, language))
        except AuthAdmissionRejected as error:
            if error.status == 503 and owned_target:
                return callback_failure(503)
            return safe_auth_error(
                error.status,
                "rate_limited" if error.status == 429 else "service_unavailable",
                clear_transaction=owned_target,
            )
        except RejectedRequest as error:
            return safe_auth_error(
                error.status, "invalid_request", clear_transaction=owned_target
            )
        except ClientDisconnect:
            return safe_auth_error(
                400, "invalid_request", clear_transaction=owned_target
            )
        except Exception:
            return (
                callback_failure(503)
                if owned_target
                else safe_auth_error(503, "service_unavailable")
            )

    initiation_routes: tuple[tuple[Literal["sign_up", "sign_in"], str], ...] = (
        ("sign_up", AUTHENTICATION_OPERATIONS[0][1]),
        ("sign_in", AUTHENTICATION_OPERATIONS[1][1]),
    )
    for intent, path in initiation_routes:
        router.add_api_route(
            path,
            initiation_handler(intent, path),
            methods=["POST"],
            response_model=None,
            name=intent,
        )
    router.add_api_route(
        CALLBACK_PATH,
        callback_handler,
        methods=["GET"],
        response_model=None,
        name="callback",
    )
    if password_candidate:
        from game_market_intel.api.bff_allowance_notice_http import (
            build_allowance_notice_router,
        )

        router.include_router(
            build_allowance_notice_router(
                expected_origin=expected_origin, borrow_runtime=borrow_runtime
            )
        )
    if administration_enabled:
        from game_market_intel.api.bff_administration_allowance import (
            build_administration_allowance_router,
        )
        from game_market_intel.api.bff_administration_http import (
            build_administration_identity_router,
        )
        from game_market_intel.api.bff_administration_incidents import (
            build_administration_incident_router,
        )

        router.include_router(
            build_administration_identity_router(
                expected_origin=expected_origin, borrow_runtime=borrow_runtime
            )
        )
        router.include_router(
            build_administration_allowance_router(
                expected_origin=expected_origin, borrow_runtime=borrow_runtime
            )
        )
        router.include_router(
            build_administration_incident_router(
                expected_origin=expected_origin, borrow_runtime=borrow_runtime
            )
        )
    return router
