from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import Literal, cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.session_inventory as session_inventory
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CurrentSessionResolution,
    CurrentSessionService,
    OwnApplicationSessionSummary,
    OwnSessionInventoryResult,
    OwnSessionInventoryService,
    SafeAuthenticatedSessionContext,
    SessionHmacKeyring,
)
from game_market_intel.storage.account_records import (
    AuthenticatedApplicationSessionSummary,
)
from game_market_intel.storage.unit_of_work import (
    AuthenticatedPersistenceUnitOfWork,
)

NOW = datetime(2026, 9, 3, 12, 0, tzinfo=UTC)
USER_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
SESSION_ID = UUID("11111111-2222-3333-4444-555555555555")
OTHER_SESSION_ID = UUID("22222222-2222-3333-4444-555555555555")
CORRELATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
COOKIE = "synthetic-selected-cookie"


class _StringSubclass(str):
    pass


class _DateTimeSubclass(datetime):
    pass


class _ExplodingTimezone(tzinfo):
    def utcoffset(self, value: datetime | None) -> timedelta | None:
        raise RuntimeError("synthetic-sensitive-timezone-marker")

    def dst(self, value: datetime | None) -> timedelta | None:
        return timedelta(0)

    def tzname(self, value: datetime | None) -> str | None:
        return "synthetic"


class _Repository:
    def __init__(
        self,
        ledger: list[str],
        summaries: object,
        *,
        error: BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._summaries = summaries
        self._error = error
        self.calls: list[tuple[UUID, datetime]] = []

    def list_active_summaries(
        self,
        user_id: UUID,
        *,
        observed_at: datetime,
    ) -> tuple[AuthenticatedApplicationSessionSummary, ...]:
        self._ledger.append("repository.read")
        self.calls.append((user_id, observed_at))
        if self._error is not None:
            raise self._error
        return cast(tuple[AuthenticatedApplicationSessionSummary, ...], self._summaries)


class _UnitOfWork:
    def __init__(
        self,
        ledger: list[str],
        repository: _Repository,
        *,
        owner_user_id: object = USER_ID,
        entry_error: BaseException | None = None,
        owner_error: BaseException | None = None,
        repository_error: BaseException | None = None,
        rollback_error: BaseException | None = None,
        exit_error: BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._repository = repository
        self._owner_user_id = owner_user_id
        self._entry_error = entry_error
        self._owner_error = owner_error
        self._repository_error = repository_error
        self._rollback_error = rollback_error
        self._exit_error = exit_error
        self.commits = 0
        self.rollbacks = 0

    @property
    def owner_user_id(self) -> UUID:
        self._ledger.append("uow.owner")
        if self._owner_error is not None:
            raise self._owner_error
        return cast(UUID, self._owner_user_id)

    @property
    def application_sessions(self) -> _Repository:
        self._ledger.append("uow.repository")
        if self._repository_error is not None:
            raise self._repository_error
        return self._repository

    @property
    def users(self) -> object:
        raise AssertionError("users repository must remain inaccessible")

    @property
    def external_identities(self) -> object:
        raise AssertionError("external identities repository must remain inaccessible")

    def __enter__(self) -> _UnitOfWork:
        self._ledger.append("uow.enter")
        if self._entry_error is not None:
            raise self._entry_error
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object,
    ) -> Literal[False]:
        self._ledger.append("uow.exit")
        if self._exit_error is not None:
            raise self._exit_error
        return False

    def commit(self) -> None:
        self._ledger.append("uow.commit")
        self.commits += 1

    def rollback(self) -> None:
        self._ledger.append("uow.rollback")
        self.rollbacks += 1
        if self._rollback_error is not None:
            raise self._rollback_error


def _current_service() -> CurrentSessionService:
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="key_1", active_key_bytes=b"k" * 32),
        entropy=lambda: b"r" * 32,
    )
    return CurrentSessionService(
        codec,
        pre_auth_uow_factory=lambda: (_ for _ in ()).throw(
            AssertionError("pre-auth dependency must be monkeypatched")
        ),
        auth_uow_factory=lambda: (_ for _ in ()).throw(
            AssertionError("auth dependency must be monkeypatched")
        ),
        clock=lambda: (_ for _ in ()).throw(
            AssertionError("current-session clock must be monkeypatched")
        ),
        uuid_factory=lambda: (_ for _ in ()).throw(
            AssertionError("current-session UUID must be monkeypatched")
        ),
    )


def _context(**overrides: object) -> SafeAuthenticatedSessionContext:
    values: dict[str, object] = {
        "user_id": USER_ID,
        "user_role": "user",
        "session_id": SESSION_ID,
        "created_at": NOW - timedelta(days=1),
        "last_seen_at": NOW - timedelta(minutes=10),
        "idle_expires_at": NOW + timedelta(hours=1),
        "absolute_expires_at": NOW + timedelta(days=1),
    }
    values.update(overrides)
    return SafeAuthenticatedSessionContext(**values)  # type: ignore[arg-type]


def _resolution(
    outcome: str = "authenticated",
    *,
    context: SafeAuthenticatedSessionContext | None = None,
) -> CurrentSessionResolution:
    dispositions = {
        "anonymous": "no_cookie_action",
        "authenticated": "retain_cookie",
        "invalid_session": "clear_cookie",
        "account_unavailable": "clear_cookie",
        "deletion_pending": "clear_cookie",
        "service_unavailable": "retain_cookie",
    }
    return CurrentSessionResolution(
        outcome=outcome,  # type: ignore[arg-type]
        cookie_disposition=dispositions[outcome],  # type: ignore[arg-type]
        context=(context or _context()) if outcome == "authenticated" else None,
    )


def _storage_summary(
    session_id: UUID = SESSION_ID,
    **overrides: object,
) -> AuthenticatedApplicationSessionSummary:
    values: dict[str, object] = {
        "session_id": session_id,
        "created_at": NOW - timedelta(days=1),
        "last_seen_at": NOW - timedelta(minutes=5),
        "idle_expires_at": NOW + timedelta(hours=2),
        "absolute_expires_at": NOW + timedelta(days=1),
        "browser_family": "chrome",
        "operating_system_family": "windows",
    }
    values.update(overrides)
    return AuthenticatedApplicationSessionSummary(**values)  # type: ignore[arg-type]


def _own_summary(
    session_id: UUID = SESSION_ID,
    *,
    is_current: bool = True,
    **overrides: object,
) -> OwnApplicationSessionSummary:
    values: dict[str, object] = {
        "session_id": session_id,
        "created_at": NOW - timedelta(days=1),
        "last_seen_at": NOW - timedelta(minutes=5),
        "idle_expires_at": NOW + timedelta(hours=2),
        "absolute_expires_at": NOW + timedelta(days=1),
        "browser_family": "chrome",
        "operating_system_family": "windows",
        "is_current": is_current,
    }
    values.update(overrides)
    return OwnApplicationSessionSummary(**values)  # type: ignore[arg-type]


def _install_resolution(
    monkeypatch: pytest.MonkeyPatch,
    value: object,
    ledger: list[str],
) -> None:
    def resolve(
        _self: CurrentSessionService,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> CurrentSessionResolution:
        ledger.append("current.resolve")
        ledger.append(
            f"inputs:{session_cookie is COOKIE}:{correlation_id is CORRELATION_ID}"
        )
        if isinstance(value, BaseException):
            raise value
        return cast(CurrentSessionResolution, value)

    monkeypatch.setattr(CurrentSessionService, "resolve", resolve)


def _inventory_service(
    monkeypatch: pytest.MonkeyPatch,
    *,
    resolution: object | None = None,
    summaries: object | None = None,
    clock: Callable[[], datetime] = lambda: NOW,
    factory_error: BaseException | None = None,
    owner_user_id: object = USER_ID,
    entry_error: BaseException | None = None,
    owner_error: BaseException | None = None,
    repository_error: BaseException | None = None,
    read_error: BaseException | None = None,
    rollback_error: BaseException | None = None,
    exit_error: BaseException | None = None,
) -> tuple[OwnSessionInventoryService, list[str], _UnitOfWork, _Repository]:
    ledger: list[str] = []
    _install_resolution(monkeypatch, resolution or _resolution(), ledger)
    repository = _Repository(
        ledger,
        (_storage_summary(),) if summaries is None else summaries,
        error=read_error,
    )
    unit_of_work = _UnitOfWork(
        ledger,
        repository,
        owner_user_id=owner_user_id,
        entry_error=entry_error,
        owner_error=owner_error,
        repository_error=repository_error,
        rollback_error=rollback_error,
        exit_error=exit_error,
    )

    def recording_clock() -> datetime:
        ledger.append("inventory.clock")
        return clock()

    def factory(user_id: UUID) -> AuthenticatedPersistenceUnitOfWork:
        ledger.append("inventory.factory")
        ledger.append(f"owner-input:{user_id is USER_ID}")
        if factory_error is not None:
            raise factory_error
        return cast(AuthenticatedPersistenceUnitOfWork, unit_of_work)

    service = OwnSessionInventoryService(
        _current_service(),
        authenticated_uow_factory=factory,
        clock=recording_clock,
    )
    return service, ledger, unit_of_work, repository


def _forge_resolution(**values: object) -> CurrentSessionResolution:
    forged = object.__new__(CurrentSessionResolution)
    for name, value in values.items():
        object.__setattr__(forged, name, value)
    return forged


def test_public_surface_is_exact_and_framework_free() -> None:
    assert authentication.__all__ == [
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
    for name in (
        "AuthenticatedApplicationSessionSummary",
        "AuthenticatedPersistenceUnitOfWork",
        "ApplicationSessionBrowserFamily",
        "ApplicationSessionOperatingSystemFamily",
        "_CurrentSessionProofResolution",
        "_CurrentApplicationSessionProof",
        "_SessionBoundCsrfTokenCodec",
        "_TrustedOrigin",
        "_SessionMutationAuthorizationMaterial",
        "_validate_context",
        "_validated_storage_summary",
        "_SessionMutationAuthorizationMaterial",
        "_IssuedApplicationSessionToken",
        "_DecodedApplicationSessionToken",
        "ApplicationSessionRotationRequest",
        "ApplicationSessionRotationResult",
        "AuthPersistenceUnitOfWork",
        "SafeClientMetadata",
        "_parse_wire_token",
        "_derive_user_session_set_advisory_lock_key",
        "_derive_session_digest_advisory_lock_key",
        "CurrentSessionRevocationOutcome",
        "OtherSessionRevocationOutcome",
        "AllSessionsRevocationOutcome",
    ):
        assert not hasattr(authentication, name)
    source = inspect.getsource(session_inventory).lower()
    for forbidden in (
        "fastapi",
        "starlette",
        "sqlalchemy",
        "alembic",
        "os.environ",
        "getenv",
        "requests",
        "httpx",
        "socket",
        "logging",
        "mutation_guard",
        "_resolve_with_proof",
        "derive_session_digest",
    ):
        assert forbidden not in source


def test_public_signatures_and_record_fields_are_exact() -> None:
    assert [field.name for field in fields(OwnApplicationSessionSummary)] == [
        "session_id",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
        "browser_family",
        "operating_system_family",
        "is_current",
    ]
    assert [field.name for field in fields(OwnSessionInventoryResult)] == [
        "outcome",
        "cookie_disposition",
        "sessions",
    ]
    assert str(inspect.signature(OwnSessionInventoryService.list_active_sessions)) == (
        "(self, session_cookie: 'str | None', *, correlation_id: 'UUID') "
        "-> 'OwnSessionInventoryResult'"
    )


def test_summary_is_frozen_slotted_normalized_and_secret_safe() -> None:
    offset = timezone(timedelta(hours=8))
    summary = _own_summary(
        created_at=(NOW - timedelta(days=1)).astimezone(offset),
        last_seen_at=(NOW - timedelta(minutes=5)).astimezone(offset),
        idle_expires_at=(NOW + timedelta(hours=2)).astimezone(offset),
        absolute_expires_at=(NOW + timedelta(days=1)).astimezone(offset),
    )

    assert summary.created_at.tzinfo is UTC
    assert summary.last_seen_at.tzinfo is UTC
    assert not hasattr(summary, "__dict__")
    assert str(SESSION_ID) not in repr(summary)
    with pytest.raises(FrozenInstanceError):
        summary.is_current = False  # type: ignore[misc]


@pytest.mark.parametrize(
    ("overrides", "marker"),
    [
        ({"session_id": str(SESSION_ID)}, str(SESSION_ID)),
        ({"created_at": "2026-09-03"}, "2026-09-03"),
        ({"last_seen_at": datetime(2026, 9, 3)}, "2026-09-03"),
        (
            {"idle_expires_at": datetime(2026, 9, 3, tzinfo=_ExplodingTimezone())},
            "synthetic-sensitive-timezone-marker",
        ),
        (
            {
                "absolute_expires_at": _DateTimeSubclass(
                    2026,
                    9,
                    4,
                    tzinfo=UTC,
                )
            },
            "2026-09-04",
        ),
        ({"created_at": NOW, "last_seen_at": NOW - timedelta(seconds=1)}, "NOW"),
        ({"last_seen_at": NOW, "idle_expires_at": NOW}, "NOW"),
        (
            {
                "idle_expires_at": NOW + timedelta(days=2),
                "absolute_expires_at": NOW + timedelta(days=1),
            },
            "NOW",
        ),
        ({"browser_family": "Chrome"}, "Chrome"),
        ({"operating_system_family": "unix"}, "unix"),
        ({"is_current": 1}, "1"),
    ],
)
def test_summary_rejects_invalid_values_generically(
    overrides: dict[str, object],
    marker: str,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Own session inventory service configuration is invalid\.$",
    ) as raised:
        _own_summary(**overrides)  # type: ignore[arg-type]

    assert marker not in str(raised.value)


@pytest.mark.parametrize(
    "browser", [None, "chrome", "edge", "firefox", "safari", "other"]
)
@pytest.mark.parametrize(
    "operating_system",
    [None, "windows", "macos", "linux", "ios", "android", "other"],
)
def test_summary_accepts_exact_closed_families(
    browser: str | None,
    operating_system: str | None,
) -> None:
    assert _own_summary(
        browser_family=browser,
        operating_system_family=operating_system,
    ).is_current


def test_result_accepts_every_lawful_matrix_row_and_bounds() -> None:
    one = (_own_summary(),)
    ten = tuple(
        _own_summary(
            UUID(int=index + 1),
            is_current=index == 0,
            last_seen_at=NOW - timedelta(minutes=index + 1),
        )
        for index in range(10)
    )
    assert OwnSessionInventoryResult("available", "retain_cookie", one).sessions == one
    assert OwnSessionInventoryResult("available", "retain_cookie", ten).sessions == ten
    for outcome, disposition in (
        ("anonymous", "no_cookie_action"),
        ("invalid_session", "clear_cookie"),
        ("account_unavailable", "clear_cookie"),
        ("deletion_pending", "clear_cookie"),
        ("service_unavailable", "retain_cookie"),
    ):
        result = OwnSessionInventoryResult(outcome, disposition, ())  # type: ignore[arg-type]
        assert result.sessions == ()
        assert "sessions=" not in repr(result)


@pytest.mark.parametrize(
    ("outcome", "disposition", "sessions"),
    [
        ("available", "retain_cookie", ()),
        ("available", "clear_cookie", (_own_summary(),)),
        ("anonymous", "no_cookie_action", (_own_summary(),)),
        ("invalid_session", "retain_cookie", ()),
        ("service_unavailable", "clear_cookie", ()),
        ("unknown", "retain_cookie", ()),
        ("available", "retain_cookie", [_own_summary()]),
        ("available", "retain_cookie", (object(),)),
    ],
)
def test_result_rejects_illegal_matrix_shapes(
    outcome: object,
    disposition: object,
    sessions: object,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Own session inventory service configuration is invalid\.$",
    ):
        OwnSessionInventoryResult(outcome, disposition, sessions)  # type: ignore[arg-type]


def test_result_rejects_duplicate_missing_multiple_and_over_limit() -> None:
    duplicate = (
        _own_summary(is_current=True),
        _own_summary(is_current=False, last_seen_at=NOW - timedelta(minutes=6)),
    )
    missing = (_own_summary(is_current=False),)
    multiple = (
        _own_summary(is_current=True),
        _own_summary(
            OTHER_SESSION_ID,
            is_current=True,
            last_seen_at=NOW - timedelta(minutes=6),
        ),
    )
    eleven = tuple(
        _own_summary(
            UUID(int=index + 1),
            is_current=index == 0,
            last_seen_at=NOW - timedelta(minutes=index + 1),
        )
        for index in range(11)
    )
    for value in (duplicate, missing, multiple, eleven):
        with pytest.raises(ValueError):
            OwnSessionInventoryResult("available", "retain_cookie", value)


@pytest.mark.parametrize("dimension", ["last_seen", "created", "uuid"])
def test_result_rejects_each_misordered_dimension(dimension: str) -> None:
    first_options: dict[str, object] = {
        "last_seen_at": NOW - timedelta(minutes=5),
        "created_at": NOW - timedelta(days=1),
    }
    second_options: dict[str, object] = {
        "last_seen_at": NOW - timedelta(minutes=6),
        "created_at": NOW - timedelta(days=1),
    }
    first_id = SESSION_ID
    second_id = OTHER_SESSION_ID
    if dimension == "last_seen":
        second_options["last_seen_at"] = NOW - timedelta(minutes=4)
    elif dimension == "created":
        second_options["last_seen_at"] = first_options["last_seen_at"]
        second_options["created_at"] = NOW - timedelta(hours=12)
    else:
        second_options["last_seen_at"] = first_options["last_seen_at"]
        second_options["created_at"] = first_options["created_at"]
        first_id, second_id = OTHER_SESSION_ID, SESSION_ID
    summaries = (
        _own_summary(first_id, is_current=True, **first_options),
        _own_summary(second_id, is_current=False, **second_options),
    )

    with pytest.raises(ValueError):
        OwnSessionInventoryResult("available", "retain_cookie", summaries)


def test_constructor_is_exact_lazy_slotted_and_safe() -> None:
    calls: list[str] = []
    current = _current_service()

    def factory(_user_id: UUID) -> AuthenticatedPersistenceUnitOfWork:
        calls.append("factory")
        raise AssertionError

    def clock() -> datetime:
        calls.append("clock")
        return NOW

    service = OwnSessionInventoryService(
        current,
        authenticated_uow_factory=factory,
        clock=clock,
    )

    assert calls == []
    assert repr(service) == "OwnSessionInventoryService()"
    assert not hasattr(service, "__dict__")
    with pytest.raises(ValueError):
        OwnSessionInventoryService(
            object(),  # type: ignore[arg-type]
            authenticated_uow_factory=factory,
            clock=clock,
        )

    class _CurrentSubclass(CurrentSessionService):
        pass

    current_subclass = _CurrentSubclass(
        ApplicationSessionTokenCodec(
            SessionHmacKeyring(
                active_key_id="key_1",
                active_key_bytes=b"k" * 32,
            ),
            entropy=lambda: b"r" * 32,
        ),
        pre_auth_uow_factory=lambda: (_ for _ in ()).throw(AssertionError),
        auth_uow_factory=lambda: (_ for _ in ()).throw(AssertionError),
        clock=lambda: NOW,
        uuid_factory=lambda: CORRELATION_ID,
    )
    with pytest.raises(ValueError):
        OwnSessionInventoryService(
            current_subclass,
            authenticated_uow_factory=factory,
            clock=clock,
        )
    for invalid_factory, invalid_clock in ((None, clock), (factory, None)):
        with pytest.raises(ValueError):
            OwnSessionInventoryService(
                current,
                authenticated_uow_factory=invalid_factory,  # type: ignore[arg-type]
                clock=invalid_clock,  # type: ignore[arg-type]
            )


@pytest.mark.parametrize(
    ("cookie", "correlation"),
    [
        (_StringSubclass(COOKIE), CORRELATION_ID),
        (COOKIE, str(CORRELATION_ID)),
        (1, CORRELATION_ID),
    ],
)
def test_caller_type_failures_precede_dependencies(
    monkeypatch: pytest.MonkeyPatch,
    cookie: object,
    correlation: object,
) -> None:
    service, ledger, _, _ = _inventory_service(monkeypatch)

    with pytest.raises(
        ValueError,
        match=r"^Own session inventory service input is invalid\.$",
    ):
        service.list_active_sessions(cookie, correlation_id=correlation)  # type: ignore[arg-type]

    assert ledger == []


@pytest.mark.parametrize(
    ("outcome", "disposition"),
    [
        ("anonymous", "no_cookie_action"),
        ("invalid_session", "clear_cookie"),
        ("account_unavailable", "clear_cookie"),
        ("deletion_pending", "clear_cookie"),
        ("service_unavailable", "retain_cookie"),
    ],
)
def test_non_authenticated_mapping_has_no_inventory_work(
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
    disposition: str,
) -> None:
    service, ledger, unit_of_work, repository = _inventory_service(
        monkeypatch,
        resolution=_resolution(outcome),
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert (result.outcome, result.cookie_disposition, result.sessions) == (
        outcome,
        disposition,
        (),
    )
    assert ledger == ["current.resolve", "inputs:True:True"]
    assert unit_of_work.rollbacks == unit_of_work.commits == 0
    assert repository.calls == []


def test_authenticated_sequence_uses_one_public_resolution_clock_read_and_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, unit_of_work, repository = _inventory_service(monkeypatch)

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "available"
    assert [summary.is_current for summary in result.sessions] == [True]
    assert ledger == [
        "current.resolve",
        "inputs:True:True",
        "inventory.clock",
        "inventory.factory",
        "owner-input:True",
        "uow.enter",
        "uow.owner",
        "uow.repository",
        "repository.read",
        "uow.rollback",
        "uow.exit",
    ]
    assert unit_of_work.rollbacks == 1
    assert unit_of_work.commits == 0
    assert repository.calls == [(USER_ID, NOW)]


@pytest.mark.parametrize(
    "resolution",
    [
        object(),
        _forge_resolution(
            outcome="unknown",
            cookie_disposition="retain_cookie",
            context=None,
        ),
        _forge_resolution(
            outcome="anonymous",
            cookie_disposition="clear_cookie",
            context=None,
        ),
        _forge_resolution(
            outcome="anonymous",
            cookie_disposition="no_cookie_action",
            context=_context(),
        ),
        _forge_resolution(
            outcome="authenticated",
            cookie_disposition="retain_cookie",
            context=None,
        ),
    ],
)
def test_malformed_resolution_fails_closed_without_inventory_work(
    monkeypatch: pytest.MonkeyPatch,
    resolution: object,
) -> None:
    service, ledger, _, repository = _inventory_service(
        monkeypatch,
        resolution=resolution,
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert (result.outcome, result.cookie_disposition, result.sessions) == (
        "service_unavailable",
        "retain_cookie",
        (),
    )
    assert ledger == ["current.resolve", "inputs:True:True"]
    assert repository.calls == []


def test_forged_context_fields_fail_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    forged = object.__new__(SafeAuthenticatedSessionContext)
    for name, value in (
        ("user_id", str(USER_ID)),
        ("user_role", "user"),
        ("session_id", SESSION_ID),
        ("created_at", NOW - timedelta(days=1)),
        ("last_seen_at", NOW - timedelta(minutes=5)),
        ("idle_expires_at", NOW + timedelta(hours=1)),
        ("absolute_expires_at", NOW + timedelta(days=1)),
    ):
        object.__setattr__(forged, name, value)
    resolution = _forge_resolution(
        outcome="authenticated",
        cookie_disposition="retain_cookie",
        context=forged,
    )
    service, ledger, _, _ = _inventory_service(monkeypatch, resolution=resolution)

    assert service.list_active_sessions(
        COOKIE, correlation_id=CORRELATION_ID
    ).outcome == ("service_unavailable")
    assert ledger == ["current.resolve", "inputs:True:True"]


def test_resolve_ordinary_exception_closes_and_base_exception_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, _, _ = _inventory_service(
        monkeypatch,
        resolution=RuntimeError("synthetic-sensitive-resolution-marker"),
    )
    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)
    assert result.outcome == "service_unavailable"
    assert "synthetic-sensitive-resolution-marker" not in repr(result)
    assert ledger == ["current.resolve", "inputs:True:True"]

    service, _, _, _ = _inventory_service(
        monkeypatch,
        resolution=KeyboardInterrupt(),
    )
    with pytest.raises(KeyboardInterrupt):
        service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)


@pytest.mark.parametrize(
    "clock",
    [
        lambda: cast(datetime, "not-a-datetime"),
        lambda: datetime(2026, 9, 3),
        lambda: datetime(2026, 9, 3, tzinfo=_ExplodingTimezone()),
        lambda: (_ for _ in ()).throw(RuntimeError("synthetic-clock-marker")),
    ],
)
def test_invalid_inventory_clock_fails_before_uow(
    monkeypatch: pytest.MonkeyPatch,
    clock: Callable[[], datetime],
) -> None:
    service, ledger, _, repository = _inventory_service(monkeypatch, clock=clock)

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "service_unavailable"
    assert ledger == [
        "current.resolve",
        "inputs:True:True",
        "inventory.clock",
    ]
    assert repository.calls == []


def test_inventory_clock_base_exception_propagates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, _ = _inventory_service(
        monkeypatch,
        clock=lambda: (_ for _ in ()).throw(KeyboardInterrupt()),
    )
    with pytest.raises(KeyboardInterrupt):
        service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)


@pytest.mark.parametrize(
    "stage",
    [
        "factory",
        "enter",
        "owner",
        "owner_mismatch",
        "repository",
        "read",
        "rollback",
        "exit",
    ],
)
def test_uow_ordinary_failures_close_without_inventory_commit_or_partial_result(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    marker = RuntimeError(f"synthetic-{stage}-marker")
    factory_error: BaseException | None = None
    if stage == "factory":
        factory_error = marker
    service, ledger, unit_of_work, _ = _inventory_service(
        monkeypatch,
        factory_error=factory_error,
        owner_user_id=OTHER_SESSION_ID if stage == "owner_mismatch" else USER_ID,
        entry_error=marker if stage == "enter" else None,
        owner_error=marker if stage == "owner" else None,
        repository_error=marker if stage == "repository" else None,
        read_error=marker if stage == "read" else None,
        rollback_error=marker if stage == "rollback" else None,
        exit_error=marker if stage == "exit" else None,
    )
    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert (result.outcome, result.cookie_disposition, result.sessions) == (
        "service_unavailable",
        "retain_cookie",
        (),
    )
    assert unit_of_work.commits == 0
    assert f"synthetic-{stage}-marker" not in repr(result)
    if stage in {"owner_mismatch", "read"}:
        assert "uow.rollback" not in ledger
        assert ledger[-1] == "uow.exit"
    if stage == "rollback":
        assert unit_of_work.rollbacks == 1
        assert ledger[-1] == "uow.exit"


@pytest.mark.parametrize(
    "stage", ["factory", "enter", "owner", "repository", "read", "rollback", "exit"]
)
def test_uow_base_exceptions_propagate(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    factory_error: BaseException | None = None
    if stage == "factory":
        factory_error = KeyboardInterrupt()
    service, _, _, _ = _inventory_service(
        monkeypatch,
        factory_error=factory_error,
        entry_error=KeyboardInterrupt() if stage == "enter" else None,
        owner_error=KeyboardInterrupt() if stage == "owner" else None,
        repository_error=KeyboardInterrupt() if stage == "repository" else None,
        read_error=KeyboardInterrupt() if stage == "read" else None,
        rollback_error=KeyboardInterrupt() if stage == "rollback" else None,
        exit_error=KeyboardInterrupt() if stage == "exit" else None,
    )

    with pytest.raises(KeyboardInterrupt):
        service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)


@pytest.mark.parametrize(
    "summaries",
    [
        [],
        (),
        tuple(_storage_summary(UUID(int=index + 1)) for index in range(11)),
        (object(),),
    ],
)
def test_raw_shape_failure_is_validated_only_after_rollback_and_exit(
    monkeypatch: pytest.MonkeyPatch,
    summaries: object,
) -> None:
    service, ledger, unit_of_work, _ = _inventory_service(
        monkeypatch,
        summaries=summaries,
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "service_unavailable"
    assert unit_of_work.rollbacks == 1
    assert ledger[-2:] == ["uow.rollback", "uow.exit"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("session_id", str(SESSION_ID)),
        ("created_at", "2026-09-03"),
        ("last_seen_at", NOW + timedelta(seconds=1)),
        ("idle_expires_at", NOW),
        ("absolute_expires_at", NOW),
        ("browser_family", "Chrome"),
        ("operating_system_family", "unix"),
    ],
)
def test_raw_summary_invalid_fields_fail_closed_post_close(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: object,
) -> None:
    summary = _storage_summary()
    object.__setattr__(summary, field, value)
    service, ledger, unit_of_work, _ = _inventory_service(
        monkeypatch,
        summaries=(summary,),
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "service_unavailable"
    assert unit_of_work.rollbacks == 1
    assert ledger[-1] == "uow.exit"


def test_raw_duplicate_and_all_three_order_dimensions_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = (
        (
            _storage_summary(),
            _storage_summary(last_seen_at=NOW - timedelta(minutes=6)),
        ),
        (
            _storage_summary(),
            _storage_summary(
                OTHER_SESSION_ID,
                last_seen_at=NOW - timedelta(minutes=4),
            ),
        ),
        (
            _storage_summary(created_at=NOW - timedelta(days=1)),
            _storage_summary(
                OTHER_SESSION_ID,
                last_seen_at=NOW - timedelta(minutes=5),
                created_at=NOW - timedelta(hours=12),
            ),
        ),
        (
            _storage_summary(OTHER_SESSION_ID),
            _storage_summary(SESSION_ID),
        ),
    )
    for summaries in cases:
        service, _, unit_of_work, _ = _inventory_service(
            monkeypatch,
            summaries=summaries,
        )
        result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)
        assert result.outcome == "service_unavailable"
        assert unit_of_work.rollbacks == 1


@pytest.mark.parametrize(
    "overrides",
    [
        {"session_id": OTHER_SESSION_ID},
        {"created_at": NOW - timedelta(days=2)},
        {"absolute_expires_at": NOW + timedelta(days=2)},
        {"last_seen_at": NOW - timedelta(minutes=11)},
        {"idle_expires_at": NOW + timedelta(minutes=59)},
        {"last_seen_at": NOW + timedelta(seconds=1)},
    ],
)
def test_current_marker_and_timestamp_parity_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
    overrides: dict[str, object],
) -> None:
    service, _, unit_of_work, _ = _inventory_service(
        monkeypatch,
        summaries=(_storage_summary(**overrides),),  # type: ignore[arg-type]
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "service_unavailable"
    assert result.sessions == ()
    assert unit_of_work.rollbacks == 1


@pytest.mark.parametrize(
    ("last_seen", "idle_expires"),
    [
        (NOW - timedelta(minutes=10), NOW + timedelta(hours=1)),
        (NOW - timedelta(minutes=1), NOW + timedelta(hours=2)),
        (NOW, NOW + timedelta(hours=3)),
    ],
)
def test_lawful_current_timestamp_advance_is_bounded_by_observation(
    monkeypatch: pytest.MonkeyPatch,
    last_seen: datetime,
    idle_expires: datetime,
) -> None:
    service, _, _, _ = _inventory_service(
        monkeypatch,
        summaries=(
            _storage_summary(
                last_seen_at=last_seen,
                idle_expires_at=idle_expires,
            ),
        ),
    )

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert result.outcome == "available"
    assert result.sessions[0].last_seen_at == last_seen
    assert result.sessions[0].is_current is True


def test_safe_projection_preserves_order_and_closed_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    summaries = (
        _storage_summary(
            browser_family="edge",
            operating_system_family="macos",
        ),
        _storage_summary(
            OTHER_SESSION_ID,
            last_seen_at=NOW - timedelta(minutes=6),
            browser_family=None,
            operating_system_family=None,
        ),
    )
    service, _, _, _ = _inventory_service(monkeypatch, summaries=summaries)

    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)

    assert [summary.session_id for summary in result.sessions] == [
        SESSION_ID,
        OTHER_SESSION_ID,
    ]
    assert [summary.is_current for summary in result.sessions] == [True, False]
    assert result.sessions[0].browser_family == "edge"
    assert result.sessions[0].operating_system_family == "macos"
    assert result.sessions[1].browser_family is None
    assert result.sessions[1].operating_system_family is None


def test_privacy_safe_repr_errors_results_and_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    dependency_marker = "synthetic-private-dependency-marker"
    service, _, _, _ = _inventory_service(
        monkeypatch,
        factory_error=RuntimeError(dependency_marker),
    )
    result = service.list_active_sessions(COOKIE, correlation_id=CORRELATION_ID)
    captured = capsys.readouterr()
    rendered = " ".join(
        (
            repr(service),
            repr(result),
            captured.out,
            captured.err,
        )
    )

    for forbidden in (
        COOKIE,
        str(USER_ID),
        str(SESSION_ID),
        str(CORRELATION_ID),
        dependency_marker,
    ):
        assert forbidden not in rendered
