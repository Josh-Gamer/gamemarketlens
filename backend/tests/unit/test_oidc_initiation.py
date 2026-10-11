from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import TracebackType
from typing import Literal, Self, cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.oidc_initiation as module
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationInitiationService,
    OidcAuthorizationRequestIntent,
    OidcInitiationOutcome,
    OidcInitiationProviderConfiguration,
    OidcInitiationRequest,
    OidcInitiationResult,
    OidcTransactionCookieIntent,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.storage.auth import (
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
    OidcAuthorizationAttemptCreateResult,
)

_DEPENDENCY_ERROR = "invalid OIDC initiation dependency"
_INPUT_ERROR = "invalid OIDC initiation input"
_OBSERVED_LOCAL = datetime(
    2026,
    9,
    3,
    18,
    30,
    tzinfo=timezone(timedelta(hours=8)),
)
_OBSERVED = _OBSERVED_LOCAL.astimezone(UTC)
_ATTEMPT_ID = UUID("10000000-0000-0000-0000-000000000001")
_AUTH_EVENT_ID = UUID("20000000-0000-0000-0000-000000000002")
_SIGNUP_EVENT_ID = UUID("30000000-0000-0000-0000-000000000003")
_CORRELATION_ID = UUID("40000000-0000-0000-0000-000000000004")


class _StringSubclass(str):
    pass


class _FrozensetSubclass(frozenset[str]):
    pass


class _RequestSubclass(OidcInitiationRequest):
    pass


class _ProviderSubclass(OidcInitiationProviderConfiguration):
    pass


class _HmacKeyringSubclass(OidcTransactionHmacKeyring):
    pass


class _SealingKeyringSubclass(OidcPkceSealingKeyring):
    pass


def _provider(**overrides: object) -> OidcInitiationProviderConfiguration:
    values: dict[str, object] = {
        "provider_issuer": "https://issuer.example/",
        "client_identity": "client-identity",
        "redirect_uri": "https://app.example/auth/callback?fixed=1",
        "scope": ("openid", "email"),
    }
    values.update(overrides)
    return OidcInitiationProviderConfiguration(**values)  # type: ignore[arg-type]


def _request(
    *,
    intent: str = "sign_in",
    destination: str = "home",
) -> OidcInitiationRequest:
    return OidcInitiationRequest(intent, destination, _CORRELATION_ID)


def _hmac_keyring() -> OidcTransactionHmacKeyring:
    return OidcTransactionHmacKeyring(
        active_bundle_key_id="bundle_1",
        active_handle_key_bytes=b"h" * 32,
        active_state_key_bytes=b"s" * 32,
        active_nonce_key_bytes=b"n" * 32,
    )


def _sealing_keyring() -> OidcPkceSealingKeyring:
    return OidcPkceSealingKeyring(
        active_key_id="seal_1",
        active_key_bytes=b"k" * 32,
    )


class _Gateway:
    def __init__(self, ledger: list[str]) -> None:
        self.ledger = ledger
        self.calls: list[dict[str, object]] = []
        self.replayed = False
        self.failure: BaseException | None = None
        self.result_override: object | None = None

    def create_oidc_authorization_attempt(
        self,
        *,
        authorization_attempt_id: UUID,
        handle_digest: bytes,
        provider_issuer: str,
        client_identity: str,
        intent: str,
        state_digest: bytes,
        nonce_digest: bytes,
        sealed_pkce_verifier: bytes,
        sealing_key_id: str,
        return_destination: str,
        created_at: datetime,
        expires_at: datetime,
        correlation_id: UUID,
        authorization_started_event_id: UUID,
        self_registration_started_event_id: UUID | None,
    ) -> OidcAuthorizationAttemptCreateResult:
        self.ledger.append("create")
        self.calls.append(
            {
                "authorization_attempt_id": authorization_attempt_id,
                "handle_digest": handle_digest,
                "provider_issuer": provider_issuer,
                "client_identity": client_identity,
                "intent": intent,
                "state_digest": state_digest,
                "nonce_digest": nonce_digest,
                "sealed_pkce_verifier": sealed_pkce_verifier,
                "sealing_key_id": sealing_key_id,
                "return_destination": return_destination,
                "created_at": created_at,
                "expires_at": expires_at,
                "correlation_id": correlation_id,
                "authorization_started_event_id": authorization_started_event_id,
                "self_registration_started_event_id": (
                    self_registration_started_event_id
                ),
            }
        )
        if self.failure is not None:
            raise self.failure
        if self.result_override is not None:
            return cast(OidcAuthorizationAttemptCreateResult, self.result_override)
        return OidcAuthorizationAttemptCreateResult(
            authorization_attempt_id=authorization_attempt_id,
            created_at=created_at,
            expires_at=expires_at,
            replayed=self.replayed,
        )


class _Uow:
    def __init__(self, ledger: list[str], gateway: _Gateway) -> None:
        self.ledger = ledger
        self._gateway = gateway
        self.failure_stage: str | None = None
        self.failure: BaseException | None = None

    def _raise(self, stage: str) -> None:
        if self.failure_stage == stage and self.failure is not None:
            raise self.failure

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self.ledger.append("gateway")
        self._raise("gateway")
        return cast(AuthPersistenceGateway, self._gateway)

    def __enter__(self) -> Self:
        self.ledger.append("enter")
        self._raise("entry")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self.ledger.append("exit")
        self._raise("close")
        return False

    def commit(self) -> None:
        self.ledger.append("commit")
        self._raise("commit")

    def rollback(self) -> None:
        self.ledger.append("rollback")
        self._raise("rollback")


class _Scenario:
    def __init__(self, *, intent: str = "sign_in") -> None:
        self.intent = intent
        self.ledger: list[str] = []
        self.gateway = _Gateway(self.ledger)
        self.uow = _Uow(self.ledger, self.gateway)
        self.factory_failure: BaseException | None = None
        self.clock_failure: BaseException | None = None
        self.clock_value = _OBSERVED_LOCAL
        self.uuid_failure_call: int | None = None
        self.uuid_failure: BaseException | None = None
        self.entropy_failure_call: int | None = None
        self.entropy_failure: BaseException | None = None
        self.uuid_calls = 0
        self.entropy_calls = 0
        self.uuids = [_ATTEMPT_ID, _AUTH_EVENT_ID, _SIGNUP_EVENT_ID]
        self.entropy = [
            b"H" * 32,
            b"S" * 32,
            b"N" * 32,
            b"V" * 32,
            b"A" * 12,
        ]

    def clock(self) -> datetime:
        self.ledger.append("clock")
        if self.clock_failure is not None:
            raise self.clock_failure
        return self.clock_value

    def uuid_factory(self) -> UUID:
        self.uuid_calls += 1
        labels = ("attempt UUID", "authorization event UUID", "signup event UUID")
        self.ledger.append(labels[self.uuid_calls - 1])
        if self.uuid_failure_call == self.uuid_calls and self.uuid_failure is not None:
            raise self.uuid_failure
        return self.uuids[self.uuid_calls - 1]

    def entropy_source(self, size: int) -> bytes:
        self.entropy_calls += 1
        self.ledger.append(f"entropy {size}")
        if (
            self.entropy_failure_call == self.entropy_calls
            and self.entropy_failure is not None
        ):
            raise self.entropy_failure
        return self.entropy[self.entropy_calls - 1]

    def uow_factory(self) -> AuthPersistenceUnitOfWork:
        self.ledger.append("UoW factory")
        if self.factory_failure is not None:
            raise self.factory_failure
        return cast(AuthPersistenceUnitOfWork, self.uow)

    def service(self) -> OidcAuthorizationInitiationService:
        return OidcAuthorizationInitiationService(
            auth_uow_factory=self.uow_factory,
            uuid_factory=self.uuid_factory,
            entropy_source=self.entropy_source,
            clock=self.clock,
            transaction_hmac_keyring=_hmac_keyring(),
            pkce_sealing_keyring=_sealing_keyring(),
            provider_configuration=_provider(),
            return_destinations=frozenset({"home", "library"}),
        )


def _install_primitive_ledger(
    monkeypatch: pytest.MonkeyPatch,
    scenario: _Scenario,
    *,
    failure_stage: str | None = None,
    failure: BaseException | None = None,
) -> None:
    original_bundle = OidcTransactionHmacKeyring._active_bundle
    original_key = OidcPkceSealingKeyring._active_key

    def bundle_snapshot(self: OidcTransactionHmacKeyring) -> object:
        scenario.ledger.append("HMAC bundle snapshot")
        if failure_stage == "hmac_snapshot" and failure is not None:
            raise failure
        return original_bundle(self)

    def key_snapshot(self: OidcPkceSealingKeyring) -> object:
        scenario.ledger.append("sealing key snapshot")
        if failure_stage == "sealing_snapshot" and failure is not None:
            raise failure
        return original_key(self)

    monkeypatch.setattr(OidcTransactionHmacKeyring, "_active_bundle", bundle_snapshot)
    monkeypatch.setattr(OidcPkceSealingKeyring, "_active_key", key_snapshot)

    for attribute, label in (
        ("_derive_handle_digest", "handle HMAC"),
        ("_derive_state_digest", "state HMAC"),
        ("_derive_nonce_digest", "nonce HMAC"),
        ("_derive_pkce_challenge", "PKCE SHA-256"),
        ("_build_pkce_aad", "AAD"),
        ("_seal_pkce_verifier", "seal"),
    ):
        original = getattr(module, attribute)

        def wrapper(
            *args: object,
            __original: Callable[..., object] = original,
            __label: str = label,
            **kwargs: object,
        ) -> object:
            scenario.ledger.append(__label)
            if failure_stage == __label and failure is not None:
                raise failure
            return __original(*args, **kwargs)

        monkeypatch.setattr(module, attribute, wrapper)


def test_provider_request_and_result_records_are_exact_private_and_immutable() -> None:
    provider = _provider()
    request = _request()
    state = "A" * 43
    authorization = OidcAuthorizationRequestIntent(
        provider.provider_issuer,
        provider.client_identity,
        provider.redirect_uri,
        "sign_in",
        "code",
        ("openid", "email"),
        state,
        state,
        state,
        "S256",
    )
    cookie = OidcTransactionCookieIntent(
        "t1.bundle_1." + "A" * 43,
        _OBSERVED_LOCAL,
    )
    result = OidcInitiationResult(OidcInitiationOutcome.STARTED, authorization, cookie)
    assert tuple(field.name for field in fields(provider)) == (
        "provider_issuer",
        "client_identity",
        "redirect_uri",
        "scope",
    )
    assert tuple(field.name for field in fields(request)) == (
        "intent",
        "return_destination",
        "correlation_id",
        "revocation_intent",
    )
    assert request.revocation_intent is None
    assert tuple(field.name for field in fields(authorization)) == (
        "provider_issuer",
        "client_identity",
        "redirect_uri",
        "intent",
        "response_type",
        "scope",
        "state",
        "nonce",
        "code_challenge",
        "code_challenge_method",
    )
    assert tuple(field.name for field in fields(cookie)) == (
        "cookie_value",
        "expires_at",
    )
    assert tuple(field.name for field in fields(result)) == (
        "outcome",
        "authorization_request_intent",
        "transaction_cookie_intent",
        "authorization_attempt_id",
    )
    assert cookie.expires_at == _OBSERVED and cookie.expires_at.tzinfo is UTC
    assert repr(provider) == "<OidcInitiationProviderConfiguration redacted>"
    assert repr(request) == "<OidcInitiationRequest redacted>"
    assert repr(authorization) == "<OidcAuthorizationRequestIntent redacted>"
    assert repr(cookie) == "<OidcTransactionCookieIntent redacted>"
    assert repr(result) == "<OidcInitiationResult redacted>"
    assert not isinstance(OidcInitiationOutcome.STARTED, str)
    assert {member.value for member in OidcInitiationOutcome} == {
        "started",
        "service_unavailable",
    }
    for value in (provider, request, authorization, cookie, result):
        assert not hasattr(value, "__dict__")
        assert all(field.repr is False for field in fields(value))
        for serializer in ("as_dict", "model_dump", "dict", "json"):
            assert not hasattr(value, serializer)
    with pytest.raises(FrozenInstanceError):
        request.intent = "sign_up"  # type: ignore[misc]


@pytest.mark.parametrize(
    "overrides",
    (
        {"provider_issuer": "http://issuer.example"},
        {"provider_issuer": "https:///missing-host"},
        {"provider_issuer": "https://user@issuer.example"},
        {"provider_issuer": "https://issuer.example?q=1"},
        {"provider_issuer": "https://issuer.example#fragment"},
        {"provider_issuer": " https://issuer.example"},
        {"provider_issuer": "https://issuer.example\x7f"},
        {"provider_issuer": _StringSubclass("https://issuer.example")},
        {"provider_issuer": "https://" + "i" * 2049},
        {"client_identity": ""},
        {"client_identity": "c" * 256},
        {"client_identity": _StringSubclass("client")},
        {"redirect_uri": "http://app.example/callback"},
        {"redirect_uri": "https://user@app.example/callback"},
        {"redirect_uri": "https://app.example/callback#fragment"},
        {"scope": ["openid", "email"]},
        {"scope": ("email", "openid")},
        {"scope": ("openid", _StringSubclass("email"))},
    ),
)
def test_provider_configuration_rejects_invalid_values(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(ValueError, match=f"^{_DEPENDENCY_ERROR}$"):
        _provider(**overrides)


@pytest.mark.parametrize(
    "arguments",
    (
        ("operator_step_up", "home", _CORRELATION_ID),
        ("SIGN_IN", "home", _CORRELATION_ID),
        (_StringSubclass("sign_in"), "home", _CORRELATION_ID),
        ("sign_in", "Home", _CORRELATION_ID),
        ("sign_in", "/home", _CORRELATION_ID),
        ("sign_in", "https://app.example", _CORRELATION_ID),
        ("sign_in", "a" * 65, _CORRELATION_ID),
        ("sign_in", _StringSubclass("home"), _CORRELATION_ID),
        ("sign_in", "home", "not-a-uuid"),
    ),
)
def test_request_rejects_invalid_public_input(arguments: tuple[object, ...]) -> None:
    with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
        OidcInitiationRequest(*arguments)  # type: ignore[arg-type]


def test_authorization_cookie_and_result_matrices_are_exact() -> None:
    provider = _provider()
    wire = "A" * 43
    authorization = OidcAuthorizationRequestIntent(
        provider.provider_issuer,
        provider.client_identity,
        provider.redirect_uri,
        "sign_up",
        "code",
        ("openid", "email"),
        wire,
        wire,
        wire,
        "S256",
    )
    cookie = OidcTransactionCookieIntent("t1.bundle_1." + wire, _OBSERVED)
    result = OidcInitiationResult(
        OidcInitiationOutcome.STARTED, authorization, cookie, _ATTEMPT_ID
    )
    assert result.authorization_attempt_id == _ATTEMPT_ID
    assert str(_ATTEMPT_ID) not in repr(result)
    for invalid in (UUID(int=0), "not-an-attempt", 1):
        with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
            OidcInitiationResult(
                OidcInitiationOutcome.STARTED,
                authorization,
                cookie,
                invalid,  # type: ignore[arg-type]
            )
    with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
        OidcInitiationResult(
            OidcInitiationOutcome.SERVICE_UNAVAILABLE, None, None, _ATTEMPT_ID
        )
    OidcInitiationResult(OidcInitiationOutcome.SERVICE_UNAVAILABLE, None, None)
    for outcome, auth, cookie_value in (
        (OidcInitiationOutcome.STARTED, None, cookie),
        (OidcInitiationOutcome.STARTED, authorization, None),
        (OidcInitiationOutcome.SERVICE_UNAVAILABLE, authorization, cookie),
        ("started", authorization, cookie),
    ):
        with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
            OidcInitiationResult(outcome, auth, cookie_value)  # type: ignore[arg-type]
    for field_name, replacement in (
        ("response_type", "token"),
        ("scope", ("openid",)),
        ("state", "A" * 42),
        ("nonce", "A" * 42 + "="),
        ("code_challenge", _StringSubclass("A" * 43)),
        ("code_challenge_method", "plain"),
    ):
        values = {
            "provider_issuer": provider.provider_issuer,
            "client_identity": provider.client_identity,
            "redirect_uri": provider.redirect_uri,
            "intent": "sign_in",
            "response_type": "code",
            "scope": ("openid", "email"),
            "state": wire,
            "nonce": wire,
            "code_challenge": wire,
            "code_challenge_method": "S256",
        }
        values[field_name] = replacement
        with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
            OidcAuthorizationRequestIntent(**values)  # type: ignore[arg-type]


def test_service_construction_is_keyword_only_exact_and_side_effect_free() -> None:
    events: list[str] = []

    def forbidden(*_args: object) -> object:
        events.append("called")
        raise AssertionError

    service = OidcAuthorizationInitiationService(
        auth_uow_factory=cast(Callable[[], AuthPersistenceUnitOfWork], forbidden),
        uuid_factory=cast(Callable[[], UUID], forbidden),
        entropy_source=cast(Callable[[int], bytes], forbidden),
        clock=cast(Callable[[], datetime], forbidden),
        transaction_hmac_keyring=_hmac_keyring(),
        pkce_sealing_keyring=_sealing_keyring(),
        provider_configuration=_provider(),
        return_destinations=frozenset({"home"}),
    )
    assert repr(service) == "OidcAuthorizationInitiationService()"
    assert events == []
    assert not hasattr(service, "__dict__")
    constructor = cast(Callable[..., object], OidcAuthorizationInitiationService)
    with pytest.raises(TypeError):
        constructor(
            forbidden,
            forbidden,
            forbidden,
            forbidden,
            _hmac_keyring(),
            _sealing_keyring(),
            _provider(),
            frozenset({"home"}),
        )


@pytest.mark.parametrize(
    "replacement",
    (
        ("auth_uow_factory", object()),
        ("uuid_factory", None),
        ("entropy_source", 1),
        ("clock", "clock"),
        (
            "transaction_hmac_keyring",
            _HmacKeyringSubclass(
                active_bundle_key_id="bundle_1",
                active_handle_key_bytes=b"h" * 32,
                active_state_key_bytes=b"s" * 32,
                active_nonce_key_bytes=b"n" * 32,
            ),
        ),
        (
            "pkce_sealing_keyring",
            _SealingKeyringSubclass(active_key_id="seal_1", active_key_bytes=b"k" * 32),
        ),
        (
            "provider_configuration",
            _ProviderSubclass(
                "https://issuer.example",
                "client",
                "https://app.example/callback",
                ("openid", "email"),
            ),
        ),
        ("return_destinations", frozenset()),
        ("return_destinations", {"home"}),
        ("return_destinations", _FrozensetSubclass({"home"})),
        ("return_destinations", frozenset({"Home"})),
    ),
)
def test_service_rejects_invalid_dependencies_without_exposing_repr(
    replacement: tuple[str, object],
) -> None:
    scenario = _Scenario()
    values: dict[str, object] = {
        "auth_uow_factory": scenario.uow_factory,
        "uuid_factory": scenario.uuid_factory,
        "entropy_source": scenario.entropy_source,
        "clock": scenario.clock,
        "transaction_hmac_keyring": _hmac_keyring(),
        "pkce_sealing_keyring": _sealing_keyring(),
        "provider_configuration": _provider(),
        "return_destinations": frozenset({"home"}),
    }
    values[replacement[0]] = replacement[1]
    with pytest.raises(ValueError) as raised:
        OidcAuthorizationInitiationService(**values)  # type: ignore[arg-type]
    assert str(raised.value) == _DEPENDENCY_ERROR
    assert scenario.ledger == []


def test_public_input_validation_precedes_all_hidden_work() -> None:
    scenario = _Scenario()
    service = scenario.service()
    for invalid in (
        object(),
        _RequestSubclass("sign_in", "home", _CORRELATION_ID),
    ):
        with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
            service.initiate(invalid)  # type: ignore[arg-type]
        assert scenario.ledger == []
    with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$"):
        service.initiate(_request(destination="profile"))
    assert scenario.ledger == []


@pytest.mark.parametrize(
    ("intent", "expected_uuid_label", "expected_final_event"),
    (
        ("sign_in", (), None),
        ("sign_up", ("signup event UUID",), _SIGNUP_EVENT_ID),
    ),
)
@pytest.mark.parametrize("replayed", (False, True))
def test_success_execution_ledger_create_arguments_and_replay_parity(
    monkeypatch: pytest.MonkeyPatch,
    intent: str,
    expected_uuid_label: tuple[str, ...],
    expected_final_event: UUID | None,
    replayed: bool,
) -> None:
    scenario = _Scenario(intent=intent)
    scenario.gateway.replayed = replayed
    _install_primitive_ledger(monkeypatch, scenario)
    result = scenario.service().initiate(_request(intent=intent))
    assert result.outcome is OidcInitiationOutcome.STARTED
    assert result.authorization_attempt_id == _ATTEMPT_ID
    assert type(result.authorization_request_intent) is OidcAuthorizationRequestIntent
    assert type(result.transaction_cookie_intent) is OidcTransactionCookieIntent
    assert scenario.ledger == [
        "clock",
        "attempt UUID",
        "authorization event UUID",
        *expected_uuid_label,
        "HMAC bundle snapshot",
        "sealing key snapshot",
        "entropy 32",
        "entropy 32",
        "entropy 32",
        "entropy 32",
        "entropy 12",
        "PKCE SHA-256",
        "handle HMAC",
        "state HMAC",
        "nonce HMAC",
        "AAD",
        "seal",
        "UoW factory",
        "enter",
        "gateway",
        "create",
        "commit",
        "exit",
    ]
    assert len(scenario.gateway.calls) == 1
    call = scenario.gateway.calls[0]
    assert tuple(call) == (
        "authorization_attempt_id",
        "handle_digest",
        "provider_issuer",
        "client_identity",
        "intent",
        "state_digest",
        "nonce_digest",
        "sealed_pkce_verifier",
        "sealing_key_id",
        "return_destination",
        "created_at",
        "expires_at",
        "correlation_id",
        "authorization_started_event_id",
        "self_registration_started_event_id",
    )
    assert call["authorization_attempt_id"] == _ATTEMPT_ID
    assert call["provider_issuer"] == "https://issuer.example/"
    assert call["client_identity"] == "client-identity"
    assert call["intent"] == intent
    assert call["return_destination"] == "home"
    assert call["created_at"] == _OBSERVED
    assert call["expires_at"] == _OBSERVED + timedelta(minutes=8)
    assert call["correlation_id"] == _CORRELATION_ID
    assert call["authorization_started_event_id"] == _AUTH_EVENT_ID
    assert call["self_registration_started_event_id"] == expected_final_event
    for name in ("handle_digest", "state_digest", "nonce_digest"):
        assert type(call[name]) is bytes and len(cast(bytes, call[name])) == 32
    assert type(call["sealed_pkce_verifier"]) is bytes
    assert len(call["sealed_pkce_verifier"]) == 61
    assert call["sealing_key_id"] == "seal_1"
    assert scenario.uuid_calls == (3 if intent == "sign_up" else 2)
    assert scenario.entropy_calls == 5
    assert scenario.ledger.count("create") == 1
    assert scenario.ledger.count("commit") == 1
    assert "rollback" not in scenario.ledger


class _CreateResultSubclass(OidcAuthorizationAttemptCreateResult):
    pass


@pytest.mark.parametrize(
    "result_factory",
    (
        lambda: object(),
        lambda: _CreateResultSubclass(
            _ATTEMPT_ID,
            _OBSERVED,
            _OBSERVED + timedelta(minutes=8),
            False,
        ),
        lambda: OidcAuthorizationAttemptCreateResult(
            UUID(int=99),
            _OBSERVED,
            _OBSERVED + timedelta(minutes=8),
            False,
        ),
        lambda: OidcAuthorizationAttemptCreateResult(
            _ATTEMPT_ID,
            _OBSERVED + timedelta(seconds=1),
            _OBSERVED + timedelta(minutes=8),
            False,
        ),
        lambda: OidcAuthorizationAttemptCreateResult(
            _ATTEMPT_ID,
            _OBSERVED,
            _OBSERVED + timedelta(minutes=9),
            False,
        ),
    ),
)
def test_malformed_create_result_rolls_back_without_commit(
    result_factory: Callable[[], object],
) -> None:
    scenario = _Scenario()
    scenario.gateway.result_override = result_factory()
    result = scenario.service().initiate(_request())
    assert result == OidcInitiationResult(
        OidcInitiationOutcome.SERVICE_UNAVAILABLE, None, None
    )
    assert scenario.ledger[-2:] == ["rollback", "exit"]
    assert "commit" not in scenario.ledger
    assert scenario.ledger.count("create") == 1


def test_wrong_boolean_type_in_create_projection_fails_closed() -> None:
    scenario = _Scenario()
    malformed = OidcAuthorizationAttemptCreateResult(
        _ATTEMPT_ID,
        _OBSERVED,
        _OBSERVED + timedelta(minutes=8),
        False,
    )
    object.__setattr__(malformed, "replayed", 1)
    scenario.gateway.result_override = malformed
    result = scenario.service().initiate(_request())
    assert result.outcome is OidcInitiationOutcome.SERVICE_UNAVAILABLE
    assert scenario.ledger[-2:] == ["rollback", "exit"]


_PRE_UOW_FAILURES = (
    "clock",
    "time",
    "uuid1",
    "uuid2",
    "uuid3",
    "hmac_snapshot",
    "sealing_snapshot",
    "entropy1",
    "entropy2",
    "entropy3",
    "entropy4",
    "entropy5",
    "PKCE SHA-256",
    "handle HMAC",
    "state HMAC",
    "nonce HMAC",
    "AAD",
    "seal",
    "record",
)
_UOW_FAILURES = (
    "factory",
    "entry",
    "gateway",
    "create",
    "rollback",
    "commit",
    "close",
)


def _configure_failure(
    monkeypatch: pytest.MonkeyPatch,
    scenario: _Scenario,
    stage: str,
    failure: BaseException,
) -> None:
    primitive_stage = (
        stage
        if stage
        in {
            "hmac_snapshot",
            "sealing_snapshot",
            "PKCE SHA-256",
            "handle HMAC",
            "state HMAC",
            "nonce HMAC",
            "AAD",
            "seal",
        }
        else None
    )
    _install_primitive_ledger(
        monkeypatch,
        scenario,
        failure_stage=primitive_stage,
        failure=failure,
    )
    if stage == "clock":
        scenario.clock_failure = failure
    elif stage == "time":
        scenario.clock_value = datetime.max.replace(tzinfo=UTC)
    elif stage.startswith("uuid"):
        scenario.uuid_failure_call = int(stage[-1])
        scenario.uuid_failure = failure
    elif stage.startswith("entropy"):
        scenario.entropy_failure_call = int(stage[-1])
        scenario.entropy_failure = failure
    elif stage == "factory":
        scenario.factory_failure = failure
    elif stage in {"entry", "gateway", "rollback", "commit", "close"}:
        scenario.uow.failure_stage = stage
        scenario.uow.failure = failure
        if stage == "rollback":
            scenario.gateway.failure = RuntimeError("ordinary create failure")
    elif stage == "create":
        scenario.gateway.failure = failure
    elif stage == "record":

        def fail_record(*_args: object, **_kwargs: object) -> object:
            raise failure

        monkeypatch.setattr(module, "OidcAuthorizationRequestIntent", fail_record)


@pytest.mark.parametrize("stage", _PRE_UOW_FAILURES + _UOW_FAILURES)
def test_ordinary_failure_matrix_is_closed_bounded_and_nonretrying(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    intent = "sign_up" if stage == "uuid3" else "sign_in"
    scenario = _Scenario(intent=intent)
    _configure_failure(monkeypatch, scenario, stage, RuntimeError("private failure"))
    result = scenario.service().initiate(_request(intent=intent))
    assert result.outcome is OidcInitiationOutcome.SERVICE_UNAVAILABLE
    assert result.authorization_request_intent is None
    assert result.transaction_cookie_intent is None
    assert scenario.ledger.count("UoW factory") <= 1
    assert scenario.ledger.count("create") <= 1
    assert scenario.ledger.count("commit") <= 1
    assert scenario.ledger.count("rollback") <= 1
    if stage in _PRE_UOW_FAILURES:
        assert "UoW factory" not in scenario.ledger
    if stage in {"gateway", "create", "rollback"}:
        assert scenario.ledger.count("rollback") == 1
        assert "commit" not in scenario.ledger
    if stage in {"commit", "close"}:
        assert "rollback" not in scenario.ledger
        assert scenario.ledger.count("commit") == 1
    if stage not in {"factory", "entry"} and stage in _UOW_FAILURES:
        assert scenario.ledger.count("exit") == 1


_BASE_EXCEPTION_STAGES = (
    "clock",
    "uuid1",
    "uuid2",
    "uuid3",
    "hmac_snapshot",
    "sealing_snapshot",
    "entropy1",
    "entropy2",
    "entropy3",
    "entropy4",
    "entropy5",
    "handle HMAC",
    "state HMAC",
    "nonce HMAC",
    "seal",
    "factory",
    "entry",
    "gateway",
    "create",
    "rollback",
    "commit",
    "close",
)


@pytest.mark.parametrize("stage", _BASE_EXCEPTION_STAGES)
def test_non_exception_baseexception_propagates_at_every_required_boundary(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    intent = "sign_up" if stage == "uuid3" else "sign_in"
    scenario = _Scenario(intent=intent)
    marker = KeyboardInterrupt()
    _configure_failure(monkeypatch, scenario, stage, marker)
    with pytest.raises(KeyboardInterrupt) as raised:
        scenario.service().initiate(_request(intent=intent))
    assert raised.value is marker
    assert scenario.ledger.count("UoW factory") <= 1
    assert scenario.ledger.count("create") <= 1


def test_privacy_forbidden_coupling_and_package_root_preservation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    provider = _provider()
    request = _request()
    scenario = _Scenario()
    service = scenario.service()
    rendered = (repr(provider), repr(request), repr(service))
    for private in (
        provider.provider_issuer,
        provider.client_identity,
        provider.redirect_uri,
        str(request.correlation_id),
    ):
        assert all(private not in value for value in rendered)
    assert capsys.readouterr() == ("", "")

    new_names = (
        "OidcAuthorizationInitiationService",
        "OidcInitiationRequest",
        "OidcInitiationOutcome",
        "OidcInitiationResult",
        "OidcAuthorizationRequestIntent",
        "OidcTransactionCookieIntent",
        "OidcTransactionHmacKeyring",
        "OidcPkceSealingKeyring",
        "OidcInitiationProviderConfiguration",
    )
    for name in new_names:
        assert name not in authentication.__all__
        assert not hasattr(authentication, name)

    source = Path(module.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    modules = {
        node.module.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    } | {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert modules.isdisjoint(
        {
            "fastapi",
            "starlette",
            "sqlalchemy",
            "alembic",
            "httpx",
            "jwt",
            "logging",
            "requests",
            "socket",
        }
    )
    for forbidden in (
        "Auth0",
        "authorization_endpoint",
        "token_exchange",
        "requests.",
        "socket.",
        "logging.",
    ):
        assert forbidden not in source
