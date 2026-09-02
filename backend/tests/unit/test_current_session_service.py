from __future__ import annotations

from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID

import pytest

from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
    SessionHmacKeyring,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork,
    CurrentApplicationSessionTouchRequest,
    CurrentApplicationSessionTouchResult,
)
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.pre_auth import (
    PreAuthApplicationSessionProjection,
    PreAuthPersistenceUnitOfWork,
)

NOW = datetime(2026, 9, 2, 12, 0, tzinfo=UTC)
USER_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
SESSION_ID = UUID("11111111-2222-3333-4444-555555555555")
CORRELATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
EVENT_ID = UUID("99999999-8888-7777-6666-555555555555")
RAW = bytes(range(32))


class _Resolver:
    def __init__(
        self,
        ledger: list[str],
        projection: PreAuthApplicationSessionProjection | None,
        error: Exception | None = None,
    ) -> None:
        self.ledger = ledger
        self.projection = projection
        self.error = error
        self.digest: bytes | None = None

    def resolve_application_session(
        self,
        session_token_hash: bytes,
    ) -> PreAuthApplicationSessionProjection | None:
        self.ledger.append("pre_auth.resolve")
        self.digest = session_token_hash
        if self.error is not None:
            raise self.error
        return self.projection


class _PreAuthUow:
    def __init__(self, ledger: list[str], resolver: _Resolver) -> None:
        self.ledger = ledger
        self.resolver = resolver

    def __enter__(self) -> _PreAuthUow:
        self.ledger.append("pre_auth.enter")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object,
    ) -> Literal[False]:
        self.ledger.append("pre_auth.exit")
        return False


class _Gateway:
    def __init__(
        self,
        ledger: list[str],
        result: CurrentApplicationSessionTouchResult,
        error: Exception | None = None,
    ) -> None:
        self.ledger = ledger
        self.result = result
        self.error = error
        self.requests: list[CurrentApplicationSessionTouchRequest] = []

    def touch_current_application_session(
        self,
        request: CurrentApplicationSessionTouchRequest,
    ) -> CurrentApplicationSessionTouchResult:
        self.ledger.append("auth.touch")
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return self.result


class _AuthUow:
    def __init__(
        self,
        ledger: list[str],
        gateway: _Gateway,
        *,
        commit_error: Exception | None = None,
        rollback_error: Exception | None = None,
    ) -> None:
        self.ledger = ledger
        self.gateway = gateway
        self.commit_error = commit_error
        self.rollback_error = rollback_error
        self.commit_count = 0
        self.rollback_count = 0

    def __enter__(self) -> _AuthUow:
        self.ledger.append("auth.enter")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: object,
    ) -> Literal[False]:
        self.ledger.append("auth.exit")
        return False

    def commit(self) -> None:
        self.ledger.append("auth.commit")
        self.commit_count += 1
        if self.commit_error is not None:
            raise self.commit_error

    def rollback(self) -> None:
        self.ledger.append("auth.rollback")
        self.rollback_count += 1
        if self.rollback_error is not None:
            raise self.rollback_error


def _codec() -> tuple[ApplicationSessionTokenCodec, str, bytes]:
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="key_1", active_key_bytes=b"k" * 32),
        entropy=lambda: RAW,
    )
    issued = codec.issue()
    return codec, issued.wire_token, issued.session_digest


def _projection(**overrides: object) -> PreAuthApplicationSessionProjection:
    values: dict[str, object] = {
        "session_id": SESSION_ID,
        "user_id": USER_ID,
        "created_at": NOW - timedelta(days=1),
        "last_seen_at": NOW - timedelta(minutes=10),
        "idle_expires_at": NOW + timedelta(hours=1),
        "absolute_expires_at": NOW + timedelta(days=1),
        "revoked_at": None,
        "user_role": "user",
        "user_status": "active",
        "user_updated_at": NOW - timedelta(days=2),
        "user_deleted_at": None,
    }
    values.update(overrides)
    return PreAuthApplicationSessionProjection(**values)  # type: ignore[arg-type]


def _updated_result(**overrides: object) -> CurrentApplicationSessionTouchResult:
    values: dict[str, object] = {
        "outcome": "available",
        "user_id": USER_ID,
        "session_id": SESSION_ID,
        "last_seen_at": NOW,
        "idle_expires_at": NOW + timedelta(hours=12),
        "timestamps_updated": True,
    }
    values.update(overrides)
    return CurrentApplicationSessionTouchResult(**values)  # type: ignore[arg-type]


def _unavailable_result() -> CurrentApplicationSessionTouchResult:
    return CurrentApplicationSessionTouchResult(
        outcome="unavailable",
        user_id=None,
        session_id=None,
        last_seen_at=None,
        idle_expires_at=None,
        timestamps_updated=False,
    )


def _service(
    *,
    projection: PreAuthApplicationSessionProjection | None = None,
    result: CurrentApplicationSessionTouchResult | None = None,
    pre_auth_error: Exception | None = None,
    gateway_error: Exception | None = None,
    commit_error: Exception | None = None,
    rollback_error: Exception | None = None,
    clock: Callable[[], datetime] = lambda: NOW,
    uuid_factory: Callable[[], UUID] = lambda: EVENT_ID,
) -> tuple[
    CurrentSessionService,
    str,
    bytes,
    list[str],
    _Resolver,
    _AuthUow,
]:
    codec, token, digest = _codec()
    ledger: list[str] = []
    resolver = _Resolver(ledger, projection or _projection(), pre_auth_error)
    gateway = _Gateway(ledger, result or _updated_result(), gateway_error)
    auth_uow = _AuthUow(
        ledger,
        gateway,
        commit_error=commit_error,
        rollback_error=rollback_error,
    )

    def pre_auth_factory() -> _PreAuthUow:
        ledger.append("pre_auth.factory")
        return _PreAuthUow(ledger, resolver)

    def auth_factory() -> _AuthUow:
        ledger.append("auth.factory")
        return auth_uow

    def recording_clock() -> datetime:
        ledger.append("clock")
        return clock()

    def recording_uuid() -> UUID:
        ledger.append("uuid")
        return uuid_factory()

    service = CurrentSessionService(
        codec,
        pre_auth_uow_factory=cast(
            Callable[[], PreAuthPersistenceUnitOfWork], pre_auth_factory
        ),
        auth_uow_factory=cast(Callable[[], AuthPersistenceUnitOfWork], auth_factory),
        clock=recording_clock,
        uuid_factory=recording_uuid,
    )
    return service, token, digest, ledger, resolver, auth_uow


def test_construction_is_lazy_exact_and_has_safe_repr() -> None:
    codec, _token, _digest = _codec()
    calls: list[str] = []

    def pre_auth_factory() -> PreAuthPersistenceUnitOfWork:
        calls.append("pre")
        return cast(PreAuthPersistenceUnitOfWork, object())

    def auth_factory() -> AuthPersistenceUnitOfWork:
        calls.append("auth")
        return cast(AuthPersistenceUnitOfWork, object())

    def clock() -> datetime:
        calls.append("clock")
        return NOW

    def uuid_factory() -> UUID:
        calls.append("uuid")
        return EVENT_ID

    service = CurrentSessionService(
        codec,
        pre_auth_uow_factory=pre_auth_factory,
        auth_uow_factory=auth_factory,
        clock=clock,
        uuid_factory=uuid_factory,
    )

    assert calls == []
    assert repr(service) == "CurrentSessionService()"


@pytest.mark.parametrize("dependency", [None, 1, "callable", object()])
def test_constructor_rejects_noncallable_dependencies_without_invocation(
    dependency: object,
) -> None:
    codec, _token, _digest = _codec()
    with pytest.raises(
        ValueError,
        match=r"^Current session service configuration is invalid\.$",
    ):
        CurrentSessionService(
            codec,
            pre_auth_uow_factory=dependency,  # type: ignore[arg-type]
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            clock=lambda: NOW,
            uuid_factory=lambda: EVENT_ID,
        )


def test_constructor_rejects_codec_substitute() -> None:
    with pytest.raises(ValueError):
        CurrentSessionService(
            cast(ApplicationSessionTokenCodec, object()),
            pre_auth_uow_factory=lambda: cast(PreAuthPersistenceUnitOfWork, object()),
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            clock=lambda: NOW,
            uuid_factory=lambda: EVENT_ID,
        )


@pytest.mark.parametrize(
    ("cookie", "correlation_id"),
    [(123, CORRELATION_ID), (None, "not-a-uuid"), (bytearray(), CORRELATION_ID)],
)
def test_invalid_caller_input_has_zero_dependency_calls(
    cookie: object,
    correlation_id: object,
) -> None:
    service, _token, _digest, ledger, _resolver, _auth = _service()

    with pytest.raises(
        ValueError,
        match=r"^Current session service input is invalid\.$",
    ):
        service.resolve(cookie, correlation_id=correlation_id)  # type: ignore[arg-type]
    assert ledger == []


def test_missing_cookie_reads_clock_once_then_returns_zero_query_anonymous() -> None:
    service, _token, _digest, ledger, _resolver, _auth = _service()

    resolution = service.resolve(None, correlation_id=CORRELATION_ID)

    assert resolution == CurrentSessionResolution("anonymous", "no_cookie_action", None)
    assert ledger == ["clock"]


@pytest.mark.parametrize("cookie", ["", "bad", "s1.unknown." + "A" * 43])
def test_malformed_or_unknown_cookie_is_zero_query_clear(cookie: str) -> None:
    service, _token, _digest, ledger, _resolver, _auth = _service()

    resolution = service.resolve(cookie, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "invalid_session"
    assert resolution.cookie_disposition == "clear_cookie"
    assert ledger == ["clock"]


@pytest.mark.parametrize(
    "clock",
    [
        lambda: cast(datetime, "not-time"),
        lambda: datetime(2026, 9, 2),
        lambda: (_ for _ in ()).throw(RuntimeError("private")),
    ],
)
def test_clock_failure_is_closed_and_zero_query(clock: Callable[[], datetime]) -> None:
    service, token, _digest, ledger, _resolver, _auth = _service(clock=clock)

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert resolution.cookie_disposition == "retain_cookie"
    assert ledger == ["clock"]


def test_pre_auth_lookup_uses_exact_digest_and_exits_before_auth_entry() -> None:
    service, token, digest, ledger, resolver, _auth = _service()

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "authenticated"
    assert resolver.digest == digest
    assert ledger == [
        "clock",
        "pre_auth.factory",
        "pre_auth.enter",
        "pre_auth.resolve",
        "pre_auth.exit",
        "uuid",
        "auth.factory",
        "auth.enter",
        "auth.touch",
        "auth.commit",
        "auth.exit",
    ]


def test_missing_projection_is_invalid_session_without_auth_uow() -> None:
    service, token, _digest, ledger, resolver, _auth = _service()
    resolver.projection = None

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "invalid_session"
    assert ledger[-1] == "pre_auth.exit"
    assert "uuid" not in ledger and "auth.factory" not in ledger


@pytest.mark.parametrize(
    "error",
    [PersistenceUnavailableError(), RuntimeError("private dependency marker")],
)
def test_pre_auth_failure_is_service_unavailable_and_retains_cookie(
    error: Exception,
) -> None:
    service, token, _digest, ledger, _resolver, _auth = _service(pre_auth_error=error)

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert resolution.cookie_disposition == "retain_cookie"
    assert ledger[-1] == "pre_auth.exit"
    assert "auth.factory" not in ledger


@pytest.mark.parametrize(
    ("overrides", "outcome"),
    [
        ({"user_role": "operator_admin"}, "authenticated"),
        ({"user_status": "disabled"}, "account_unavailable"),
        ({"user_status": "deletion_pending"}, "deletion_pending"),
        (
            {
                "user_status": "deleted",
                "user_deleted_at": NOW - timedelta(minutes=1),
            },
            "account_unavailable",
        ),
        ({"revoked_at": NOW - timedelta(seconds=1)}, "invalid_session"),
        ({"idle_expires_at": NOW}, "invalid_session"),
        ({"absolute_expires_at": NOW, "idle_expires_at": NOW}, "invalid_session"),
    ],
)
def test_closed_account_and_session_state_matrix(
    overrides: dict[str, object],
    outcome: str,
) -> None:
    service, token, _digest, ledger, _resolver, _auth = _service(
        projection=_projection(**overrides)
    )

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == outcome
    if outcome != "authenticated":
        assert resolution.cookie_disposition == "clear_cookie"
        assert "uuid" not in ledger and "auth.factory" not in ledger


@pytest.mark.parametrize(
    "overrides",
    [
        {"last_seen_at": NOW + timedelta(seconds=1)},
        {"user_updated_at": NOW + timedelta(seconds=1)},
        {"idle_expires_at": NOW + timedelta(days=2)},
        {"user_status": "deleted", "user_deleted_at": None},
        {"user_status": "active", "user_deleted_at": NOW},
    ],
)
def test_impossible_projection_is_service_unavailable_without_touch(
    overrides: dict[str, object],
) -> None:
    service, token, _digest, ledger, _resolver, _auth = _service(
        projection=_projection(**overrides)
    )

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert resolution.cookie_disposition == "retain_cookie"
    assert "auth.factory" not in ledger


def test_unknown_role_status_and_naive_timestamps_fail_independent_validation() -> None:
    for name, value in (
        ("user_role", "root"),
        ("user_status", "unknown"),
        ("last_seen_at", datetime(2026, 9, 2, 11, 0)),
    ):
        projection = _projection()
        object.__setattr__(projection, name, value)
        service, token, _digest, ledger, _resolver, _auth = _service(
            projection=projection
        )

        assert service.resolve(token, correlation_id=CORRELATION_ID).outcome == (
            "service_unavailable"
        )
        assert "auth.factory" not in ledger


def test_success_builds_exact_touch_request_commits_once_and_safe_context() -> None:
    service, token, digest, _ledger, _resolver, auth_uow = _service()

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "authenticated"
    assert resolution.cookie_disposition == "retain_cookie"
    assert resolution.context is not None
    assert resolution.context.user_id == USER_ID
    assert resolution.context.session_id == SESSION_ID
    assert resolution.context.last_seen_at == NOW
    assert resolution.context.idle_expires_at == NOW + timedelta(hours=12)
    assert auth_uow.commit_count == 1 and auth_uow.rollback_count == 0
    [request] = auth_uow.gateway.requests
    assert request == CurrentApplicationSessionTouchRequest(
        expected_user_id=USER_ID,
        current_session_id=SESSION_ID,
        current_session_token_hash=digest,
        user_session_set_lock_key=-1051505432071356339,
        observed_at=NOW,
        session_touched_event_id=EVENT_ID,
        correlation_id=CORRELATION_ID,
    )
    assert token not in repr(request)


def test_operator_context_and_absolute_idle_ceiling() -> None:
    absolute = NOW + timedelta(hours=2)
    service, token, _digest, _ledger, _resolver, _auth = _service(
        projection=_projection(
            user_role="operator_admin",
            absolute_expires_at=absolute,
        ),
        result=_updated_result(idle_expires_at=absolute),
    )

    context = service.resolve(token, correlation_id=CORRELATION_ID).context

    assert context is not None
    assert context.user_role == "operator_admin"
    assert context.idle_expires_at == absolute


def test_coalesced_concurrent_touch_commits_returned_timestamps() -> None:
    advanced = NOW - timedelta(minutes=1)
    idle = NOW + timedelta(hours=3)
    result = _updated_result(
        last_seen_at=advanced,
        idle_expires_at=idle,
        timestamps_updated=False,
    )
    service, token, _digest, _ledger, _resolver, auth_uow = _service(result=result)

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "authenticated"
    assert resolution.context is not None
    assert resolution.context.last_seen_at == advanced
    assert resolution.context.idle_expires_at == idle
    assert auth_uow.commit_count == 1 and auth_uow.rollback_count == 0


def test_unavailable_touch_rolls_back_once_and_clears_cookie() -> None:
    service, token, _digest, ledger, _resolver, auth_uow = _service(
        result=_unavailable_result()
    )

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "invalid_session"
    assert resolution.cookie_disposition == "clear_cookie"
    assert auth_uow.rollback_count == 1 and auth_uow.commit_count == 0
    assert ledger[-2:] == ["auth.rollback", "auth.exit"]


@pytest.mark.parametrize(
    "result",
    [
        _updated_result(user_id=UUID(int=1)),
        _updated_result(session_id=UUID(int=2)),
        _updated_result(last_seen_at=NOW - timedelta(seconds=1)),
        _updated_result(idle_expires_at=NOW + timedelta(hours=11)),
        _updated_result(idle_expires_at=NOW + timedelta(days=2)),
        _updated_result(
            last_seen_at=NOW - timedelta(minutes=6),
            timestamps_updated=False,
        ),
    ],
)
def test_invalid_touch_projection_rolls_back_on_exit_and_fails_closed(
    result: CurrentApplicationSessionTouchResult,
) -> None:
    service, token, _digest, ledger, _resolver, auth_uow = _service(result=result)

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert resolution.cookie_disposition == "retain_cookie"
    assert auth_uow.commit_count == auth_uow.rollback_count == 0
    assert ledger[-1] == "auth.exit"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"gateway_error": PersistenceUnavailableError()},
        {"gateway_error": RuntimeError("private gateway marker")},
        {"commit_error": PersistenceUnavailableError()},
        {
            "rollback_error": PersistenceUnavailableError(),
            "result": _unavailable_result(),
        },
    ],
)
def test_touch_dependency_and_terminal_failures_are_service_unavailable(
    kwargs: dict[str, object],
) -> None:
    service, token, _digest, _ledger, _resolver, _auth = _service(**kwargs)  # type: ignore[arg-type]

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert resolution.context is None


@pytest.mark.parametrize(
    "uuid_factory",
    [
        lambda: cast(UUID, "not-a-uuid"),
        lambda: (_ for _ in ()).throw(RuntimeError("private")),
    ],
)
def test_event_uuid_failure_occurs_before_auth_uow(
    uuid_factory: Callable[[], UUID],
) -> None:
    service, token, _digest, ledger, _resolver, _auth = _service(
        uuid_factory=uuid_factory
    )

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)

    assert resolution.outcome == "service_unavailable"
    assert ledger[-1] == "uuid"
    assert "auth.factory" not in ledger


def test_safe_context_shape_normalizes_utc_and_hides_identifiers() -> None:
    context = SafeAuthenticatedSessionContext(
        user_id=USER_ID,
        user_role="user",
        session_id=SESSION_ID,
        created_at=NOW - timedelta(days=1),
        last_seen_at=NOW,
        idle_expires_at=NOW + timedelta(hours=1),
        absolute_expires_at=NOW + timedelta(days=1),
    )

    assert tuple(item.name for item in fields(type(context))) == (
        "user_id",
        "user_role",
        "session_id",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
    )
    assert str(USER_ID) not in repr(context)
    assert str(SESSION_ID) not in repr(context)
    assert not hasattr(context, "__dict__")
    with pytest.raises(FrozenInstanceError):
        context.user_role = "operator_admin"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("outcome", "disposition", "has_context"),
    [
        ("anonymous", "no_cookie_action", False),
        ("authenticated", "retain_cookie", True),
        ("invalid_session", "clear_cookie", False),
        ("account_unavailable", "clear_cookie", False),
        ("deletion_pending", "clear_cookie", False),
        ("service_unavailable", "retain_cookie", False),
    ],
)
def test_result_invariant_mapping_is_exact(
    outcome: str,
    disposition: str,
    has_context: bool,
) -> None:
    context = SafeAuthenticatedSessionContext(
        USER_ID,
        "user",
        SESSION_ID,
        NOW - timedelta(days=1),
        NOW,
        NOW + timedelta(hours=1),
        NOW + timedelta(days=1),
    )
    value = CurrentSessionResolution(
        outcome,  # type: ignore[arg-type]
        disposition,  # type: ignore[arg-type]
        context if has_context else None,
    )
    assert (value.context is not None) is has_context


@pytest.mark.parametrize(
    ("outcome", "disposition", "context"),
    [
        ("anonymous", "retain_cookie", None),
        ("authenticated", "retain_cookie", None),
        ("invalid_session", "clear_cookie", object()),
        ("service_unavailable", "clear_cookie", None),
        ("unknown", "retain_cookie", None),
    ],
)
def test_invalid_result_combinations_are_rejected_generically(
    outcome: object,
    disposition: object,
    context: object,
) -> None:
    with pytest.raises(ValueError, match="configuration is invalid"):
        CurrentSessionResolution(outcome, disposition, context)  # type: ignore[arg-type]


def test_resolution_repr_and_service_state_never_retain_secrets_or_proof() -> None:
    service, token, digest, _ledger, _resolver, _auth = _service()

    resolution = service.resolve(token, correlation_id=CORRELATION_ID)
    rendered = repr(resolution) + repr(service)

    assert token not in rendered
    assert digest.hex() not in rendered
    assert "key_1" not in rendered
    assert not hasattr(service, "proof")
    assert not hasattr(service, "last_proof")
