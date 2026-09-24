from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from itertools import product
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.session_revocation as subject
from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
    _SessionMutationAuthorizationMaterial,
)
from game_market_intel.authentication.session_revocation import (
    AllSessionsRevocationResult,
    CurrentSessionRevocationResult,
    OtherSessionRevocationResult,
    OwnSessionRevocationService,
)
from game_market_intel.storage.auth import (
    AllApplicationSessionsRevocationRequest,
    AllApplicationSessionsRevocationResult,
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionRevocationRequest,
    CurrentApplicationSessionRevocationResult,
    OtherApplicationSessionRevocationRequest,
    OtherApplicationSessionRevocationResult,
)

EXPECTED_EXPORTS = [
    "ApplicationSessionTokenCodec",
    "SessionHmacKeyring",
    "CurrentSessionService",
    "CurrentSessionOutcome",
    "CookieDisposition",
    "SafeAuthenticatedSessionContext",
    "CurrentSessionResolution",
    "CsrfHmacKeyring",
    "SessionCsrfBootstrapService",
    "SessionCsrfBootstrapResult",
    "SessionMutationGuard",
    "SessionMutationOutcome",
    "SessionMutationRequestMetadata",
    "SessionMutationAuthorizationResult",
    "OwnSessionInventoryService",
    "OwnSessionInventoryOutcome",
    "OwnApplicationSessionSummary",
    "OwnSessionInventoryResult",
    "SafeBrowserClientMetadata",
    "CurrentSessionRotationService",
    "CurrentSessionRotationOutcome",
    "CurrentSessionRotationCookieAction",
    "SessionCredentialReplacementIntent",
    "CurrentSessionRotationResult",
    "OwnSessionRevocationService",
    "CurrentSessionRevocationResult",
    "OtherSessionRevocationResult",
    "AllSessionsRevocationResult",
]

_NOW = datetime(2026, 9, 3, 4, 0, tzinfo=UTC)
_USER_ID = UUID(int=101)
_CURRENT_ID = UUID(int=102)
_TARGET_ID = UUID(int=103)
_CORRELATION_ID = UUID(int=104)
_EVENT_ID = UUID(int=105)
_DIGEST = bytes(range(32))


class _StringSubclass(str):
    pass


class _UuidSubclass(UUID):
    pass


class _ExplodingTimezone(tzinfo):
    def utcoffset(self, value: datetime | None) -> timedelta | None:
        raise RuntimeError("private-timezone-detail")

    def dst(self, value: datetime | None) -> timedelta | None:
        return timedelta(0)

    def tzname(self, value: datetime | None) -> str | None:
        return "exploding"


class _Gateway:
    def __init__(
        self,
        ledger: list[str],
        *,
        current: object | BaseException | None = None,
        other: object | BaseException | None = None,
        all_sessions: object | BaseException | None = None,
    ) -> None:
        self.ledger = ledger
        self.current = current
        self.other = other
        self.all_sessions = all_sessions
        self.requests: list[object] = []

    @staticmethod
    def _return(value: object | BaseException | None) -> object:
        if isinstance(value, BaseException):
            raise value
        return value

    def revoke_current_application_session(
        self, request: CurrentApplicationSessionRevocationRequest
    ) -> object:
        self.ledger.append("revoke_current")
        self.requests.append(request)
        return self._return(self.current)

    def revoke_one_other_own_application_session(
        self, request: OtherApplicationSessionRevocationRequest
    ) -> object:
        self.ledger.append("revoke_other")
        self.requests.append(request)
        return self._return(self.other)

    def revoke_all_application_sessions(
        self, request: AllApplicationSessionsRevocationRequest
    ) -> object:
        self.ledger.append("revoke_all")
        self.requests.append(request)
        return self._return(self.all_sessions)


class _UnitOfWork:
    def __init__(
        self,
        ledger: list[str],
        gateway: _Gateway,
        *,
        enter_error: BaseException | None = None,
        gateway_error: BaseException | None = None,
        rollback_error: BaseException | None = None,
        commit_error: BaseException | None = None,
        exit_error: BaseException | None = None,
    ) -> None:
        self.ledger = ledger
        self._gateway = gateway
        self.enter_error = enter_error
        self.gateway_error = gateway_error
        self.rollback_error = rollback_error
        self.commit_error = commit_error
        self.exit_error = exit_error
        self.terminal: str | None = None
        self.gateway_reads = 0

    def __enter__(self) -> _UnitOfWork:
        self.ledger.append("enter")
        if self.enter_error is not None:
            raise self.enter_error
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object | None,
    ) -> Literal[False]:
        self.ledger.append("exit")
        if self.terminal is None and exc_type is not None:
            self.terminal = "implicit_rollback"
        if self.exit_error is not None:
            raise self.exit_error
        return False

    @property
    def gateway(self) -> _Gateway:
        self.ledger.append("gateway")
        self.gateway_reads += 1
        if self.gateway_error is not None:
            raise self.gateway_error
        return self._gateway

    def rollback(self) -> None:
        self.ledger.append("rollback")
        self.terminal = "rollback"
        if self.rollback_error is not None:
            raise self.rollback_error

    def commit(self) -> None:
        self.ledger.append("commit")
        self.terminal = "commit_attempted"
        if self.commit_error is not None:
            raise self.commit_error
        self.terminal = "commit"


class _Factory:
    def __init__(
        self,
        ledger: list[str],
        uow: _UnitOfWork | BaseException,
    ) -> None:
        self.ledger = ledger
        self.uow = uow
        self.calls = 0

    def __call__(self) -> _UnitOfWork:
        self.ledger.append("factory")
        self.calls += 1
        if isinstance(self.uow, BaseException):
            raise self.uow
        return self.uow


def _context(**overrides: object) -> SafeAuthenticatedSessionContext:
    values: dict[str, object] = {
        "user_id": _USER_ID,
        "user_role": "user",
        "session_id": _CURRENT_ID,
        "created_at": _NOW - timedelta(days=1),
        "last_seen_at": _NOW - timedelta(minutes=1),
        "idle_expires_at": _NOW + timedelta(hours=1),
        "absolute_expires_at": _NOW + timedelta(days=1),
    }
    values.update(overrides)
    return SafeAuthenticatedSessionContext(**values)  # type: ignore[arg-type]


def _request() -> SessionMutationRequestMetadata:
    return SessionMutationRequestMetadata(
        method="POST",
        origin="https://example.test",
        referer=None,
        sec_fetch_site="same-origin",
        content_type="application/json",
        csrf_token="safe-synthetic-csrf-token-that-is-not-a-real-secret-000",
        session_cookie="safe-synthetic-session-cookie",
        correlation_id=_CORRELATION_ID,
    )


def _authorized_material(
    *,
    context: SafeAuthenticatedSessionContext | None = None,
    digest: bytes = _DIGEST,
    observed_at: datetime = _NOW,
) -> _SessionMutationAuthorizationMaterial:
    safe_context = context or _context()
    return _SessionMutationAuthorizationMaterial(
        SessionMutationAuthorizationResult("authorized", "retain_cookie", safe_context),
        digest,
        observed_at,
    )


def _denied_material(
    outcome: str,
    cookie: str,
) -> _SessionMutationAuthorizationMaterial:
    return _SessionMutationAuthorizationMaterial(
        SessionMutationAuthorizationResult(outcome, cookie, None),  # type: ignore[arg-type]
        None,
        None,
    )


def _install_guard(
    monkeypatch: pytest.MonkeyPatch,
    ledger: list[str],
    value: object | BaseException,
) -> SessionMutationGuard:
    guard = object.__new__(SessionMutationGuard)

    def authorize(
        self: SessionMutationGuard, request: SessionMutationRequestMetadata
    ) -> object:
        del self, request
        ledger.append("guard")
        if isinstance(value, BaseException):
            raise value
        return value

    monkeypatch.setattr(
        SessionMutationGuard,
        "_authorize_with_mutation_material",
        authorize,
    )
    return guard


def _install_lock(monkeypatch: pytest.MonkeyPatch, ledger: list[str]) -> int:
    expected = 987654321

    def derive(user_id: UUID) -> int:
        assert user_id == _USER_ID
        ledger.append("lock")
        return expected

    monkeypatch.setattr(subject, "_derive_user_session_set_advisory_lock_key", derive)
    return expected


def _uuid_factory(
    ledger: list[str], value: UUID | BaseException = _EVENT_ID
) -> Callable[[], UUID]:
    def issue() -> UUID:
        ledger.append("uuid")
        if isinstance(value, BaseException):
            raise value
        return value

    return issue


def _successes() -> tuple[object, object, object]:
    return (
        CurrentApplicationSessionRevocationResult(
            "revoked", _USER_ID, _CURRENT_ID, _NOW, "user_logout"
        ),
        OtherApplicationSessionRevocationResult(
            "revoked", _USER_ID, _TARGET_ID, _NOW, "user_revoked_session"
        ),
        AllApplicationSessionsRevocationResult("revoked", _USER_ID, _NOW, 2),
    )


def _unavailable() -> tuple[object, object, object]:
    return (
        CurrentApplicationSessionRevocationResult(
            "unavailable", None, None, None, None
        ),
        OtherApplicationSessionRevocationResult("unavailable", None, None, None, None),
        AllApplicationSessionsRevocationResult("unavailable", None, None, None),
    )


def _configured(
    monkeypatch: pytest.MonkeyPatch,
    *,
    material: object | BaseException,
    results: tuple[
        object | BaseException | None,
        object | BaseException | None,
        object | BaseException | None,
    ],
    uow_options: dict[str, BaseException] | None = None,
    factory_value: BaseException | None = None,
    uuid_value: UUID | BaseException = _EVENT_ID,
) -> tuple[
    OwnSessionRevocationService, list[str], _Gateway, _UnitOfWork, _Factory, int
]:
    ledger: list[str] = []
    guard = _install_guard(monkeypatch, ledger, material)
    lock_key = _install_lock(monkeypatch, ledger)
    gateway = _Gateway(
        ledger,
        current=results[0],
        other=results[1],
        all_sessions=results[2],
    )
    uow = _UnitOfWork(ledger, gateway, **(uow_options or {}))
    factory = _Factory(ledger, factory_value or uow)
    return (
        OwnSessionRevocationService(
            guard,
            auth_uow_factory=cast(Callable[[], AuthPersistenceUnitOfWork], factory),
            uuid_factory=_uuid_factory(ledger, uuid_value),
        ),
        ledger,
        gateway,
        uow,
        factory,
        lock_key,
    )


def _invoke(
    service: OwnSessionRevocationService,
    operation: str,
) -> (
    CurrentSessionRevocationResult
    | OtherSessionRevocationResult
    | AllSessionsRevocationResult
):
    if operation == "current":
        return service.revoke_current_session(_request())
    if operation == "other":
        return service.revoke_other_session(_request(), target_session_id=_TARGET_ID)
    assert operation == "all"
    return service.revoke_all_sessions(_request())


def test_package_surface_is_exact_ordered_and_private_names_are_hidden() -> None:
    assert authentication.__all__ == EXPECTED_EXPORTS
    for name in EXPECTED_EXPORTS:
        assert hasattr(authentication, name)
    hidden = {
        "CurrentSessionRevocationOutcome",
        "OtherSessionRevocationOutcome",
        "AllSessionsRevocationOutcome",
        "_SessionMutationAuthorizationMaterial",
        "_CurrentSessionProofResolution",
        "_CurrentApplicationSessionProof",
        "_IssuedApplicationSessionToken",
        "_DecodedApplicationSessionToken",
        "_SessionBoundCsrfTokenCodec",
        "_TrustedOrigin",
        "_result_is_lawful",
        "_authorized_material",
        "_derive_user_session_set_advisory_lock_key",
        "AuthPersistenceGateway",
        "AuthPersistenceUnitOfWork",
    }
    assert hidden.isdisjoint(vars(authentication))


@pytest.mark.parametrize(
    ("record_type", "success_cookie", "allow_reauthentication"),
    [
        (CurrentSessionRevocationResult, "clear_cookie", True),
        (OtherSessionRevocationResult, "retain_cookie", False),
        (AllSessionsRevocationResult, "clear_cookie", True),
    ],
)
def test_public_results_accept_only_exact_lawful_matrix(
    record_type: type[Any],
    success_cookie: str,
    allow_reauthentication: bool,
) -> None:
    lawful = {
        ("not_applicable", "no_cookie_action"),
        ("revoked", success_cookie),
        ("rejected", "no_cookie_action"),
        ("rejected", "retain_cookie"),
        ("anonymous", "no_cookie_action"),
        ("invalid_session", "clear_cookie"),
        ("account_unavailable", "clear_cookie"),
        ("deletion_pending", "clear_cookie"),
        ("service_unavailable", "retain_cookie"),
    }
    if allow_reauthentication:
        lawful.add(("reauthentication_required", "clear_cookie"))
    if record_type in (OtherSessionRevocationResult, AllSessionsRevocationResult):
        lawful.add(("reauthentication_required", "retain_cookie"))
    outcomes = {item[0] for item in lawful} | {"unknown", "reauthentication_required"}
    cookies = {"no_cookie_action", "retain_cookie", "clear_cookie", "replace_cookie"}
    for outcome, cookie in product(outcomes, cookies):
        if (outcome, cookie) in lawful:
            value = record_type(outcome, cookie)
            assert value.outcome == outcome
            assert value.cookie_disposition == cookie
        else:
            with pytest.raises(
                ValueError, match=r"^Session revocation result is invalid\.$"
            ):
                record_type(outcome, cookie)


@pytest.mark.parametrize(
    "record_type",
    [
        CurrentSessionRevocationResult,
        OtherSessionRevocationResult,
        AllSessionsRevocationResult,
    ],
)
def test_public_results_are_exact_frozen_slotted_and_string_subclasses_fail(
    record_type: type[Any],
) -> None:
    assert [field.name for field in fields(record_type)] == [
        "outcome",
        "cookie_disposition",
    ]
    value = record_type("not_applicable", "no_cookie_action")
    assert not hasattr(value, "__dict__")
    assert not any(
        hasattr(value, name) for name in ("as_dict", "model_dump", "serialize")
    )
    with pytest.raises(FrozenInstanceError):
        value.outcome = "rejected"
    for outcome, cookie in (
        (_StringSubclass("not_applicable"), "no_cookie_action"),
        ("not_applicable", _StringSubclass("no_cookie_action")),
    ):
        with pytest.raises(ValueError) as captured:
            record_type(outcome, cookie)
        assert str(captured.value) == "Session revocation result is invalid."


def test_constructor_is_exact_lazy_slotted_and_repr_safe() -> None:
    guard = object.__new__(SessionMutationGuard)
    calls: list[str] = []

    def factory() -> Any:
        calls.append("factory")
        raise AssertionError

    def uuid_factory() -> UUID:
        calls.append("uuid")
        raise AssertionError

    service = OwnSessionRevocationService(
        guard, auth_uow_factory=factory, uuid_factory=uuid_factory
    )
    assert calls == []
    assert repr(service) == "OwnSessionRevocationService()"
    assert not hasattr(service, "__dict__")
    assert "factory" not in repr(service)

    class GuardSubclass(SessionMutationGuard):
        pass

    invalid_guards = [object(), object.__new__(GuardSubclass)]
    for invalid in invalid_guards:
        with pytest.raises(ValueError) as captured:
            OwnSessionRevocationService(
                invalid,  # type: ignore[arg-type]
                auth_uow_factory=factory,
                uuid_factory=uuid_factory,
            )
        assert str(captured.value) == (
            "Own session revocation service configuration is invalid."
        )
    for invalid_factory, invalid_uuid in ((None, uuid_factory), (factory, None)):
        with pytest.raises(ValueError):
            OwnSessionRevocationService(
                guard,
                auth_uow_factory=invalid_factory,  # type: ignore[arg-type]
                uuid_factory=invalid_uuid,  # type: ignore[arg-type]
            )
    assert calls == []


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_exact_public_input_validation_precedes_guard(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    service, ledger, *_ = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
    )
    with pytest.raises(ValueError) as captured:
        if operation == "other":
            service.revoke_other_session(object(), target_session_id=_TARGET_ID)  # type: ignore[arg-type]
        elif operation == "current":
            service.revoke_current_session(object())  # type: ignore[arg-type]
        else:
            service.revoke_all_sessions(object())  # type: ignore[arg-type]
    assert str(captured.value) == "Own session revocation service input is invalid."
    assert ledger == []

    if operation == "other":
        with pytest.raises(ValueError):
            service.revoke_other_session(
                _request(), target_session_id=_UuidSubclass(int=103)
            )
        assert ledger == []


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize(
    ("guard_outcome", "guard_cookie"),
    [
        ("not_applicable", "no_cookie_action"),
        ("rejected", "no_cookie_action"),
        ("rejected", "retain_cookie"),
        ("anonymous", "no_cookie_action"),
        ("invalid_session", "clear_cookie"),
        ("account_unavailable", "clear_cookie"),
        ("deletion_pending", "clear_cookie"),
        ("service_unavailable", "retain_cookie"),
    ],
)
def test_every_guard_denial_maps_exactly_with_zero_hidden_work(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    guard_outcome: str,
    guard_cookie: str,
) -> None:
    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_denied_material(guard_outcome, guard_cookie),
        results=_successes(),
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        guard_outcome,
        guard_cookie,
    )
    assert ledger == ["guard"]
    assert factory.calls == 0
    assert gateway.requests == []


def test_target_current_is_rejected_only_after_authorization_and_temporal_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
    )
    result = service.revoke_other_session(_request(), target_session_id=_CURRENT_ID)
    assert result == OtherSessionRevocationResult("rejected", "retain_cookie")
    assert ledger == ["guard"]
    assert factory.calls == 0
    assert gateway.requests == []


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_success_order_and_exact_persistence_request_parity(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    service, ledger, gateway, uow, factory, lock_key = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
    )
    result = _invoke(service, operation)
    expected_call = {
        "current": "revoke_current",
        "other": "revoke_other",
        "all": "revoke_all",
    }[operation]
    assert ledger == [
        "guard",
        "lock",
        "uuid",
        "factory",
        "enter",
        "gateway",
        expected_call,
        "commit",
        "exit",
    ]
    expected_public = {
        "current": ("revoked", "clear_cookie"),
        "other": ("revoked", "retain_cookie"),
        "all": ("revoked", "clear_cookie"),
    }[operation]
    assert (result.outcome, result.cookie_disposition) == expected_public
    assert factory.calls == 1
    assert uow.gateway_reads == 1
    assert len(gateway.requests) == 1
    persistence_request: Any = gateway.requests[0]
    assert persistence_request.expected_user_id == _USER_ID
    assert persistence_request.current_session_id == _CURRENT_ID
    assert persistence_request.current_session_token_hash == _DIGEST
    assert persistence_request.current_session_token_hash is not _DIGEST
    assert persistence_request.user_session_set_lock_key == lock_key
    assert persistence_request.observed_at == _NOW
    assert persistence_request.correlation_id == _CORRELATION_ID
    if operation == "current":
        assert type(persistence_request) is CurrentApplicationSessionRevocationRequest
        assert persistence_request.session_revoked_event_id == _EVENT_ID
    elif operation == "other":
        assert type(persistence_request) is OtherApplicationSessionRevocationRequest
        assert persistence_request.target_session_id == _TARGET_ID
        assert persistence_request.session_revoked_event_id == _EVENT_ID
    else:
        assert type(persistence_request) is AllApplicationSessionsRevocationRequest
        assert persistence_request.all_sessions_revoked_event_id == _EVENT_ID


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_exact_unavailable_rolls_back_once_and_never_commits(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    service, ledger, gateway, uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_unavailable(),
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert ledger.count("rollback") == 1
    assert "commit" not in ledger
    assert ledger[-1] == "exit"
    assert len(gateway.requests) == 1
    assert factory.calls == 1
    assert uow.terminal == "rollback"


def _forge(cls: type[Any], **values: object) -> Any:
    forged = object.__new__(cls)
    for name, value in values.items():
        object.__setattr__(forged, name, value)
    return forged


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize(
    "material",
    [
        object(),
        _forge(
            _SessionMutationAuthorizationMaterial,
            authorization=object(),
            current_session_digest=None,
            observed_at=None,
        ),
        _forge(
            _SessionMutationAuthorizationMaterial,
            authorization=SessionMutationAuthorizationResult(
                "anonymous", "no_cookie_action", None
            ),
            current_session_digest=_DIGEST,
            observed_at=None,
        ),
        _forge(
            _SessionMutationAuthorizationMaterial,
            authorization=SessionMutationAuthorizationResult(
                "authorized", "retain_cookie", _context()
            ),
            current_session_digest=b"short",
            observed_at=_NOW,
        ),
    ],
)
def test_malformed_private_material_fails_closed_before_lock_uuid_or_uow(
    monkeypatch: pytest.MonkeyPatch, operation: str, material: object
) -> None:
    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=material,
        results=_successes(),
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert ledger == ["guard"]
    assert gateway.requests == []
    assert factory.calls == 0


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize(
    "timestamps",
    [
        {
            "created_at": _NOW,
            "last_seen_at": _NOW - timedelta(seconds=1),
            "idle_expires_at": _NOW + timedelta(hours=1),
            "absolute_expires_at": _NOW + timedelta(days=1),
        },
        {
            "created_at": _NOW - timedelta(days=1),
            "last_seen_at": _NOW + timedelta(seconds=1),
            "idle_expires_at": _NOW + timedelta(hours=1),
            "absolute_expires_at": _NOW + timedelta(days=1),
        },
        {
            "created_at": _NOW - timedelta(days=1),
            "last_seen_at": _NOW - timedelta(minutes=1),
            "idle_expires_at": _NOW,
            "absolute_expires_at": _NOW + timedelta(days=1),
        },
        {
            "created_at": _NOW - timedelta(days=1),
            "last_seen_at": _NOW - timedelta(minutes=1),
            "idle_expires_at": _NOW + timedelta(days=2),
            "absolute_expires_at": _NOW + timedelta(days=1),
        },
    ],
)
def test_temporal_failures_precede_lock_uuid_and_uow(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    timestamps: dict[str, datetime],
) -> None:
    forged_context = _forge(
        SafeAuthenticatedSessionContext,
        user_id=_USER_ID,
        user_role="user",
        session_id=_CURRENT_ID,
        **timestamps,
    )
    material = _forge(
        _SessionMutationAuthorizationMaterial,
        authorization=_forge(
            SessionMutationAuthorizationResult,
            outcome="authorized",
            cookie_disposition="retain_cookie",
            context=forged_context,
        ),
        current_session_digest=_DIGEST,
        observed_at=_NOW,
    )
    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch, material=material, results=_successes()
    )
    result = _invoke(service, operation)
    assert result.outcome == "service_unavailable"
    assert ledger == ["guard"]
    assert gateway.requests == []
    assert factory.calls == 0


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_offset_timestamps_and_all_equality_boundaries_are_lawful(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    offset = timezone(timedelta(hours=8))
    context = _context(
        created_at=(_NOW - timedelta(minutes=1)).astimezone(offset),
        last_seen_at=_NOW.astimezone(offset),
        idle_expires_at=(_NOW + timedelta(seconds=1)).astimezone(offset),
        absolute_expires_at=(_NOW + timedelta(seconds=1)).astimezone(offset),
    )
    successes = (
        CurrentApplicationSessionRevocationResult(
            "revoked", _USER_ID, _CURRENT_ID, _NOW, "user_logout"
        ),
        OtherApplicationSessionRevocationResult(
            "revoked", _USER_ID, _TARGET_ID, _NOW, "user_revoked_session"
        ),
        AllApplicationSessionsRevocationResult("revoked", _USER_ID, _NOW, 1),
    )
    service, ledger, *_ = _configured(
        monkeypatch,
        material=_authorized_material(
            context=context, observed_at=_NOW.astimezone(offset)
        ),
        results=successes,
    )
    assert _invoke(service, operation).outcome == "revoked"
    assert ledger[0:3] == ["guard", "lock", "uuid"]


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_lock_uuid_factory_and_uow_ordinary_failures_are_precommit_without_retry(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
        uuid_value=RuntimeError("private-uuid"),
    )
    result = _invoke(service, operation)
    assert result.outcome == "service_unavailable"
    assert ledger == ["guard", "lock", "uuid"]
    assert gateway.requests == []
    assert factory.calls == 0

    service, ledger, gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
        factory_value=RuntimeError("private-factory"),
    )
    result = _invoke(service, operation)
    assert result.outcome == "service_unavailable"
    assert ledger.count("factory") == 1
    assert ledger.count("enter") == 0
    assert gateway.requests == []
    assert factory.calls == 1


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize("failure_stage", ["gateway", "call", "rollback"])
def test_uow_and_persistence_failures_close_without_retry(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    failure_stage: str,
) -> None:
    results: list[object | BaseException | None] = list(_unavailable())
    options: dict[str, BaseException] = {}
    if failure_stage == "gateway":
        options["gateway_error"] = RuntimeError("private-gateway")
    elif failure_stage == "call":
        results[{"current": 0, "other": 1, "all": 2}[operation]] = RuntimeError(
            "private-call"
        )
    else:
        options["rollback_error"] = RuntimeError("private-rollback")
    service, ledger, _gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=tuple(results),  # type: ignore[arg-type]
        uow_options=options,
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert factory.calls == 1
    assert ledger.count("factory") == 1
    assert ledger.count("enter") == 1
    assert ledger.count("exit") == 1
    assert "commit" not in ledger


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize("stage", ["commit", "close"])
def test_commit_and_postcommit_close_ambiguity_are_operation_specific(
    monkeypatch: pytest.MonkeyPatch, operation: str, stage: str
) -> None:
    options: dict[str, BaseException] = {
        "commit_error" if stage == "commit" else "exit_error": RuntimeError(
            "private-ambiguity"
        )
    }
    service, ledger, _gateway, _uow, factory, _lock = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=_successes(),
        uow_options=options,
    )
    result = _invoke(service, operation)
    expected = (
        ("service_unavailable", "retain_cookie")
        if operation == "other"
        else ("reauthentication_required", "clear_cookie")
    )
    assert (result.outcome, result.cookie_disposition) == expected
    assert ledger.count("commit") == 1
    assert ledger.count("rollback") == 0
    assert ledger.count("exit") == 1
    assert factory.calls == 1


@pytest.mark.parametrize("operation", ["current", "other", "all"])
def test_wrong_result_class_and_subclass_never_commit(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    class CurrentSubclass(CurrentApplicationSessionRevocationResult):
        pass

    malformed: list[object] = [
        object(),
        CurrentSubclass("unavailable", None, None, None, None),
    ]
    for value in malformed:
        results = list(_successes())
        results[{"current": 0, "other": 1, "all": 2}[operation]] = value
        service, ledger, *_ = _configured(
            monkeypatch,
            material=_authorized_material(),
            results=tuple(results),  # type: ignore[arg-type]
        )
        assert _invoke(service, operation).outcome == "service_unavailable"
        assert "commit" not in ledger


@pytest.mark.parametrize(
    ("operation", "malformed"),
    [
        (
            "current",
            _forge(
                CurrentApplicationSessionRevocationResult,
                outcome="revoked",
                user_id=_USER_ID,
                session_id=_TARGET_ID,
                revoked_at=_NOW,
                revocation_reason="user_logout",
            ),
        ),
        (
            "other",
            _forge(
                OtherApplicationSessionRevocationResult,
                outcome="revoked",
                user_id=_USER_ID,
                session_id=_CURRENT_ID,
                revoked_at=_NOW,
                revocation_reason="user_revoked_session",
            ),
        ),
        (
            "all",
            _forge(
                AllApplicationSessionsRevocationResult,
                outcome="revoked",
                user_id=_USER_ID,
                revoked_at=_NOW,
                revoked_count=True,
            ),
        ),
    ],
)
def test_success_parity_is_independent_and_precommit(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    malformed: object,
) -> None:
    results = list(_successes())
    results[{"current": 0, "other": 1, "all": 2}[operation]] = malformed
    service, ledger, *_ = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=tuple(results),  # type: ignore[arg-type]
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert "commit" not in ledger
    assert ledger[-1] == "exit"


@pytest.mark.parametrize(
    ("operation", "result_type", "values"),
    [
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "unknown",
                "user_id": None,
                "session_id": None,
                "revoked_at": None,
                "revocation_reason": None,
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "unavailable",
                "user_id": _USER_ID,
                "session_id": None,
                "revoked_at": None,
                "revocation_reason": None,
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _TARGET_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_logout",
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_logout",
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW + timedelta(microseconds=1),
                "revocation_reason": "user_logout",
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW,
                "revocation_reason": "wrong",
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": _StringSubclass("revoked"),
                "user_id": _USER_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_logout",
            },
        ),
        (
            "current",
            CurrentApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW,
                "revocation_reason": _StringSubclass("user_logout"),
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "unknown",
                "user_id": None,
                "session_id": None,
                "revoked_at": None,
                "revocation_reason": None,
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "unavailable",
                "user_id": None,
                "session_id": _TARGET_ID,
                "revoked_at": None,
                "revocation_reason": None,
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _TARGET_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_revoked_session",
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _CURRENT_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_revoked_session",
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW + timedelta(microseconds=1),
                "revocation_reason": "user_revoked_session",
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revocation_reason": "wrong",
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": _StringSubclass("revoked"),
                "user_id": _USER_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revocation_reason": "user_revoked_session",
            },
        ),
        (
            "other",
            OtherApplicationSessionRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "session_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revocation_reason": _StringSubclass("user_revoked_session"),
            },
        ),
        (
            "all",
            AllApplicationSessionsRevocationResult,
            {
                "outcome": "unknown",
                "user_id": None,
                "revoked_at": None,
                "revoked_count": None,
            },
        ),
        (
            "all",
            AllApplicationSessionsRevocationResult,
            {
                "outcome": "unavailable",
                "user_id": _USER_ID,
                "revoked_at": None,
                "revoked_count": None,
            },
        ),
        *[
            (
                "all",
                AllApplicationSessionsRevocationResult,
                {
                    "outcome": "revoked",
                    "user_id": _USER_ID,
                    "revoked_at": _NOW,
                    "revoked_count": count,
                },
            )
            for count in (0, 11, True, 1.0, "1")
        ],
        (
            "all",
            AllApplicationSessionsRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _TARGET_ID,
                "revoked_at": _NOW,
                "revoked_count": 1,
            },
        ),
        (
            "all",
            AllApplicationSessionsRevocationResult,
            {
                "outcome": "revoked",
                "user_id": _USER_ID,
                "revoked_at": _NOW + timedelta(microseconds=1),
                "revoked_count": 1,
            },
        ),
        (
            "all",
            AllApplicationSessionsRevocationResult,
            {
                "outcome": _StringSubclass("revoked"),
                "user_id": _USER_ID,
                "revoked_at": _NOW,
                "revoked_count": 1,
            },
        ),
    ],
)
def test_complete_persistence_projection_matrix_fails_closed_precommit(
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
    result_type: type[Any],
    values: dict[str, object],
) -> None:
    results = list(_successes())
    results[{"current": 0, "other": 1, "all": 2}[operation]] = _forge(
        result_type, **values
    )
    service, ledger, *_ = _configured(
        monkeypatch,
        material=_authorized_material(),
        results=tuple(results),  # type: ignore[arg-type]
    )
    result = _invoke(service, operation)
    assert (result.outcome, result.cookie_disposition) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert "commit" not in ledger
    assert ledger[-1] == "exit"


@pytest.mark.parametrize("operation", ["current", "other", "all"])
@pytest.mark.parametrize(
    "stage",
    [
        "guard",
        "lock",
        "uuid",
        "factory",
        "enter",
        "gateway",
        "call",
        "rollback",
        "commit",
        "close",
    ],
)
def test_non_exception_baseexceptions_propagate_at_every_boundary(
    monkeypatch: pytest.MonkeyPatch, operation: str, stage: str
) -> None:
    marker = KeyboardInterrupt()
    material: object | BaseException = _authorized_material()
    results: list[object | BaseException | None] = list(
        _unavailable() if stage == "rollback" else _successes()
    )
    options: dict[str, BaseException] = {}
    factory_value: BaseException | None = None
    uuid_value: UUID | BaseException = _EVENT_ID
    if stage == "guard":
        material = marker
    elif stage == "uuid":
        uuid_value = marker
    elif stage == "factory":
        factory_value = marker
    elif stage == "enter":
        options["enter_error"] = marker
    elif stage == "gateway":
        options["gateway_error"] = marker
    elif stage == "call":
        results[{"current": 0, "other": 1, "all": 2}[operation]] = marker
    elif stage == "rollback":
        options["rollback_error"] = marker
    elif stage == "commit":
        options["commit_error"] = marker
    else:
        options["exit_error"] = marker
    service, *_ = _configured(
        monkeypatch,
        material=material,
        results=tuple(results),  # type: ignore[arg-type]
        uow_options=options,
        factory_value=factory_value,
        uuid_value=uuid_value,
    )
    if stage == "lock":

        def fail_lock(user_id: UUID) -> int:
            del user_id
            raise marker

        monkeypatch.setattr(
            subject, "_derive_user_session_set_advisory_lock_key", fail_lock
        )
    with pytest.raises(KeyboardInterrupt):
        _invoke(service, operation)


def test_invalid_timezone_is_closed_and_private_data_never_appears(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    forged_observed = datetime(2026, 9, 3, tzinfo=_ExplodingTimezone())
    material = _forge(
        _SessionMutationAuthorizationMaterial,
        authorization=SessionMutationAuthorizationResult(
            "authorized", "retain_cookie", _context()
        ),
        current_session_digest=_DIGEST,
        observed_at=forged_observed,
    )
    service, ledger, *_ = _configured(
        monkeypatch, material=material, results=_successes()
    )
    result = service.revoke_current_session(_request())
    assert result == CurrentSessionRevocationResult(
        "service_unavailable", "retain_cookie"
    )
    captured = capsys.readouterr()
    combined = repr(service) + repr(result) + captured.out + captured.err
    assert "private-timezone-detail" not in combined
    assert _DIGEST.hex() not in combined
    assert str(_CORRELATION_ID) not in combined
    assert str(_EVENT_ID) not in combined
    assert ledger == ["guard"]


def test_module_is_framework_provider_network_environment_and_logging_free() -> None:
    source = inspect.getsource(subject).lower()
    forbidden = {
        "fastapi",
        "starlette",
        "sqlalchemy",
        "alembic",
        "os.environ",
        "getenv",
        "logging",
        "requests",
        "httpx",
        "socket",
        "auth0",
        "authentication.provider",
        "ownsessioninventoryservice",
        ".authorize(",
        ".resolve(",
    }
    assert all(item not in source for item in forbidden)
    module_path = Path(subject.__file__).resolve()
    assert module_path.name == "session_revocation.py"


def test_public_method_signatures_are_exact() -> None:
    assert str(
        inspect.signature(OwnSessionRevocationService.revoke_current_session)
    ) == (
        "(self, request: 'SessionMutationRequestMetadata') -> "
        "'CurrentSessionRevocationResult'"
    )
    assert str(inspect.signature(OwnSessionRevocationService.revoke_other_session)) == (
        "(self, request: 'SessionMutationRequestMetadata', *, target_session_id: "
        "'UUID', intent_id: 'UUID | None' = None) -> 'OtherSessionRevocationResult'"
    )
    assert str(inspect.signature(OwnSessionRevocationService.revoke_all_sessions)) == (
        "(self, request: 'SessionMutationRequestMetadata', *, "
        "intent_id: 'UUID | None' = None) -> 'AllSessionsRevocationResult'"
    )
