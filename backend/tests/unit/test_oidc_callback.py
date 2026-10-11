from __future__ import annotations

import ast
import asyncio
import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, TypeAliasType, cast, get_args
from uuid import UUID

import httpx
import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.oidc_callback as callback_module
from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcCallbackHandoffMaterial,
    OidcCallbackOrchestrationService,
    OidcCallbackOutcome,
    OidcCallbackRequest,
    OidcCallbackResult,
    OidcProviderCallbackError,
    OidcProviderErrorCallbackRequest,
    OidcTransactionBoundIdentity,
    OidcTransactionCookieDisposition,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy,
    OidcValidatedIdTokenClaims,
)
from game_market_intel.authentication.oidc_provider import (
    OidcProtocolOutcome,
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
    OidcTokenExchangeResult,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
    _build_pkce_aad,
    _canonical_base64url_encode,
    _derive_handle_digest,
    _derive_nonce_digest,
    _derive_state_digest,
    _encode_transaction_cookie,
    _seal_pkce_verifier,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptConsumeResult,
    OidcAuthorizationAttemptFailureResult,
)

_OBSERVED_AT = datetime(2026, 9, 4, 4, 0, tzinfo=UTC)
_ATTEMPT_ID = UUID("10000000-0000-4000-8000-000000000001")
_CORRELATION_ID = UUID("20000000-0000-4000-8000-000000000002")
_CONSUME_EVENT_ID = UUID("30000000-0000-4000-8000-000000000003")
_FAILURE_EVENT_ID = UUID("40000000-0000-4000-8000-000000000004")
_ISSUER = "https://issuer.example"
_CLIENT_IDENTITY = "browser-client"
_RETURN_DESTINATION = "research_home"
_BUNDLE_ID = "bundle01"
_SEALING_KEY_ID = "seal01"
_RAW_HANDLE = b"h" * 32
_RAW_STATE = b"s" * 32
_RAW_NONCE = b"n" * 32
_RAW_VERIFIER = b"v" * 32
_HANDLE_KEY = b"1" * 32
_STATE_KEY = b"2" * 32
_NONCE_KEY = b"3" * 32
_SEALING_KEY = b"4" * 32
_AES_NONCE = b"5" * 12


class _ControlFlow(BaseException):
    pass


class _Tracker:
    def __init__(self) -> None:
        self.active_uows = 0
        self.uows: list[_UnitOfWork] = []
        self.exchange_requests: list[object] = []
        self.events: list[str] = []


class _Gateway:
    def __init__(
        self,
        tracker: _Tracker,
        *,
        consume_result: object,
        failure_result: object,
        consume_error: BaseException | None = None,
        failure_error: BaseException | None = None,
    ) -> None:
        self.tracker = tracker
        self.consume_result = consume_result
        self.failure_result = failure_result
        self.consume_error = consume_error
        self.failure_error = failure_error
        self.consume_calls: list[dict[str, object]] = []
        self.failure_calls: list[dict[str, object]] = []

    def consume_oidc_authorization_attempt(self, **kwargs: object) -> object:
        self.tracker.events.append("consume")
        self.consume_calls.append(kwargs)
        if self.consume_error is not None:
            raise self.consume_error
        return self.consume_result

    def record_oidc_authorization_attempt_failure(self, **kwargs: object) -> object:
        self.tracker.events.append("failure")
        self.failure_calls.append(kwargs)
        if self.failure_error is not None:
            raise self.failure_error
        return self.failure_result


class _UnitOfWork:
    def __init__(
        self,
        tracker: _Tracker,
        gateway: _Gateway,
        *,
        enter_error: BaseException | None = None,
        commit_error: BaseException | None = None,
        rollback_error: BaseException | None = None,
        close_error: BaseException | None = None,
    ) -> None:
        self.tracker = tracker
        self._gateway = gateway
        self.enter_error = enter_error
        self.commit_error = commit_error
        self.rollback_error = rollback_error
        self.close_error = close_error
        self.commits = 0
        self.rollbacks = 0
        self.closed = 0
        tracker.uows.append(self)

    @property
    def gateway(self) -> Any:
        self.tracker.events.append("gateway")
        return self._gateway

    def __enter__(self) -> _UnitOfWork:
        self.tracker.events.append("enter")
        if self.enter_error is not None:
            raise self.enter_error
        self.tracker.active_uows += 1
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object,
    ) -> Literal[False]:
        self.closed += 1
        self.tracker.active_uows -= 1
        self.tracker.events.append("close")
        if self.close_error is not None:
            raise self.close_error
        return False

    def commit(self) -> None:
        self.commits += 1
        self.tracker.events.append("commit")
        if self.commit_error is not None:
            raise self.commit_error

    def rollback(self) -> None:
        self.rollbacks += 1
        self.tracker.events.append("rollback")
        if self.rollback_error is not None:
            raise self.rollback_error


class _Factory:
    def __init__(self, units: list[_UnitOfWork]) -> None:
        self.units = units
        self.calls = 0

    def __call__(self) -> AuthPersistenceUnitOfWork:
        index = self.calls
        self.calls += 1
        return cast(AuthPersistenceUnitOfWork, self.units[index])


class _Clock:
    def __init__(self, values: list[datetime | BaseException]) -> None:
        self.values = values
        self.calls = 0

    def __call__(self) -> datetime:
        value = self.values[self.calls]
        self.calls += 1
        if isinstance(value, BaseException):
            raise value
        return value


class _UuidFactory:
    def __init__(self, values: list[UUID | object | BaseException]) -> None:
        self.values = values
        self.calls = 0

    def __call__(self) -> UUID:
        value = self.values[self.calls]
        self.calls += 1
        if isinstance(value, BaseException):
            raise value
        return cast(UUID, value)


def _transaction_keyring(
    *,
    retiring_at: datetime | None = None,
) -> OidcTransactionHmacKeyring:
    if retiring_at is None:
        return OidcTransactionHmacKeyring(
            active_bundle_key_id=_BUNDLE_ID,
            active_handle_key_bytes=_HANDLE_KEY,
            active_state_key_bytes=_STATE_KEY,
            active_nonce_key_bytes=_NONCE_KEY,
        )
    return OidcTransactionHmacKeyring(
        active_bundle_key_id="active01",
        active_handle_key_bytes=b"6" * 32,
        active_state_key_bytes=b"7" * 32,
        active_nonce_key_bytes=b"8" * 32,
        retiring_bundles=(
            (
                _BUNDLE_ID,
                _HANDLE_KEY,
                _STATE_KEY,
                _NONCE_KEY,
                retiring_at,
            ),
        ),
    )


def _pkce_keyring(
    *,
    retiring_at: datetime | None = None,
    include_expected_key: bool = True,
) -> OidcPkceSealingKeyring:
    if retiring_at is None and include_expected_key:
        return OidcPkceSealingKeyring(
            active_key_id=_SEALING_KEY_ID,
            active_key_bytes=_SEALING_KEY,
        )
    retiring_keys = (
        ((_SEALING_KEY_ID, _SEALING_KEY, retiring_at),)
        if retiring_at is not None and include_expected_key
        else ()
    )
    return OidcPkceSealingKeyring(
        active_key_id="active-seal",
        active_key_bytes=b"9" * 32,
        retiring_keys=retiring_keys,
    )


def _provider_adapter(*, full_protocol: bool = True) -> OidcProviderProtocolAdapter:
    configuration = OidcInitiationProviderConfiguration(
        provider_issuer=_ISSUER,
        client_identity=_CLIENT_IDENTITY,
        redirect_uri="https://app.example/callback",
        scope=("openid", "email"),
    )
    credential = (
        OidcTokenClientCredential(_CLIENT_IDENTITY, "synthetic-secret")
        if full_protocol
        else None
    )
    claim_policy = (
        OidcProviderClaimPolicy(validator=lambda _claims: True)
        if full_protocol
        else None
    )
    return OidcProviderProtocolAdapter(
        provider_configuration=configuration,
        endpoint_origin_policy=OidcEndpointOriginPolicy(
            frozenset({_ISSUER, "https://app.example"})
        ),
        wall_clock=lambda: _OBSERVED_AT,
        monotonic_clock=lambda: 0.0,
        transport=httpx.MockTransport(lambda _request: httpx.Response(503)),
        token_client_credential=credential,
        provider_claim_policy=claim_policy,
    )


def _sealed_verifier(
    *,
    key: bytes = _SEALING_KEY,
    sealing_key_id: str = _SEALING_KEY_ID,
) -> bytes:
    aad = _build_pkce_aad(
        authorization_attempt_id=_ATTEMPT_ID,
        provider_issuer=_ISSUER,
        client_identity=_CLIENT_IDENTITY,
        sealing_key_id=sealing_key_id,
    )
    return _seal_pkce_verifier(
        _RAW_VERIFIER,
        nonce=_AES_NONCE,
        key_bytes=key,
        aad=aad,
    )


def _consumed_result(**overrides: object) -> OidcAuthorizationAttemptConsumeResult:
    values: dict[str, object] = {
        "outcome": "consumed",
        "authorization_attempt_id": _ATTEMPT_ID,
        "provider_issuer": _ISSUER,
        "client_identity": _CLIENT_IDENTITY,
        "intent": "sign_in",
        "nonce_digest": _derive_nonce_digest(_NONCE_KEY, _RAW_NONCE),
        "sealed_pkce_verifier": _sealed_verifier(),
        "sealing_key_id": _SEALING_KEY_ID,
        "return_destination": _RETURN_DESTINATION,
        "created_at": _OBSERVED_AT - timedelta(minutes=1),
        "expires_at": _OBSERVED_AT + timedelta(minutes=7),
        "consumed_at": _OBSERVED_AT,
    }
    values.update(overrides)
    return OidcAuthorizationAttemptConsumeResult(**values)  # type: ignore[arg-type]


def _unavailable_result() -> OidcAuthorizationAttemptConsumeResult:
    return OidcAuthorizationAttemptConsumeResult(
        "unavailable",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )


def _claims(
    *,
    issuer: str = _ISSUER,
    subject: str = "provider-subject",
    email: str = "person@example.test",
    nonce: str | None = None,
    methods: tuple[str, ...] = (),
) -> OidcValidatedIdTokenClaims:
    return OidcValidatedIdTokenClaims(
        issuer,
        subject,
        email,
        nonce or _canonical_base64url_encode(_RAW_NONCE, decoded_length=32),
        authentication_methods=methods,
    )


def _code_request() -> OidcAuthorizationCodeCallbackRequest:
    return OidcAuthorizationCodeCallbackRequest(
        _encode_transaction_cookie(_BUNDLE_ID, _RAW_HANDLE),
        _canonical_base64url_encode(_RAW_STATE, decoded_length=32),
        "synthetic-code",
        _CORRELATION_ID,
    )


def _error_request(
    error: OidcProviderCallbackError,
) -> OidcProviderErrorCallbackRequest:
    return OidcProviderErrorCallbackRequest(
        _encode_transaction_cookie(_BUNDLE_ID, _RAW_HANDLE),
        _canonical_base64url_encode(_RAW_STATE, decoded_length=32),
        error,
        _CORRELATION_ID,
    )


def _complete(
    service: OidcCallbackOrchestrationService,
    request: OidcCallbackRequest,
) -> OidcCallbackResult:
    return asyncio.run(service.complete_callback(request))


def _failure_result(
    *,
    outcome: str = "failed",
    failed_at: datetime | None = _OBSERVED_AT + timedelta(seconds=1),
    replayed: bool = False,
) -> OidcAuthorizationAttemptFailureResult:
    return OidcAuthorizationAttemptFailureResult(
        cast(Any, outcome),
        failed_at,
        replayed,
    )


def _service(
    *,
    tracker: _Tracker,
    consume_result: object | None = None,
    failure_result: object | None = None,
    consume_error: BaseException | None = None,
    failure_error: BaseException | None = None,
    consume_commit_error: BaseException | None = None,
    consume_close_error: BaseException | None = None,
    failure_commit_error: BaseException | None = None,
    failure_close_error: BaseException | None = None,
    clock_values: list[datetime | BaseException] | None = None,
    uuid_values: list[UUID | object | BaseException] | None = None,
    transaction_keyring: OidcTransactionHmacKeyring | None = None,
    pkce_keyring: OidcPkceSealingKeyring | None = None,
    adapter: OidcProviderProtocolAdapter | None = None,
) -> tuple[OidcCallbackOrchestrationService, _Factory, _Clock, _UuidFactory]:
    consume_gateway = _Gateway(
        tracker,
        consume_result=consume_result or _consumed_result(),
        failure_result=object(),
        consume_error=consume_error,
    )
    failure_gateway = _Gateway(
        tracker,
        consume_result=object(),
        failure_result=failure_result or _failure_result(),
        failure_error=failure_error,
    )
    units = [
        _UnitOfWork(
            tracker,
            consume_gateway,
            commit_error=consume_commit_error,
            close_error=consume_close_error,
        ),
        _UnitOfWork(
            tracker,
            failure_gateway,
            commit_error=failure_commit_error,
            close_error=failure_close_error,
        ),
    ]
    factory = _Factory(units)
    clock = _Clock(clock_values or [_OBSERVED_AT, _OBSERVED_AT + timedelta(seconds=1)])
    uuid_factory = _UuidFactory(uuid_values or [_CONSUME_EVENT_ID, _FAILURE_EVENT_ID])
    service = OidcCallbackOrchestrationService(
        transaction_hmac_keyring=transaction_keyring or _transaction_keyring(),
        pkce_sealing_keyring=pkce_keyring or _pkce_keyring(),
        auth_uow_factory=factory,
        provider_adapter=adapter or _provider_adapter(),
        wall_clock=clock,
        uuid_factory=uuid_factory,
    )
    return service, factory, clock, uuid_factory


def test_exact_enum_and_record_surface() -> None:
    assert not issubclass(OidcProviderCallbackError, str)
    assert [(value.name, value.value) for value in OidcProviderCallbackError] == [
        ("ACCESS_DENIED", "access_denied"),
        ("INTERACTION_REQUIRED", "interaction_required"),
        ("LOGIN_REQUIRED", "login_required"),
        ("TEMPORARILY_UNAVAILABLE", "temporarily_unavailable"),
        ("SERVER_ERROR", "server_error"),
        ("OTHER_PROVIDER_REJECTION", "other_provider_rejection"),
    ]
    assert not issubclass(OidcCallbackOutcome, str)
    assert [(value.name, value.value) for value in OidcCallbackOutcome] == [
        ("HANDOFF_READY", "handoff_ready"),
        ("RESTART_REQUIRED", "restart_required"),
        ("SERVICE_UNAVAILABLE", "service_unavailable"),
    ]
    assert [
        (value.name, value.value) for value in OidcTransactionCookieDisposition
    ] == [("CLEAR_COOKIE", "clear_cookie")]
    assert [field.name for field in fields(OidcAuthorizationCodeCallbackRequest)] == [
        "transaction_cookie_value",
        "state",
        "authorization_code",
        "correlation_id",
    ]
    assert [field.name for field in fields(OidcProviderErrorCallbackRequest)] == [
        "transaction_cookie_value",
        "state",
        "provider_error",
        "correlation_id",
    ]
    assert [field.name for field in fields(OidcTransactionBoundIdentity)] == [
        "issuer",
        "subject",
        "raw_verified_email",
        "auth_time",
        "issued_at",
        "authentication_methods",
    ]
    assert [field.name for field in fields(OidcCallbackHandoffMaterial)] == [
        "authorization_attempt_id",
        "intent",
        "identity",
        "return_destination",
        "correlation_id",
    ]
    assert [field.name for field in fields(OidcCallbackResult)] == [
        "outcome",
        "transaction_cookie_disposition",
        "handoff_material",
    ]
    assert type(OidcCallbackRequest) is TypeAliasType
    assert get_args(OidcCallbackRequest.__value__) == (
        OidcAuthorizationCodeCallbackRequest,
        OidcProviderErrorCallbackRequest,
    )


def test_records_are_frozen_slotted_redacted_and_nonserializing() -> None:
    request = _code_request()
    error_request = _error_request(OidcProviderCallbackError.ACCESS_DENIED)
    identity = OidcTransactionBoundIdentity(
        _ISSUER,
        "provider-subject",
        "person@example.test",
    )
    handoff = OidcCallbackHandoffMaterial(
        _ATTEMPT_ID,
        "sign_in",
        identity,
        _RETURN_DESTINATION,
        _CORRELATION_ID,
    )
    result = OidcCallbackResult(
        OidcCallbackOutcome.HANDOFF_READY,
        OidcTransactionCookieDisposition.CLEAR_COOKIE,
        handoff,
    )
    values = (
        request,
        error_request,
        identity,
        handoff,
        result,
    )
    assert [repr(value) for value in values] == [
        "<OidcAuthorizationCodeCallbackRequest redacted>",
        "<OidcProviderErrorCallbackRequest redacted>",
        "<OidcTransactionBoundIdentity redacted>",
        "<OidcCallbackHandoffMaterial redacted>",
        "<OidcCallbackResult redacted>",
    ]
    for value in values:
        assert not hasattr(value, "__dict__")
        assert not hasattr(value, "as_dict")
        assert not hasattr(value, "model_dump")
        with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
            setattr(value, "new_member", object())


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (
            lambda: OidcAuthorizationCodeCallbackRequest(
                "x" * 55,
                "s" * 43,
                "synthetic-code",
                _CORRELATION_ID,
            ),
            "invalid OIDC callback input",
        ),
        (
            lambda: OidcProviderErrorCallbackRequest(
                _encode_transaction_cookie(_BUNDLE_ID, _RAW_HANDLE),
                "=" * 43,
                OidcProviderCallbackError.LOGIN_REQUIRED,
                _CORRELATION_ID,
            ),
            "invalid OIDC callback input",
        ),
        (
            lambda: OidcAuthorizationCodeCallbackRequest(
                _encode_transaction_cookie(_BUNDLE_ID, _RAW_HANDLE),
                _canonical_base64url_encode(_RAW_STATE, decoded_length=32),
                "contains space",
                _CORRELATION_ID,
            ),
            "invalid OIDC callback input",
        ),
        (
            lambda: OidcTransactionBoundIdentity("", "subject", "a@example.test"),
            "invalid OIDC callback result",
        ),
        (
            lambda: OidcCallbackHandoffMaterial(
                _ATTEMPT_ID,
                cast(Any, "operator_step_up"),
                OidcTransactionBoundIdentity(
                    _ISSUER,
                    "subject",
                    "a@example.test",
                ),
                "https://app.example",
                _CORRELATION_ID,
            ),
            "invalid OIDC callback result",
        ),
        (
            lambda: OidcCallbackResult(
                OidcCallbackOutcome.HANDOFF_READY,
                OidcTransactionCookieDisposition.CLEAR_COOKIE,
                None,
            ),
            "invalid OIDC callback result",
        ),
        (
            lambda: OidcCallbackResult(
                OidcCallbackOutcome.RESTART_REQUIRED,
                OidcTransactionCookieDisposition.CLEAR_COOKIE,
                cast(Any, object()),
            ),
            "invalid OIDC callback result",
        ),
    ],
)
def test_invalid_records_are_value_free(
    record: Callable[[], object],
    expected: str,
) -> None:
    with pytest.raises(ValueError) as error:
        record()
    assert str(error.value) == expected


def test_constructor_requires_full_exact_dependencies_and_has_no_hidden_work() -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(tracker=tracker)
    assert repr(service) == "OidcCallbackOrchestrationService()"
    assert factory.calls == 0
    assert clock.calls == 0
    assert uuid_factory.calls == 0
    assert tracker.events == []
    assert service._provider_issuer == _ISSUER
    assert service._client_identity == _CLIENT_IDENTITY

    with pytest.raises(ValueError, match="^invalid OIDC callback dependency$"):
        OidcCallbackOrchestrationService(
            transaction_hmac_keyring=_transaction_keyring(),
            pkce_sealing_keyring=_pkce_keyring(),
            auth_uow_factory=cast(Any, object()),
            provider_adapter=_provider_adapter(),
            wall_clock=lambda: _OBSERVED_AT,
            uuid_factory=lambda: _CONSUME_EVENT_ID,
        )
    with pytest.raises(ValueError, match="^invalid OIDC callback dependency$"):
        OidcCallbackOrchestrationService(
            transaction_hmac_keyring=_transaction_keyring(),
            pkce_sealing_keyring=_pkce_keyring(),
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            provider_adapter=_provider_adapter(full_protocol=False),
            wall_clock=lambda: _OBSERVED_AT,
            uuid_factory=lambda: _CONSUME_EVENT_ID,
        )


def test_constructor_rejects_closed_and_async_dependencies() -> None:
    adapter = _provider_adapter()
    asyncio.run(adapter.aclose())
    with pytest.raises(ValueError, match="^invalid OIDC callback dependency$"):
        OidcCallbackOrchestrationService(
            transaction_hmac_keyring=_transaction_keyring(),
            pkce_sealing_keyring=_pkce_keyring(),
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            provider_adapter=adapter,
            wall_clock=lambda: _OBSERVED_AT,
            uuid_factory=lambda: _CONSUME_EVENT_ID,
        )

    async def forbidden() -> Any:
        return None

    for name in ("auth_uow_factory", "wall_clock", "uuid_factory"):
        dependencies: dict[str, object] = {
            "transaction_hmac_keyring": _transaction_keyring(),
            "pkce_sealing_keyring": _pkce_keyring(),
            "auth_uow_factory": lambda: cast(AuthPersistenceUnitOfWork, object()),
            "provider_adapter": _provider_adapter(),
            "wall_clock": lambda: _OBSERVED_AT,
            "uuid_factory": lambda: _CONSUME_EVENT_ID,
        }
        dependencies[name] = forbidden
        with pytest.raises(ValueError, match="^invalid OIDC callback dependency$"):
            OidcCallbackOrchestrationService(**dependencies)  # type: ignore[arg-type]


def test_method_entry_revalidates_before_hidden_work() -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(tracker=tracker)
    with pytest.raises(ValueError, match="^invalid OIDC callback input$"):
        _complete(service, cast(Any, object()))

    class _Subclass(OidcAuthorizationCodeCallbackRequest):
        pass

    original = _code_request()
    subclass = _Subclass(
        original.transaction_cookie_value,
        original.state,
        original.authorization_code,
        original.correlation_id,
    )
    with pytest.raises(ValueError, match="^invalid OIDC callback input$"):
        _complete(service, cast(Any, subclass))

    tampered = _code_request()
    object.__setattr__(tampered, "state", "=" * 43)
    with pytest.raises(ValueError, match="^invalid OIDC callback input$"):
        _complete(service, tampered)
    assert factory.calls == 0
    assert clock.calls == 0
    assert uuid_factory.calls == 0
    assert tracker.events == []


@pytest.mark.parametrize("methods", [(), ("pwd",), ("pwd", "mfa")])
def test_success_has_exact_order_arguments_handoff_and_call_counts(
    monkeypatch: pytest.MonkeyPatch,
    methods: tuple[str, ...],
) -> None:
    tracker = _Tracker()

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        assert tracker.active_uows == 0
        tracker.events.append("exchange")
        tracker.exchange_requests.append(request)
        return OidcTokenExchangeResult(
            OidcProtocolOutcome.AVAILABLE, _claims(methods=methods)
        )

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, clock, uuid_factory = _service(tracker=tracker)
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.HANDOFF_READY
    assert (
        result.transaction_cookie_disposition
        is OidcTransactionCookieDisposition.CLEAR_COOKIE
    )
    assert type(result.handoff_material) is OidcCallbackHandoffMaterial
    handoff = result.handoff_material
    assert handoff.authorization_attempt_id == _ATTEMPT_ID
    assert handoff.intent == "sign_in"
    assert handoff.return_destination == _RETURN_DESTINATION
    assert handoff.correlation_id == _CORRELATION_ID
    assert type(handoff.identity) is OidcTransactionBoundIdentity
    assert handoff.identity.issuer == _ISSUER
    assert handoff.identity.subject == "provider-subject"
    assert handoff.identity.raw_verified_email == "person@example.test"
    assert handoff.identity.authentication_methods == methods
    assert not hasattr(handoff, "client_identity")
    assert not hasattr(handoff, "nonce")
    assert factory.calls == 1
    assert clock.calls == 1
    assert uuid_factory.calls == 1
    consume_uow = tracker.uows[0]
    assert consume_uow.commits == 1
    assert consume_uow.rollbacks == 0
    assert consume_uow.closed == 1
    consume_call = consume_uow._gateway.consume_calls[0]
    assert consume_call == {
        "handle_digest": _derive_handle_digest(_HANDLE_KEY, _RAW_HANDLE),
        "state_digest": _derive_state_digest(_STATE_KEY, _RAW_STATE),
        "observed_at": _OBSERVED_AT,
        "audit_event_id": _CONSUME_EVENT_ID,
        "correlation_id": _CORRELATION_ID,
    }
    assert len(tracker.exchange_requests) == 1
    exchange_request = tracker.exchange_requests[0]
    assert exchange_request.authorization_code == "synthetic-code"  # type: ignore[attr-defined]
    assert len(exchange_request.pkce_verifier) == 43  # type: ignore[attr-defined]
    assert tracker.events == [
        "enter",
        "gateway",
        "consume",
        "commit",
        "close",
        "exchange",
    ]


def test_unavailable_commits_without_rollback_or_post_consume_work() -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(
        tracker=tracker,
        consume_result=_unavailable_result(),
    )
    result = _complete(service, _code_request())
    assert result == OidcCallbackResult(
        OidcCallbackOutcome.RESTART_REQUIRED,
        OidcTransactionCookieDisposition.CLEAR_COOKIE,
        None,
    )
    assert factory.calls == 1
    assert clock.calls == 1
    assert uuid_factory.calls == 1
    assert tracker.uows[0].commits == 1
    assert tracker.uows[0].rollbacks == 0
    assert tracker.events == ["enter", "gateway", "consume", "commit", "close"]


def test_unavailable_with_private_projection_rolls_back() -> None:
    value = _unavailable_result()
    object.__setattr__(value, "authorization_attempt_id", _ATTEMPT_ID)
    tracker = _Tracker()
    service, factory, _clock, _uuid = _service(
        tracker=tracker,
        consume_result=value,
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 1
    assert tracker.uows[0].commits == 0
    assert tracker.uows[0].rollbacks == 1


@pytest.mark.parametrize(
    ("field_name", "bad_value"),
    [
        ("outcome", 1),
        ("authorization_attempt_id", "not-a-uuid"),
        ("provider_issuer", "https://other.example"),
        ("client_identity", "other-client"),
        ("intent", "operator_step_up"),
        ("nonce_digest", b"x" * 31),
        ("sealed_pkce_verifier", b"\x02" + b"x" * 60),
        ("sealing_key_id", "bad key"),
        ("return_destination", "https://app.example"),
        ("created_at", datetime(2026, 9, 4, 3, 59)),
        ("expires_at", _OBSERVED_AT + timedelta(minutes=8)),
        ("consumed_at", _OBSERVED_AT - timedelta(seconds=1)),
    ],
)
def test_malformed_consumed_projection_rolls_back_before_post_consume_work(
    field_name: str,
    bad_value: object,
) -> None:
    value = _consumed_result()
    object.__setattr__(value, field_name, bad_value)
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(
        tracker=tracker,
        consume_result=value,
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 1
    assert clock.calls == 1
    assert uuid_factory.calls == 1
    assert tracker.uows[0].commits == 0
    assert tracker.uows[0].rollbacks == 1
    assert "exchange" not in tracker.events


@pytest.mark.parametrize("fault", ["consume", "commit", "close"])
def test_consume_transaction_faults_never_start_post_consume_work(
    fault: str,
) -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(
        tracker=tracker,
        consume_error=RuntimeError("bounded") if fault == "consume" else None,
        consume_commit_error=(RuntimeError("bounded") if fault == "commit" else None),
        consume_close_error=RuntimeError("bounded") if fault == "close" else None,
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 1
    assert clock.calls == 1
    assert uuid_factory.calls == 1
    assert "exchange" not in tracker.events
    unit = tracker.uows[0]
    assert unit.commits == (0 if fault == "consume" else 1)
    assert unit.rollbacks == (1 if fault == "consume" else 0)


@pytest.mark.parametrize(
    ("provider_error", "category"),
    [
        (OidcProviderCallbackError.ACCESS_DENIED, "provider_rejected"),
        (OidcProviderCallbackError.INTERACTION_REQUIRED, "provider_rejected"),
        (OidcProviderCallbackError.LOGIN_REQUIRED, "provider_rejected"),
        (OidcProviderCallbackError.OTHER_PROVIDER_REJECTION, "provider_rejected"),
        (OidcProviderCallbackError.TEMPORARILY_UNAVAILABLE, "provider_unavailable"),
        (OidcProviderCallbackError.SERVER_ERROR, "provider_unavailable"),
    ],
)
def test_provider_error_mapping_uses_one_second_uow_and_zero_exchange(
    provider_error: OidcProviderCallbackError,
    category: str,
) -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(tracker=tracker)
    result = _complete(service, _error_request(provider_error))
    assert result.outcome is (
        OidcCallbackOutcome.SERVICE_UNAVAILABLE
        if category == "provider_unavailable"
        else OidcCallbackOutcome.RESTART_REQUIRED
    )
    assert factory.calls == 2
    assert clock.calls == 2
    assert uuid_factory.calls == 2
    assert "exchange" not in tracker.events
    failure_uow = tracker.uows[1]
    assert failure_uow.commits == 1
    assert failure_uow.rollbacks == 0
    assert failure_uow._gateway.failure_calls == [
        {
            "authorization_attempt_id": _ATTEMPT_ID,
            "failure_category": category,
            "observed_at": _OBSERVED_AT + timedelta(seconds=1),
            "audit_event_id": _FAILURE_EVENT_ID,
            "correlation_id": _CORRELATION_ID,
        }
    ]


@pytest.mark.parametrize(
    "pkce_keyring",
    [
        _pkce_keyring(include_expected_key=False),
        _pkce_keyring(retiring_at=_OBSERVED_AT - timedelta(minutes=10)),
    ],
)
def test_missing_or_ineligible_pkce_key_records_sealed_failure(
    pkce_keyring: OidcPkceSealingKeyring,
) -> None:
    tracker = _Tracker()
    service, factory, _clock, _uuid = _service(
        tracker=tracker,
        pkce_keyring=pkce_keyring,
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == (
        "sealed_verifier_unavailable"
    )
    assert "exchange" not in tracker.events


def test_eligible_retiring_transaction_and_pkce_keys_succeed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = _Tracker()

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        tracker.events.append("exchange")
        return OidcTokenExchangeResult(OidcProtocolOutcome.AVAILABLE, _claims())

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(
        tracker=tracker,
        transaction_keyring=_transaction_keyring(
            retiring_at=_OBSERVED_AT - timedelta(minutes=9)
        ),
        pkce_keyring=_pkce_keyring(retiring_at=_OBSERVED_AT - timedelta(minutes=9)),
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.HANDOFF_READY
    assert factory.calls == 1
    assert tracker.events.count("exchange") == 1


def test_unseal_authentication_failure_records_sealed_failure() -> None:
    tracker = _Tracker()
    consumed = _consumed_result(sealed_pkce_verifier=_sealed_verifier(key=b"z" * 32))
    service, factory, _clock, _uuid = _service(
        tracker=tracker,
        consume_result=consumed,
    )
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == (
        "sealed_verifier_unavailable"
    )


@pytest.mark.parametrize(
    ("outcome", "category"),
    [
        (OidcProtocolOutcome.PROVIDER_UNAVAILABLE, "provider_unavailable"),
        (OidcProtocolOutcome.PROVIDER_REJECTED, "provider_rejected"),
        (OidcProtocolOutcome.TOKEN_VALIDATION_FAILED, "token_validation_failed"),
        (OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE, "provider_unavailable"),
    ],
)
def test_runtime_two_outcome_matrix_and_f1(
    monkeypatch: pytest.MonkeyPatch,
    outcome: OidcProtocolOutcome,
    category: str,
) -> None:
    tracker = _Tracker()

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        assert tracker.active_uows == 0
        tracker.events.append("exchange")
        return OidcTokenExchangeResult(outcome, None)

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(tracker=tracker)
    result = _complete(service, _code_request())
    assert result.outcome is (
        OidcCallbackOutcome.SERVICE_UNAVAILABLE
        if category == "provider_unavailable"
        else OidcCallbackOutcome.RESTART_REQUIRED
    )
    assert tracker.events.count("exchange") == 1
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == category


def test_malformed_or_contradictory_exchange_result_is_provider_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = _Tracker()
    malformed = OidcTokenExchangeResult(OidcProtocolOutcome.PROVIDER_REJECTED, None)
    object.__setattr__(malformed, "validated_claims", _claims())

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        return malformed

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(tracker=tracker)
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == (
        "provider_unavailable"
    )


def test_provider_exception_is_safe_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = _Tracker()
    calls = 0

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        nonlocal calls
        calls += 1
        raise RuntimeError("bounded")

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(tracker=tracker)
    result = _complete(service, _code_request())
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert calls == 1
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == (
        "provider_unavailable"
    )


def test_provider_control_flow_propagates_without_failure_uow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracker = _Tracker()

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        raise _ControlFlow()

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(tracker=tracker)
    with pytest.raises(_ControlFlow):
        _complete(service, _code_request())
    assert factory.calls == 1


@pytest.mark.parametrize(
    ("field_name", "bad_value"),
    [
        ("issuer", "https://other.example"),
        ("subject", "bad\nsubject"),
        ("verified_email", "not-an-email"),
        ("authentication_methods", ["mfa"]),
        ("nonce", _canonical_base64url_encode(b"x" * 32, decoded_length=32)),
    ],
)
def test_claim_revalidation_or_nonce_mismatch_records_token_failure(
    monkeypatch: pytest.MonkeyPatch,
    field_name: str,
    bad_value: object,
) -> None:
    tracker = _Tracker()
    claims = _claims()
    object.__setattr__(claims, field_name, bad_value)

    async def exchange(
        _self: OidcProviderProtocolAdapter,
        request: object,
    ) -> OidcTokenExchangeResult:
        return OidcTokenExchangeResult(OidcProtocolOutcome.AVAILABLE, claims)

    monkeypatch.setattr(
        OidcProviderProtocolAdapter,
        "exchange_authorization_code",
        exchange,
    )
    service, factory, _clock, _uuid = _service(tracker=tracker)
    result = _complete(service, _code_request())
    malformed = field_name in {"subject", "verified_email", "authentication_methods"}
    assert result.outcome is (
        OidcCallbackOutcome.SERVICE_UNAVAILABLE
        if malformed
        else OidcCallbackOutcome.RESTART_REQUIRED
    )
    assert factory.calls == 2
    assert tracker.uows[1]._gateway.failure_calls[0]["failure_category"] == (
        "provider_unavailable" if malformed else "token_validation_failed"
    )


@pytest.mark.parametrize(
    ("failure_result", "commits", "rollbacks"),
    [
        (_failure_result(replayed=False), 1, 0),
        (_failure_result(replayed=True), 1, 0),
        (
            _failure_result(
                outcome="unavailable",
                failed_at=None,
                replayed=False,
            ),
            0,
            1,
        ),
        (object(), 0, 1),
    ],
)
def test_failure_result_transaction_matrix(
    failure_result: object,
    commits: int,
    rollbacks: int,
) -> None:
    tracker = _Tracker()
    service, factory, _clock, _uuid = _service(
        tracker=tracker,
        failure_result=failure_result,
    )
    result = _complete(service, _error_request(OidcProviderCallbackError.ACCESS_DENIED))
    assert result.outcome is OidcCallbackOutcome.RESTART_REQUIRED
    assert factory.calls == 2
    assert tracker.uows[1].commits == commits
    assert tracker.uows[1].rollbacks == rollbacks


@pytest.mark.parametrize("fault", ["clock", "uuid", "record", "commit", "close"])
def test_failure_record_faults_never_change_restart_or_retry(fault: str) -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(
        tracker=tracker,
        failure_error=RuntimeError("bounded") if fault == "record" else None,
        failure_commit_error=RuntimeError("bounded") if fault == "commit" else None,
        failure_close_error=RuntimeError("bounded") if fault == "close" else None,
        clock_values=[
            _OBSERVED_AT,
            (
                _OBSERVED_AT - timedelta(seconds=1)
                if fault == "clock"
                else _OBSERVED_AT + timedelta(seconds=1)
            ),
        ],
        uuid_values=[
            _CONSUME_EVENT_ID,
            object() if fault == "uuid" else _FAILURE_EVENT_ID,
        ],
    )
    result = _complete(service, _error_request(OidcProviderCallbackError.SERVER_ERROR))
    assert result.outcome is OidcCallbackOutcome.SERVICE_UNAVAILABLE
    assert factory.calls == (1 if fault in {"clock", "uuid"} else 2)
    assert clock.calls == 2
    assert uuid_factory.calls == (1 if fault == "clock" else 2)
    if factory.calls == 2:
        assert len(tracker.uows[1]._gateway.failure_calls) == 1


def test_preprovider_control_flow_propagates() -> None:
    tracker = _Tracker()
    service, factory, clock, uuid_factory = _service(
        tracker=tracker,
        clock_values=[_ControlFlow()],
    )
    with pytest.raises(_ControlFlow):
        _complete(service, _code_request())
    assert factory.calls == 0
    assert clock.calls == 1
    assert uuid_factory.calls == 0


def test_static_privacy_async_and_package_boundaries() -> None:
    source_path = Path(callback_module.__file__)
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    class_names = [node.name for node in tree.body if isinstance(node, ast.ClassDef)]
    assert [name for name in class_names if not name.startswith("_")] == [
        "OidcProviderCallbackError",
        "OidcCallbackOutcome",
        "OidcTransactionCookieDisposition",
        "OidcAuthorizationCodeCallbackRequest",
        "OidcProviderErrorCallbackRequest",
        "OidcTransactionBoundIdentity",
        "OidcCallbackHandoffMaterial",
        "OidcCallbackResult",
        "OidcCallbackSyncExecutor",
        "OidcCallbackOrchestrationService",
    ]
    await_nodes = [node for node in ast.walk(tree) if isinstance(node, ast.Await)]
    assert len(await_nodes) == 9
    awaited_names = []
    for node in await_nodes:
        awaited = node.value
        assert isinstance(awaited, ast.Call)
        assert isinstance(awaited.func, ast.Attribute)
        awaited_names.append(awaited.func.attr)
    assert sorted(awaited_names) == (
        ["_terminal_failure"] * 6 + ["exchange_authorization_code"] + ["run"] * 2
    )
    assert "OidcCallbackSyncExecutor" not in authentication.__all__
    imported_roots = {
        node.module.split(".")[0]
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }
    assert not imported_roots.intersection(
        {"fastapi", "starlette", "sqlalchemy", "alembic", "httpx", "os", "socket"}
    )
    assert not any(
        isinstance(node, ast.Import)
        and any(
            alias.name.split(".")[0]
            in {
                "fastapi",
                "starlette",
                "sqlalchemy",
                "alembic",
                "httpx",
                "os",
                "socket",
                "logging",
            }
            for alias in node.names
        )
        for node in tree.body
    )
    assert ".client_secret" not in source
    assert "except BaseException" not in source
    for name in (
        "OidcProviderCallbackError",
        "OidcAuthorizationCodeCallbackRequest",
        "OidcProviderErrorCallbackRequest",
        "OidcCallbackRequest",
        "OidcCallbackOutcome",
        "OidcTransactionCookieDisposition",
        "OidcTransactionBoundIdentity",
        "OidcCallbackHandoffMaterial",
        "OidcCallbackResult",
        "OidcCallbackOrchestrationService",
    ):
        assert name not in authentication.__all__
    assert len(authentication.__all__) == 28
    assert not inspect.iscoroutinefunction(
        OidcCallbackOrchestrationService._record_terminal_failure
    )
