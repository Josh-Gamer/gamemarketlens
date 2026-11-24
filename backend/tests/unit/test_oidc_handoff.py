from __future__ import annotations

import ast
import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType, TracebackType
from typing import Any, Literal, cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.auth_mutation_security as mutation_security
import game_market_intel.authentication.oidc_handoff as handoff
import game_market_intel.authentication.session_security as session_security
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
    normalize_verified_email,
)
from game_market_intel.authentication.oidc_callback import (
    OidcCallbackHandoffMaterial,
    OidcTransactionBoundIdentity,
)
from game_market_intel.authentication.oidc_handoff import (
    ApplicationSessionCredentialIntent,
    OidcAuthenticationHandoffOutcome,
    OidcAuthenticationHandoffRequest,
    OidcAuthenticationHandoffResult,
    OidcAuthenticationHandoffService,
)
from game_market_intel.authentication.research_session_policy import V4
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    ExistingBindingSignInSessionRequest,
    ExistingBindingSignInSessionResult,
    VerifiedSelfRegistrationActivationRequest,
    VerifiedSelfRegistrationActivationResult,
)
from game_market_intel.storage.pre_auth import (
    PreAuthExternalIdentityProjection,
    PreAuthPersistenceUnitOfWork,
    PreAuthResolver,
)

NOW = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
ATTEMPT_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
CORRELATION_ID = UUID("11111111-2222-3333-4444-555555555555")
EXTERNAL_IDENTITY_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
USER_ID = UUID("12345678-1234-5678-1234-567812345678")
ISSUER = "https://oidc.example.test/tenant"
SUBJECT = "synthetic-subject"
RAW_EMAIL = "Synthetic.User@EXAMPLE.TEST"
RETURN_DESTINATION = "research_home"
SESSION_RAW = b"t" * 32
SESSION_KEY = b"s" * 32
MUTATION_KEY = b"m" * 32
DEPENDENCY_ERROR = "OIDC authentication handoff dependency is invalid."
INPUT_ERROR = "OIDC authentication handoff input is invalid."
RESULT_ERROR = "OIDC authentication handoff result is invalid."


class _FatalSignal(BaseException):
    pass


class _StringSubclass(str):
    pass


class _DatetimeSubclass(datetime):
    pass


def _identity() -> OidcTransactionBoundIdentity:
    return OidcTransactionBoundIdentity(ISSUER, SUBJECT, RAW_EMAIL)


def _callback(
    intent: Literal["sign_in", "sign_up"] = "sign_up",
) -> OidcCallbackHandoffMaterial:
    return OidcCallbackHandoffMaterial(
        ATTEMPT_ID,
        intent,
        _identity(),
        RETURN_DESTINATION,
        CORRELATION_ID,
    )


def _request(
    intent: Literal["sign_in", "sign_up"] = "sign_up",
) -> OidcAuthenticationHandoffRequest:
    return OidcAuthenticationHandoffRequest(
        _callback(intent),
        SafeBrowserClientMetadata("chrome", "windows"),
    )


def _projection(
    *,
    role: Literal["user", "operator_admin"] = "user",
    status: Literal["active", "disabled", "deletion_pending", "deleted"] = "active",
) -> PreAuthExternalIdentityProjection:
    return PreAuthExternalIdentityProjection(
        EXTERNAL_IDENTITY_ID,
        USER_ID,
        role,
        status,
        NOW - timedelta(days=1),
        NOW - timedelta(hours=1) if status == "deleted" else None,
    )


def _codec(
    ledger: list[str] | None = None,
    *,
    raw: bytes = SESSION_RAW,
) -> ApplicationSessionTokenCodec:
    def entropy() -> bytes:
        if ledger is not None:
            ledger.append("token")
        return raw

    return ApplicationSessionTokenCodec(
        SessionHmacKeyring(
            active_key_id="session_1",
            active_key_bytes=SESSION_KEY,
        ),
        entropy=entropy,
    )


def _mutation_keyring() -> AuthMutationHmacKeyring:
    return AuthMutationHmacKeyring(
        current_key_id="mutation_1",
        current_key_bytes=MUTATION_KEY,
        current_effective_from=NOW - timedelta(days=1),
    )


class _Resolver:
    def __init__(
        self,
        ledger: list[str],
        result: object,
        error: Exception | BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._result = result
        self._error = error
        self.calls: list[tuple[str, str]] = []

    def resolve_external_identity(
        self,
        issuer: str,
        subject: str,
    ) -> PreAuthExternalIdentityProjection | None:
        self._ledger.append("resolve")
        self.calls.append((issuer, subject))
        if self._error is not None:
            raise self._error
        return cast(PreAuthExternalIdentityProjection | None, self._result)

    def resolve_application_session(self, session_token_hash: bytes) -> None:
        raise AssertionError("session resolution must not run")


class _PreAuthUnitOfWork:
    def __init__(
        self,
        ledger: list[str],
        resolver: _Resolver,
        *,
        entry_error: Exception | BaseException | None = None,
        close_error: Exception | BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._resolver = resolver
        self._entry_error = entry_error
        self._close_error = close_error
        self.resolver_accesses = 0

    @property
    def resolver(self) -> PreAuthResolver:
        self._ledger.append("resolver")
        self.resolver_accesses += 1
        return cast(PreAuthResolver, self._resolver)

    def __enter__(self) -> _PreAuthUnitOfWork:
        self._ledger.append("pre_enter")
        if self._entry_error is not None:
            raise self._entry_error
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._ledger.append("pre_exit")
        if self._close_error is not None:
            raise self._close_error
        return False


class _Gateway:
    def __init__(
        self,
        ledger: list[str],
        result_factory: Callable[[object], object],
        error: Exception | BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._result_factory = result_factory
        self._error = error
        self.activation_requests: list[VerifiedSelfRegistrationActivationRequest] = []
        self.sign_in_requests: list[ExistingBindingSignInSessionRequest] = []

    def activate_verified_self_registered_account(
        self,
        request: VerifiedSelfRegistrationActivationRequest,
    ) -> VerifiedSelfRegistrationActivationResult:
        self._ledger.append("activate")
        self.activation_requests.append(request)
        if self._error is not None:
            raise self._error
        return cast(
            VerifiedSelfRegistrationActivationResult,
            self._result_factory(request),
        )

    def sign_in_existing_binding_and_issue_application_session(
        self,
        request: ExistingBindingSignInSessionRequest,
    ) -> ExistingBindingSignInSessionResult:
        self._ledger.append("sign_in")
        self.sign_in_requests.append(request)
        if self._error is not None:
            raise self._error
        return cast(ExistingBindingSignInSessionResult, self._result_factory(request))


class _AuthUnitOfWork:
    def __init__(
        self,
        ledger: list[str],
        gateway: _Gateway,
        *,
        entry_error: Exception | BaseException | None = None,
        commit_error: Exception | BaseException | None = None,
        rollback_error: Exception | BaseException | None = None,
        close_error: Exception | BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._gateway = gateway
        self._entry_error = entry_error
        self._commit_error = commit_error
        self._rollback_error = rollback_error
        self._close_error = close_error
        self.gateway_accesses = 0
        self.commits = 0
        self.rollbacks = 0
        self.implicit_rollbacks = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self._ledger.append("gateway")
        self.gateway_accesses += 1
        return cast(AuthPersistenceGateway, self._gateway)

    def __enter__(self) -> _AuthUnitOfWork:
        self._ledger.append("auth_enter")
        if self._entry_error is not None:
            raise self._entry_error
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self._ledger.append("auth_exit")
        if exc_type is not None and self.commits == 0 and self.rollbacks == 0:
            self.implicit_rollbacks += 1
        if self._close_error is not None:
            raise self._close_error
        return False

    def commit(self) -> None:
        self._ledger.append("commit")
        self.commits += 1
        if self._commit_error is not None:
            raise self._commit_error

    def rollback(self) -> None:
        self._ledger.append("rollback")
        self.rollbacks += 1
        if self._rollback_error is not None:
            raise self._rollback_error


def _activation_result(
    request: VerifiedSelfRegistrationActivationRequest,
    *,
    replayed: bool = False,
) -> VerifiedSelfRegistrationActivationResult:
    return VerifiedSelfRegistrationActivationResult(
        "activated",
        request.authorization_attempt_id,
        request.user_id,
        request.external_identity_id,
        request.session_id,
        request.observed_at,
        request.observed_at,
        request.observed_at + timedelta(hours=12),
        request.observed_at + timedelta(days=30),
        replayed,
    )


def _activation_unavailable(
    replayed: bool = False,
) -> VerifiedSelfRegistrationActivationResult:
    return VerifiedSelfRegistrationActivationResult(
        "unavailable",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        replayed,
    )


def _sign_in_result(
    request: ExistingBindingSignInSessionRequest,
    *,
    replayed: bool = False,
) -> ExistingBindingSignInSessionResult:
    return ExistingBindingSignInSessionResult(
        "issued",
        request.authorization_attempt_id,
        request.expected_user_id,
        request.expected_external_identity_id,
        request.session_id,
        request.observed_at,
        request.observed_at,
        request.observed_at + timedelta(hours=12),
        request.observed_at + timedelta(days=30),
        replayed,
    )


def _sign_in_unavailable(replayed: bool = False) -> ExistingBindingSignInSessionResult:
    return ExistingBindingSignInSessionResult(
        "unavailable",
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        replayed,
    )


def _default_result(request: object) -> object:
    if type(request) is VerifiedSelfRegistrationActivationRequest:
        return _activation_result(request)
    assert type(request) is ExistingBindingSignInSessionRequest
    return _sign_in_result(request)


class _Harness:
    def __init__(
        self,
        *,
        projection: object = None,
        result_factory: Callable[[object], object] = _default_result,
        pre_factory_error: Exception | BaseException | None = None,
        pre_entry_error: Exception | BaseException | None = None,
        resolver_error: Exception | BaseException | None = None,
        pre_close_error: Exception | BaseException | None = None,
        auth_factory_error: Exception | BaseException | None = None,
        auth_entry_error: Exception | BaseException | None = None,
        gateway_error: Exception | BaseException | None = None,
        commit_error: Exception | BaseException | None = None,
        rollback_error: Exception | BaseException | None = None,
        auth_close_error: Exception | BaseException | None = None,
        clock: Callable[[], datetime] | None = None,
        uuid_values: list[object] | None = None,
    ) -> None:
        self.ledger: list[str] = []
        self.pre_factory_calls = 0
        self.auth_factory_calls = 0
        self.uuid_calls: list[object] = []
        self._pre_factory_error = pre_factory_error
        self._auth_factory_error = auth_factory_error
        self.resolver = _Resolver(self.ledger, projection, resolver_error)
        self.pre_uow = _PreAuthUnitOfWork(
            self.ledger,
            self.resolver,
            entry_error=pre_entry_error,
            close_error=pre_close_error,
        )
        self.gateway = _Gateway(self.ledger, result_factory, gateway_error)
        self.auth_uow = _AuthUnitOfWork(
            self.ledger,
            self.gateway,
            entry_error=auth_entry_error,
            commit_error=commit_error,
            rollback_error=rollback_error,
            close_error=auth_close_error,
        )
        self._clock = clock or self._default_clock
        self._uuid_values = iter(
            uuid_values
            if uuid_values is not None
            else [UUID(int=1000 + index) for index in range(10)]
        )
        self.codec = _codec(self.ledger)
        self.keyring = _mutation_keyring()

    def _default_clock(self) -> datetime:
        self.ledger.append("clock")
        return NOW

    def pre_factory(self) -> PreAuthPersistenceUnitOfWork:
        self.ledger.append("pre_factory")
        self.pre_factory_calls += 1
        if self._pre_factory_error is not None:
            raise self._pre_factory_error
        return cast(PreAuthPersistenceUnitOfWork, self.pre_uow)

    def auth_factory(self) -> AuthPersistenceUnitOfWork:
        self.ledger.append("auth_factory")
        self.auth_factory_calls += 1
        if self._auth_factory_error is not None:
            raise self._auth_factory_error
        return cast(AuthPersistenceUnitOfWork, self.auth_uow)

    def uuid_factory(self) -> UUID:
        self.ledger.append("uuid")
        value = next(self._uuid_values)
        self.uuid_calls.append(value)
        return cast(UUID, value)

    def service(self) -> OidcAuthenticationHandoffService:
        return OidcAuthenticationHandoffService(
            pre_auth_uow_factory=self.pre_factory,
            auth_uow_factory=self.auth_factory,
            session_token_codec=self.codec,
            auth_mutation_hmac_keyring=self.keyring,
            wall_clock=self._clock,
            uuid_factory=self.uuid_factory,
        )


def _assert_restart(result: OidcAuthenticationHandoffResult) -> None:
    assert result.outcome is OidcAuthenticationHandoffOutcome.RESTART_REQUIRED
    assert result.session_credential_intent is None
    assert result.return_destination is None


def _assert_unavailable(result: OidcAuthenticationHandoffResult) -> None:
    assert result.outcome is OidcAuthenticationHandoffOutcome.SERVICE_UNAVAILABLE
    assert result.session_credential_intent is None
    assert result.return_destination is None


def test_exact_surface_records_enum_and_package_boundary() -> None:
    assert handoff.__all__ == (
        "ApplicationSessionCredentialIntent",
        "OidcAuthenticationHandoffRequest",
        "OidcAuthenticationHandoffOutcome",
        "OidcAuthenticationHandoffResult",
        "OidcAuthenticationHandoffService",
    )
    defined_public = {
        name
        for name, value in vars(handoff).items()
        if not name.startswith("_")
        and getattr(value, "__module__", None) == handoff.__name__
    }
    assert defined_public == set(handoff.__all__)
    assert not issubclass(OidcAuthenticationHandoffOutcome, str)
    assert tuple(OidcAuthenticationHandoffOutcome) == (
        OidcAuthenticationHandoffOutcome.SESSION_READY,
        OidcAuthenticationHandoffOutcome.RESTART_REQUIRED,
        OidcAuthenticationHandoffOutcome.SERVICE_UNAVAILABLE,
        OidcAuthenticationHandoffOutcome.PASSWORD_EVIDENCE_UNAVAILABLE,
        OidcAuthenticationHandoffOutcome.PASSWORD_VERIFICATION_UNAVAILABLE,
    )
    assert [member.name for member in OidcAuthenticationHandoffOutcome] == [
        "SESSION_READY",
        "RESTART_REQUIRED",
        "SERVICE_UNAVAILABLE",
        "PASSWORD_EVIDENCE_UNAVAILABLE",
        "PASSWORD_VERIFICATION_UNAVAILABLE",
    ]
    assert [member.value for member in OidcAuthenticationHandoffOutcome] == [
        "session_ready",
        "restart_required",
        "service_unavailable",
        "password_evidence_unavailable",
        "password_verification_unavailable",
    ]
    assert [item.name for item in fields(ApplicationSessionCredentialIntent)] == [
        "session_cookie_value",
        "absolute_expires_at",
    ]
    assert [item.name for item in fields(OidcAuthenticationHandoffRequest)] == [
        "callback_handoff",
        "client_metadata",
    ]
    assert [item.name for item in fields(OidcAuthenticationHandoffResult)] == [
        "outcome",
        "session_credential_intent",
        "return_destination",
    ]
    assert set(handoff.__all__).isdisjoint(authentication.__all__)
    assert len(authentication.__all__) == 28


def test_records_are_frozen_slotted_redacted_and_nonserializable() -> None:
    issued = _codec().issue()
    credential = ApplicationSessionCredentialIntent(issued.wire_token, NOW)
    request = _request()
    result = OidcAuthenticationHandoffResult(
        OidcAuthenticationHandoffOutcome.SESSION_READY,
        credential,
        RETURN_DESTINATION,
    )
    assert repr(credential) == "<ApplicationSessionCredentialIntent redacted>"
    assert repr(request) == "<OidcAuthenticationHandoffRequest redacted>"
    assert repr(result) == "<OidcAuthenticationHandoffResult redacted>"
    for value, field_name in (
        (credential, "absolute_expires_at"),
        (request, "client_metadata"),
        (result, "outcome"),
    ):
        assert not hasattr(value, "__dict__")
        assert not hasattr(value, "as_dict")
        assert not hasattr(value, "model_dump")
        assert not hasattr(value, "serializer")
        with pytest.raises(FrozenInstanceError):
            setattr(value, field_name, None)


@pytest.mark.parametrize(
    ("token", "expiry"),
    [
        ("", NOW),
        (_StringSubclass(_codec().issue().wire_token), NOW),
        ("s1.session_1.invalid", NOW),
        (_codec().issue().wire_token, datetime(2026, 9, 4)),
        (_codec().issue().wire_token, _DatetimeSubclass(2026, 9, 4, tzinfo=UTC)),
    ],
)
def test_credential_intent_rejects_invalid_values_value_free(
    token: object,
    expiry: object,
) -> None:
    with pytest.raises(ValueError, match=f"^{RESULT_ERROR}$") as captured:
        ApplicationSessionCredentialIntent(
            cast(str, token),
            cast(datetime, expiry),
        )
    assert repr(token) not in str(captured.value)


def test_credential_expiry_is_normalized_to_utc() -> None:
    token = _codec().issue().wire_token
    offset = timezone(timedelta(hours=8))
    value = ApplicationSessionCredentialIntent(
        token,
        datetime(2026, 9, 4, 20, 0, tzinfo=offset),
    )
    assert value.absolute_expires_at == NOW
    assert value.absolute_expires_at.tzinfo is UTC


def test_request_and_result_constructor_matrix_is_exact_and_value_free() -> None:
    with pytest.raises(ValueError, match=f"^{INPUT_ERROR}$"):
        OidcAuthenticationHandoffRequest(
            cast(OidcCallbackHandoffMaterial, object()),
            SafeBrowserClientMetadata(None, None),
        )
    with pytest.raises(ValueError, match=f"^{INPUT_ERROR}$"):
        OidcAuthenticationHandoffRequest(
            _callback(),
            cast(SafeBrowserClientMetadata, object()),
        )
    credential = ApplicationSessionCredentialIntent(_codec().issue().wire_token, NOW)
    lawful = (
        (
            OidcAuthenticationHandoffOutcome.SESSION_READY,
            credential,
            RETURN_DESTINATION,
        ),
        (OidcAuthenticationHandoffOutcome.RESTART_REQUIRED, None, None),
    )
    for lawful_values in lawful:
        OidcAuthenticationHandoffResult(*lawful_values)
    unlawful = (
        (OidcAuthenticationHandoffOutcome.SESSION_READY, None, RETURN_DESTINATION),
        (OidcAuthenticationHandoffOutcome.SESSION_READY, credential, None),
        (OidcAuthenticationHandoffOutcome.SESSION_READY, credential, "https://bad"),
        (OidcAuthenticationHandoffOutcome.RESTART_REQUIRED, credential, None),
        (OidcAuthenticationHandoffOutcome.RESTART_REQUIRED, None, RETURN_DESTINATION),
    )
    for unlawful_values in unlawful:
        with pytest.raises(ValueError, match=f"^{RESULT_ERROR}$"):
            OidcAuthenticationHandoffResult(*unlawful_values)


def test_service_constructor_signature_repr_and_zero_hidden_work() -> None:
    signature = inspect.signature(OidcAuthenticationHandoffService)
    assert list(signature.parameters) == [
        "pre_auth_uow_factory",
        "auth_uow_factory",
        "session_token_codec",
        "auth_mutation_hmac_keyring",
        "wall_clock",
        "uuid_factory",
    ]
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        for parameter in signature.parameters.values()
    )
    harness = _Harness()
    service = harness.service()
    assert repr(service) == "OidcAuthenticationHandoffService()"
    assert harness.ledger == []
    assert not hasattr(service, "__dict__")
    public_methods = {
        name
        for name, value in vars(OidcAuthenticationHandoffService).items()
        if callable(value) and not name.startswith("_")
    }
    assert public_methods == {"complete_handoff"}


class _AsyncCallable:
    async def __call__(self) -> object:
        return object()


async def _async_dependency() -> object:
    return object()


@pytest.mark.parametrize("dependency_name", ["pre", "auth", "clock", "uuid"])
@pytest.mark.parametrize("invalid", [object(), _async_dependency, _AsyncCallable()])
def test_service_rejects_invalid_synchronous_dependency_value_free(
    dependency_name: str,
    invalid: object,
) -> None:
    values: dict[str, object] = {
        "pre_auth_uow_factory": lambda: object(),
        "auth_uow_factory": lambda: object(),
        "session_token_codec": _codec(),
        "auth_mutation_hmac_keyring": _mutation_keyring(),
        "wall_clock": lambda: NOW,
        "uuid_factory": lambda: UUID(int=1),
    }
    values[
        {
            "pre": "pre_auth_uow_factory",
            "auth": "auth_uow_factory",
            "clock": "wall_clock",
            "uuid": "uuid_factory",
        }[dependency_name]
    ] = invalid
    with pytest.raises(ValueError, match=f"^{DEPENDENCY_ERROR}$") as captured:
        OidcAuthenticationHandoffService(**values)  # type: ignore[arg-type]
    assert repr(invalid) not in str(captured.value)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("session_token_codec", object()),
        ("auth_mutation_hmac_keyring", object()),
    ],
)
def test_service_requires_exact_codec_and_mutation_keyring(
    name: str,
    value: object,
) -> None:
    values: dict[str, object] = {
        "pre_auth_uow_factory": lambda: object(),
        "auth_uow_factory": lambda: object(),
        "session_token_codec": _codec(),
        "auth_mutation_hmac_keyring": _mutation_keyring(),
        "wall_clock": lambda: NOW,
        "uuid_factory": lambda: UUID(int=1),
    }
    values[name] = value
    with pytest.raises(ValueError, match=f"^{DEPENDENCY_ERROR}$"):
        OidcAuthenticationHandoffService(**values)  # type: ignore[arg-type]


def _tampered_request(case: str) -> object:
    request = _request()
    callback = request.callback_handoff
    identity = callback.identity
    metadata = request.client_metadata
    if case == "request_type":
        return object()
    if case == "callback":
        object.__setattr__(request, "callback_handoff", object())
    elif case == "attempt":
        object.__setattr__(callback, "authorization_attempt_id", object())
    elif case == "intent":
        object.__setattr__(callback, "intent", "operator_step_up")
    elif case == "identity":
        object.__setattr__(callback, "identity", object())
    elif case == "issuer":
        object.__setattr__(identity, "issuer", "")
    elif case == "subject":
        object.__setattr__(identity, "subject", "")
    elif case == "email":
        object.__setattr__(identity, "raw_verified_email", "bad")
    elif case == "destination":
        object.__setattr__(callback, "return_destination", "https://bad")
    elif case == "correlation":
        object.__setattr__(callback, "correlation_id", object())
    elif case == "metadata_type":
        object.__setattr__(request, "client_metadata", object())
    elif case == "browser":
        object.__setattr__(metadata, "browser_family", "raw-agent")
    elif case == "operating_system":
        object.__setattr__(metadata, "operating_system_family", "unknown-os")
    return request


@pytest.mark.parametrize(
    "case",
    [
        "request_type",
        "callback",
        "attempt",
        "intent",
        "identity",
        "issuer",
        "subject",
        "email",
        "destination",
        "correlation",
        "metadata_type",
        "browser",
        "operating_system",
    ],
)
def test_method_entry_revalidates_every_nested_field_before_hidden_work(
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    harness = _Harness()
    normalizer_calls = 0

    def forbidden_normalizer(value: str) -> NormalizedVerifiedEmail:
        nonlocal normalizer_calls
        normalizer_calls += 1
        return normalize_verified_email(value)

    monkeypatch.setattr(handoff, "_normalize_verified_email", forbidden_normalizer)
    with pytest.raises(ValueError, match=f"^{INPUT_ERROR}$"):
        harness.service().complete_handoff(
            cast(OidcAuthenticationHandoffRequest, _tampered_request(case))
        )
    assert normalizer_calls == 0
    assert harness.ledger == []


def test_request_subclass_is_rejected_before_hidden_work() -> None:
    class RequestSubclass(OidcAuthenticationHandoffRequest):
        pass

    request = RequestSubclass(_callback(), SafeBrowserClientMetadata(None, None))
    harness = _Harness()
    with pytest.raises(ValueError, match=f"^{INPUT_ERROR}$"):
        harness.service().complete_handoff(request)
    assert harness.ledger == []


def test_normalizer_runs_once_before_pre_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = _Harness()
    calls: list[str] = []
    original = normalize_verified_email

    def counted(value: str) -> NormalizedVerifiedEmail:
        calls.append(value)
        harness.ledger.append("normalize")
        return original(value)

    monkeypatch.setattr(handoff, "_normalize_verified_email", counted)
    result = harness.service().complete_handoff(_request())
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert calls == [RAW_EMAIL]
    assert harness.ledger.index("normalize") < harness.ledger.index("pre_factory")


@pytest.mark.parametrize("mode", ["raise", "wrong_type", "subclass"])
def test_normalization_failure_stops_before_pre_auth(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    harness = _Harness()

    class NormalizedSubclass(NormalizedVerifiedEmail):
        pass

    def failed(value: str) -> NormalizedVerifiedEmail:
        if mode == "raise":
            raise ValueError("private normalization detail")
        if mode == "subclass":
            return NormalizedSubclass("synthetic.user@example.test")
        return cast(NormalizedVerifiedEmail, object())

    monkeypatch.setattr(handoff, "_normalize_verified_email", failed)
    result = harness.service().complete_handoff(_request())
    if mode == "raise":
        _assert_restart(result)
    else:
        _assert_unavailable(result)
    assert harness.ledger == []


@pytest.mark.parametrize(
    ("intent", "projection", "expected_call", "uuid_count"),
    [
        ("sign_up", None, "activate", 7),
        ("sign_up", _projection(), "activate", 7),
        ("sign_up", _projection(role="operator_admin"), "activate", 7),
        ("sign_up", _projection(status="disabled"), "activate", 7),
        ("sign_up", _projection(status="deletion_pending"), "activate", 7),
        ("sign_up", _projection(status="deleted"), "activate", 7),
        ("sign_in", None, "sign_in", 6),
        ("sign_in", _projection(), "sign_in", 4),
        ("sign_in", _projection(role="operator_admin"), "sign_in", 4),
        ("sign_in", _projection(status="disabled"), "sign_in", 4),
        ("sign_in", _projection(status="deletion_pending"), "sign_in", 4),
        ("sign_in", _projection(status="deleted"), "sign_in", 4),
    ],
)
def test_complete_routing_matrix_r1_s1_and_uuid_counts(
    intent: str,
    projection: object,
    expected_call: str,
    uuid_count: int,
) -> None:
    harness = _Harness(projection=projection)
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    if (intent == "sign_in" and projection is None) or (
        isinstance(projection, PreAuthExternalIdentityProjection)
        and projection.user_status != "active"
    ):
        _assert_restart(result)
        assert harness.pre_factory_calls == 1
        assert harness.resolver.calls == [(ISSUER, SUBJECT)]
        assert harness.auth_factory_calls == 0
        assert harness.uuid_calls == []
        assert "token" not in harness.ledger
        assert harness.ledger[-1] == "pre_exit"
        return
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert harness.ledger.count(expected_call) == 1
    assert (
        harness.ledger.count("activate" if expected_call == "sign_in" else "sign_in")
        == 0
    )
    assert len(harness.uuid_calls) == uuid_count
    assert harness.pre_factory_calls == 1
    assert harness.pre_uow.resolver_accesses == 1
    assert harness.resolver.calls == [(ISSUER, SUBJECT)]
    assert harness.auth_factory_calls == 1
    assert harness.auth_uow.gateway_accesses == 1
    assert harness.auth_uow.commits == 1
    assert harness.auth_uow.rollbacks == 0
    assert harness.ledger.index("pre_exit") < harness.ledger.index("token")
    assert harness.ledger.index("pre_exit") < harness.ledger.index("auth_enter")


def _forged_projection(case: str) -> object:
    if case == "wrong_class":
        return object()
    value = _projection(status="deleted" if case == "deleted_missing" else "active")
    if case == "external_id":
        object.__setattr__(value, "external_identity_id", object())
    elif case == "user_id":
        object.__setattr__(value, "user_id", object())
    elif case == "role":
        object.__setattr__(value, "user_role", "admin")
    elif case == "status":
        object.__setattr__(value, "user_status", "unknown")
    elif case == "updated_at":
        object.__setattr__(value, "user_updated_at", datetime(2026, 9, 4))
    elif case == "active_deleted_at":
        object.__setattr__(value, "user_deleted_at", NOW)
    elif case == "deleted_missing":
        object.__setattr__(value, "user_deleted_at", None)
    return value


@pytest.mark.parametrize(
    "case",
    [
        "wrong_class",
        "external_id",
        "user_id",
        "role",
        "status",
        "updated_at",
        "active_deleted_at",
        "deleted_missing",
    ],
)
def test_malformed_pre_auth_projection_fails_before_later_work(case: str) -> None:
    harness = _Harness(projection=_forged_projection(case))
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert harness.ledger[-1] == "pre_exit"
    assert "token" not in harness.ledger
    assert harness.auth_factory_calls == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"pre_factory_error": RuntimeError("factory")},
        {"pre_entry_error": RuntimeError("entry")},
        {"resolver_error": RuntimeError("resolver")},
        {"pre_close_error": RuntimeError("close")},
    ],
)
def test_pre_auth_ordinary_failures_close_and_stop_later_work(
    kwargs: dict[str, Exception],
) -> None:
    harness = cast(Any, _Harness)(**kwargs)
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert "token" not in harness.ledger
    assert "clock" not in harness.ledger
    assert harness.auth_factory_calls == 0


def test_safe_metadata_mapping_is_once_closed_and_after_pre_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = _Harness()
    original = mutation_security._safe_browser_client_metadata_mapping
    calls: list[SafeBrowserClientMetadata] = []

    def counted(value: SafeBrowserClientMetadata) -> MappingProxyType[str, str]:
        calls.append(value)
        harness.ledger.append("metadata")
        return cast(MappingProxyType[str, str], original(value))

    monkeypatch.setattr(handoff, "_safe_browser_client_metadata_mapping", counted)
    result = harness.service().complete_handoff(_request())
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert calls == [_request().client_metadata]
    assert harness.ledger.index("pre_exit") < harness.ledger.index("metadata")
    request = harness.gateway.activation_requests[0]
    assert dict(request.safe_client_metadata) == {
        "client_kind": "browser",
        "browser_family": "chrome",
        "operating_system_family": "windows",
    }


@pytest.mark.parametrize("mapped", [{}, {"client_kind": "browser"}])
def test_metadata_wrong_mapping_shape_stops_before_clock_and_token(
    monkeypatch: pytest.MonkeyPatch,
    mapped: dict[str, str],
) -> None:
    harness = _Harness()
    monkeypatch.setattr(
        handoff,
        "_safe_browser_client_metadata_mapping",
        lambda _value: mapped,
    )
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert "clock" not in harness.ledger
    assert "token" not in harness.ledger
    assert harness.auth_factory_calls == 0


def test_one_clock_utc_normalization_one_epoch_and_one_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger: list[str] = []
    offset = timezone(timedelta(hours=8))
    clock_calls = 0

    def clock() -> datetime:
        nonlocal clock_calls
        clock_calls += 1
        ledger.append("clock")
        return datetime(2026, 9, 4, 20, 0, tzinfo=offset)

    harness = _Harness(clock=clock)
    original_select = AuthMutationHmacKeyring._select_epoch
    select_calls: list[datetime] = []

    def select(
        self: AuthMutationHmacKeyring,
        observed_at: datetime,
    ) -> mutation_security._AuthMutationHmacEpochRecord | None:
        select_calls.append(observed_at)
        return original_select(self, observed_at)

    monkeypatch.setattr(AuthMutationHmacKeyring, "_select_epoch", select)
    result = harness.service().complete_handoff(_request())
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert clock_calls == 1
    assert select_calls == [NOW]
    assert harness.ledger.count("token") == 1
    assert harness.gateway.activation_requests[0].observed_at == NOW


@pytest.mark.parametrize(
    "clock",
    [
        lambda: cast(datetime, object()),
        lambda: datetime(2026, 9, 4),
        lambda: _DatetimeSubclass(2026, 9, 4, tzinfo=UTC),
        lambda: (_ for _ in ()).throw(RuntimeError("clock")),
    ],
)
def test_clock_failure_stops_before_epoch_token_uuid_and_mutation(
    clock: Callable[[], datetime],
) -> None:
    harness = _Harness(clock=clock)
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert "token" not in harness.ledger
    assert harness.uuid_calls == []
    assert harness.auth_factory_calls == 0


def test_no_eligible_epoch_has_no_fallback_or_token() -> None:
    harness = _Harness()
    harness.keyring = AuthMutationHmacKeyring(
        current_key_id="future",
        current_key_bytes=MUTATION_KEY,
        current_effective_from=NOW + timedelta(seconds=1),
    )
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert "token" not in harness.ledger
    assert harness.uuid_calls == []
    assert harness.auth_factory_calls == 0


def test_token_issue_wrong_type_exception_and_malformed_shape_stop_before_uuid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = _Harness()
    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", lambda _self: object())
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert harness.uuid_calls == []
    assert harness.auth_factory_calls == 0

    def failed(_self: ApplicationSessionTokenCodec) -> object:
        raise RuntimeError("issue")

    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", failed)
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert harness.uuid_calls == []


@pytest.mark.parametrize(
    "field_name", ["wire_token", "key_id", "raw_session_bytes", "session_digest"]
)
def test_forged_issued_token_is_revalidated(
    monkeypatch: pytest.MonkeyPatch,
    field_name: str,
) -> None:
    harness = _Harness()
    issued = _codec().issue()
    forged = object.__new__(session_security._IssuedApplicationSessionToken)
    for name in ("wire_token", "key_id", "raw_session_bytes", "session_digest"):
        object.__setattr__(forged, name, getattr(issued, name))
    replacements: dict[str, object] = {
        "wire_token": "s1.session_1.invalid",
        "key_id": "other",
        "raw_session_bytes": b"x" * 32,
        "session_digest": b"short",
    }
    object.__setattr__(forged, field_name, replacements[field_name])
    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", lambda _self: forged)
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert harness.uuid_calls == []
    assert harness.auth_factory_calls == 0


@pytest.mark.parametrize(
    ("intent", "projection", "expected"),
    [
        ("sign_up", None, 7),
        ("sign_in", _projection(), 4),
        ("sign_in", None, 6),
    ],
)
def test_uuid_order_maps_exactly_to_persistence_request(
    intent: str,
    projection: object,
    expected: int,
) -> None:
    values = [UUID(int=2000 + index) for index in range(7)]
    harness = _Harness(projection=projection, uuid_values=list(values))
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    if intent == "sign_in" and projection is None:
        _assert_restart(result)
        assert harness.uuid_calls == []
        assert harness.auth_factory_calls == 0
        return
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert harness.uuid_calls == values[:expected]
    if intent == "sign_up":
        prepared = harness.gateway.activation_requests[0]
        assert (
            prepared.user_id,
            prepared.external_identity_id,
            prepared.session_id,
            prepared.self_registration_completed_event_id,
            prepared.account_activated_event_id,
            prepared.session_issued_event_id,
            prepared.self_registration_failed_event_id,
        ) == tuple(values)
    elif projection is None:
        prepared_sign_in = harness.gateway.sign_in_requests[0]
        assert (
            prepared_sign_in.expected_external_identity_id,
            prepared_sign_in.expected_user_id,
            prepared_sign_in.session_id,
            prepared_sign_in.login_succeeded_event_id,
            prepared_sign_in.session_issued_event_id,
            prepared_sign_in.terminal_event_id,
        ) == tuple(values[:6])
    else:
        prepared_sign_in = harness.gateway.sign_in_requests[0]
        assert prepared_sign_in.expected_external_identity_id == EXTERNAL_IDENTITY_ID
        assert prepared_sign_in.expected_user_id == USER_ID
        assert (
            prepared_sign_in.session_id,
            prepared_sign_in.login_succeeded_event_id,
            prepared_sign_in.session_issued_event_id,
            prepared_sign_in.terminal_event_id,
        ) == tuple(values[:4])


@pytest.mark.parametrize("value", [object(), RuntimeError("uuid")])
def test_uuid_failure_has_no_retry_or_mutation(value: object) -> None:
    values: list[object]
    if isinstance(value, Exception):

        def failed_uuid() -> datetime:
            raise value

        harness = _Harness()
        service = OidcAuthenticationHandoffService(
            pre_auth_uow_factory=harness.pre_factory,
            auth_uow_factory=harness.auth_factory,
            session_token_codec=harness.codec,
            auth_mutation_hmac_keyring=harness.keyring,
            wall_clock=lambda: NOW,
            uuid_factory=cast(Callable[[], UUID], failed_uuid),
        )
    else:
        values = [value]
        harness = _Harness(uuid_values=values)
        service = harness.service()
    result = service.complete_handoff(_request())
    _assert_unavailable(result)
    assert harness.auth_factory_calls == 0


@pytest.mark.parametrize(
    ("intent", "projection"),
    [("sign_up", None), ("sign_in", _projection()), ("sign_in", None)],
)
def test_lock_and_replay_builders_use_one_selected_epoch_and_exact_inputs(
    monkeypatch: pytest.MonkeyPatch,
    intent: str,
    projection: object,
) -> None:
    harness = _Harness(projection=projection)
    selected = harness.keyring._select_epoch(NOW)
    assert type(selected) is mutation_security._AuthMutationHmacEpochRecord
    observed_epochs: list[object] = []
    captured_replay: list[dict[str, object]] = []
    names = [
        "_derive_identity_lock_key",
        "_derive_normalized_email_lock_key",
        "_derive_session_digest_lock_key",
    ]
    if intent == "sign_in":
        names.append("_derive_user_session_set_lock_key")
    for name in names:
        original = getattr(mutation_security, name)

        def wrapper(
            epoch: object,
            _original: Callable[..., object] = original,
            **kwargs: object,
        ) -> object:
            observed_epochs.append(epoch)
            return _original(epoch, **kwargs)

        monkeypatch.setattr(handoff, name, wrapper)
    replay_name = (
        "_derive_activation_replay_digest"
        if intent == "sign_up"
        else "_derive_sign_in_replay_digest"
    )
    replay_original = getattr(mutation_security, replay_name)

    def replay_wrapper(epoch: object, **kwargs: object) -> object:
        observed_epochs.append(epoch)
        captured_replay.append(kwargs)
        return replay_original(epoch, **kwargs)

    monkeypatch.setattr(handoff, replay_name, replay_wrapper)
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    if intent == "sign_in" and projection is None:
        _assert_restart(result)
        assert observed_epochs == []
        assert captured_replay == []
        assert harness.auth_factory_calls == 0
        return
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert observed_epochs and all(epoch is selected for epoch in observed_epochs)
    assert len(captured_replay) == 1
    replay = captured_replay[0]
    assert replay["authorization_attempt_id"] == ATTEMPT_ID
    assert replay["provider_subject"] == SUBJECT
    assert type(replay["normalized_email"]) is NormalizedVerifiedEmail
    assert replay["observed_at"] == NOW
    assert replay["correlation_id"] == CORRELATION_ID
    if intent == "sign_up":
        assert "provider_issuer" not in replay
        activation_request = harness.gateway.activation_requests[0]
        assert activation_request.activation_replay_digest == replay_original(
            selected, **replay
        )
    else:
        assert replay["provider_issuer"] == ISSUER
        sign_in_request = harness.gateway.sign_in_requests[0]
        assert sign_in_request.sign_in_replay_digest == replay_original(
            selected, **replay
        )


def test_persistence_request_digest_normalization_and_metadata() -> None:
    activation = _Harness()
    activation_result = activation.service().complete_handoff(_request())
    assert activation_result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    request = activation.gateway.activation_requests[0]
    issued = _codec().issue()
    assert request.normalized_email == "synthetic.user@example.test"
    assert request.session_token_hash == issued.session_digest
    assert request.session_token_hash != issued.raw_session_bytes
    assert issued.wire_token.encode() not in request.session_token_hash
    assert dict(request.safe_client_metadata)["client_kind"] == "browser"
    assert not hasattr(request, "provider_issuer")

    sign_in = _Harness(projection=_projection())
    sign_in_result = sign_in.service().complete_handoff(_request("sign_in"))
    assert sign_in_result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    sign_in_request = sign_in.gateway.sign_in_requests[0]
    assert sign_in_request.normalized_email == "synthetic.user@example.test"
    assert sign_in_request.session_token_hash == issued.session_digest
    assert sign_in_request.expected_external_identity_id == EXTERNAL_IDENTITY_ID
    assert sign_in_request.expected_user_id == USER_ID


@pytest.mark.parametrize(
    ("destination", "mode", "duration", "accepted"),
    [
        ("research_device", "start", 7, True),
        ("research_device", "start", 6, False),
        ("administration_device", "continue", 6, True),
        ("administration_device", "continue", 8, False),
        ("research", None, 7, False),
    ],
)
def test_device_handoff_checks_the_bound_destination_and_deadline(
    destination: str, mode: str | None, duration: int, accepted: bool
) -> None:
    request = _request("sign_in")
    material = replace(
        request.callback_handoff,
        return_destination=destination,
        identity=replace(_identity(), auth_time=int(NOW.timestamp())),
    )
    deadline = NOW + timedelta(days=duration)

    def result_factory(value: object) -> object:
        assert isinstance(value, ExistingBindingSignInSessionRequest)
        assert value.device_session_mode == mode
        return replace(
            _sign_in_result(value),
            password_policy_applied=True,
            session_policy_version=V4,
            idle_expires_at=deadline,
            absolute_expires_at=deadline,
        )

    harness = _Harness(projection=_projection(), result_factory=result_factory)
    result = harness.service().complete_handoff(
        replace(request, callback_handoff=material)
    )
    if accepted:
        assert result.session_credential_intent is not None
        assert result.session_credential_intent.absolute_expires_at == deadline
        assert harness.auth_uow.commits == 1
    else:
        _assert_unavailable(result)
        assert harness.auth_uow.rollbacks == 1


@pytest.mark.parametrize("replayed", [False, True])
@pytest.mark.parametrize("intent", ["sign_up", "sign_in"])
def test_success_and_exact_success_replay_commit_close_then_publish_credential(
    replayed: bool,
    intent: str,
) -> None:
    def result_factory(request: object) -> object:
        if type(request) is VerifiedSelfRegistrationActivationRequest:
            return _activation_result(request, replayed=replayed)
        assert type(request) is ExistingBindingSignInSessionRequest
        return _sign_in_result(request, replayed=replayed)

    harness = _Harness(projection=_projection(), result_factory=result_factory)
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert type(result.session_credential_intent) is ApplicationSessionCredentialIntent
    assert (
        result.session_credential_intent.session_cookie_value
        == _codec().issue().wire_token
    )
    assert result.session_credential_intent.absolute_expires_at == NOW + timedelta(
        days=30
    )
    assert result.return_destination == RETURN_DESTINATION
    assert harness.ledger.index("commit") < harness.ledger.index("auth_exit")
    assert harness.auth_uow.commits == 1


@pytest.mark.parametrize("replayed", [False, True])
@pytest.mark.parametrize("intent", ["sign_up", "sign_in"])
def test_exact_unavailable_and_replay_commit_without_credential(
    replayed: bool,
    intent: str,
) -> None:
    def result_factory(request: object) -> object:
        if type(request) is VerifiedSelfRegistrationActivationRequest:
            return _activation_unavailable(replayed)
        return _sign_in_unavailable(replayed)

    harness = _Harness(projection=_projection(), result_factory=result_factory)
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    _assert_restart(result)
    assert harness.auth_uow.commits == 1
    assert harness.auth_uow.rollbacks == 0
    assert harness.ledger[-1] == "auth_exit"


def _malformed_result(case: str) -> Callable[[object], object]:
    def result_factory(request: object) -> object:
        if case == "wrong_class":
            return object()
        if type(request) is VerifiedSelfRegistrationActivationRequest:
            result: object = _activation_result(request)
            if case == "wrong_id":
                object.__setattr__(result, "user_id", UUID(int=99))
            elif case == "wrong_time":
                object.__setattr__(result, "activated_at", NOW + timedelta(seconds=1))
            elif case == "wrong_expiry":
                object.__setattr__(
                    result, "absolute_expires_at", NOW + timedelta(days=29)
                )
            elif case == "wrong_outcome":
                object.__setattr__(result, "outcome", "unknown")
            elif case == "wrong_replay":
                object.__setattr__(result, "replayed", 1)
            return result
        assert type(request) is ExistingBindingSignInSessionRequest
        result = _sign_in_result(request)
        if case == "wrong_id":
            object.__setattr__(result, "external_identity_id", UUID(int=99))
        elif case == "wrong_time":
            object.__setattr__(result, "signed_in_at", NOW + timedelta(seconds=1))
        elif case == "wrong_expiry":
            object.__setattr__(result, "idle_expires_at", NOW + timedelta(hours=11))
        elif case == "wrong_outcome":
            object.__setattr__(result, "outcome", "unknown")
        elif case == "wrong_replay":
            object.__setattr__(result, "replayed", 1)
        return result

    return result_factory


@pytest.mark.parametrize("intent", ["sign_up", "sign_in"])
@pytest.mark.parametrize(
    "case",
    [
        "wrong_class",
        "wrong_id",
        "wrong_time",
        "wrong_expiry",
        "wrong_outcome",
        "wrong_replay",
    ],
)
def test_malformed_activation_and_sign_in_results_rollback_once(
    intent: str,
    case: str,
) -> None:
    harness = _Harness(projection=_projection(), result_factory=_malformed_result(case))
    result = harness.service().complete_handoff(
        _request(cast(Literal["sign_in", "sign_up"], intent))
    )
    _assert_unavailable(result)
    assert harness.auth_uow.commits == 0
    assert harness.auth_uow.rollbacks == 1
    assert harness.auth_uow.implicit_rollbacks == 0
    assert harness.ledger[-1] == "auth_exit"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"auth_factory_error": RuntimeError("factory")},
        {"auth_entry_error": RuntimeError("entry")},
        {"gateway_error": RuntimeError("gateway")},
        {"commit_error": RuntimeError("commit")},
        {"auth_close_error": RuntimeError("close")},
    ],
)
def test_mutation_operational_and_ambiguity_failures_publish_no_credential(
    kwargs: dict[str, Exception],
) -> None:
    harness = cast(Any, _Harness)(**kwargs)
    result = harness.service().complete_handoff(_request())
    _assert_unavailable(result)
    assert len(harness.gateway.activation_requests) <= 1
    assert len(harness.gateway.sign_in_requests) == 0
    assert harness.auth_uow.commits <= 1
    assert harness.auth_uow.rollbacks == 0
    assert harness.auth_factory_calls <= 1


@pytest.mark.parametrize("error", [RuntimeError("rollback"), _FatalSignal()])
def test_malformed_result_rollback_failure_closes_and_fail_closed(
    error: Exception | BaseException,
) -> None:
    harness = _Harness(
        result_factory=_malformed_result("wrong_id"),
        rollback_error=error,
    )
    if isinstance(error, Exception):
        _assert_unavailable(harness.service().complete_handoff(_request()))
    else:
        with pytest.raises(_FatalSignal):
            harness.service().complete_handoff(_request())
    assert harness.auth_uow.rollbacks == 1
    assert harness.ledger[-1] == "auth_exit"


@pytest.mark.parametrize(
    ("stage", "kwargs"),
    [
        ("pre_factory", {"pre_factory_error": _FatalSignal()}),
        ("pre_entry", {"pre_entry_error": _FatalSignal()}),
        ("resolver", {"resolver_error": _FatalSignal()}),
        ("pre_exit", {"pre_close_error": _FatalSignal()}),
        ("auth_factory", {"auth_factory_error": _FatalSignal()}),
        ("auth_entry", {"auth_entry_error": _FatalSignal()}),
        ("gateway", {"gateway_error": _FatalSignal()}),
        ("commit", {"commit_error": _FatalSignal()}),
        ("auth_exit", {"auth_close_error": _FatalSignal()}),
    ],
)
def test_non_exception_baseexception_propagates_at_uow_boundaries(
    stage: str,
    kwargs: dict[str, BaseException],
) -> None:
    harness = cast(Any, _Harness)(**kwargs)
    with pytest.raises(_FatalSignal):
        harness.service().complete_handoff(_request())
    if stage in {"resolver", "pre_exit"}:
        assert "pre_exit" in harness.ledger
    if stage in {"gateway", "commit", "auth_exit"}:
        assert "auth_exit" in harness.ledger


def test_non_exception_baseexception_propagates_from_normalizer_clock_token_and_uuid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = _Harness()
    monkeypatch.setattr(
        handoff,
        "_normalize_verified_email",
        lambda _value: (_ for _ in ()).throw(_FatalSignal()),
    )
    with pytest.raises(_FatalSignal):
        harness.service().complete_handoff(_request())

    monkeypatch.setattr(handoff, "_normalize_verified_email", normalize_verified_email)
    clock_harness = _Harness(clock=lambda: (_ for _ in ()).throw(_FatalSignal()))
    with pytest.raises(_FatalSignal):
        clock_harness.service().complete_handoff(_request())

    token_harness = _Harness()
    monkeypatch.setattr(
        ApplicationSessionTokenCodec,
        "issue",
        lambda _self: (_ for _ in ()).throw(_FatalSignal()),
    )
    with pytest.raises(_FatalSignal):
        token_harness.service().complete_handoff(_request())

    monkeypatch.undo()
    uuid_harness = _Harness()
    service = OidcAuthenticationHandoffService(
        pre_auth_uow_factory=uuid_harness.pre_factory,
        auth_uow_factory=uuid_harness.auth_factory,
        session_token_codec=uuid_harness.codec,
        auth_mutation_hmac_keyring=uuid_harness.keyring,
        wall_clock=lambda: NOW,
        uuid_factory=lambda: (_ for _ in ()).throw(_FatalSignal()),
    )
    with pytest.raises(_FatalSignal):
        service.complete_handoff(_request())


def test_credential_and_result_are_built_only_after_commit_and_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness = _Harness()
    original_parser = session_security._parse_wire_token
    original_result = OidcAuthenticationHandoffResult
    parser_calls: list[str] = []

    def parser(value: object) -> tuple[str, bytes] | None:
        parser_calls.append(harness.ledger[-1])
        return original_parser(value)

    def result_probe(
        *args: object, **kwargs: object
    ) -> OidcAuthenticationHandoffResult:
        harness.ledger.append("result")
        return original_result(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(handoff, "_parse_wire_token", parser)
    monkeypatch.setattr(handoff, "OidcAuthenticationHandoffResult", result_probe)
    result = harness.service().complete_handoff(_request())
    assert result.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
    assert parser_calls[-1] == "auth_exit"
    assert harness.ledger[-1] == "result"


@pytest.mark.parametrize("target", ["credential", "result"])
@pytest.mark.parametrize("error", [RuntimeError("ordinary"), _FatalSignal()])
def test_postcommit_construction_failure_restart_or_baseexception(
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    error: Exception | BaseException,
) -> None:
    harness = _Harness()

    if target == "credential":

        def failed_credential(*args: object, **kwargs: object) -> object:
            raise error

        monkeypatch.setattr(
            handoff,
            "ApplicationSessionCredentialIntent",
            failed_credential,
        )
    elif isinstance(error, BaseException) and not isinstance(error, Exception):

        def failed_result(*args: object, **kwargs: object) -> object:
            raise error

        monkeypatch.setattr(handoff, "OidcAuthenticationHandoffResult", failed_result)
    else:
        original_result = OidcAuthenticationHandoffResult
        result_calls = 0

        def fail_success_only(
            *args: object,
            **kwargs: object,
        ) -> OidcAuthenticationHandoffResult:
            nonlocal result_calls
            result_calls += 1
            if result_calls == 1:
                raise error
            return original_result(*args, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(
            handoff,
            "OidcAuthenticationHandoffResult",
            fail_success_only,
        )
    if isinstance(error, Exception):
        _assert_unavailable(harness.service().complete_handoff(_request()))
    else:
        with pytest.raises(_FatalSignal):
            harness.service().complete_handoff(_request())
    assert harness.auth_uow.commits == 1
    assert harness.ledger.count("activate") == 1


def test_static_privacy_framework_and_equality_owner_boundaries() -> None:
    source = inspect.getsource(handoff)
    tree = ast.parse(source)
    imported_roots = {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    } | {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert imported_roots.isdisjoint(
        {
            "fastapi",
            "starlette",
            "sqlalchemy",
            "alembic",
            "httpx",
            "socket",
            "logging",
            "os",
        }
    )
    assert "except BaseException" not in source
    assert "await " not in source
    assert "auth0" not in source.lower()
    assert "cookie" not in source.lower().replace("session_cookie_value", "")
    assert "csrf" not in source.lower()
    assert "print(" not in source
    assert ".resolve_application_session(" not in source
    assert source.count("_normalize_verified_email(") == 1
    assert source.count("_safe_browser_client_metadata_mapping(") == 1
    assert source.count("._select_epoch(") == 1
    assert source.count("._session_token_codec.issue()") == 1

    tests_root = Path(__file__).parent
    equality_owners = []
    for path in tests_root.glob("test_*.py"):
        candidate = path.read_text(encoding="utf-8")
        if "authentication.__all__ " + "==" in candidate:
            equality_owners.append(path.name)
    assert set(equality_owners) == {
        "test_session_inventory.py",
        "test_session_mutation_guard.py",
        "test_session_revocation.py",
        "test_session_rotation.py",
        "test_session_security.py",
    }


def test_no_oracle_errors_repr_and_results_contain_no_private_values() -> None:
    harness = _Harness(gateway_error=RuntimeError("database private detail"))
    request = _request()
    result = harness.service().complete_handoff(request)
    _assert_unavailable(result)
    private_values = (
        RAW_EMAIL,
        SUBJECT,
        str(ATTEMPT_ID),
        str(CORRELATION_ID),
        _codec().issue().wire_token,
        "database private detail",
    )
    rendered = repr(request) + repr(result)
    assert not any(value in rendered for value in private_values)
