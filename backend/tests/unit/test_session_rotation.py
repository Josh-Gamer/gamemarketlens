from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta
from types import TracebackType
from typing import Literal, cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.csrf as csrf
import game_market_intel.authentication.mutation_guard as mutation_guard
import game_market_intel.authentication.session_rotation as session_rotation
import game_market_intel.authentication.session_security as session_security
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CookieDisposition,
    CsrfHmacKeyring,
    CurrentSessionRotationResult,
    CurrentSessionRotationService,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
    SafeBrowserClientMetadata,
    SessionCredentialReplacementIntent,
    SessionHmacKeyring,
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationRequestMetadata,
)
from game_market_intel.storage.account_records import (
    ApplicationSessionBrowserFamily,
    ApplicationSessionOperatingSystemFamily,
)
from game_market_intel.storage.auth import (
    ApplicationSessionRotationRequest,
    ApplicationSessionRotationResult,
    AuthPersistenceGateway,
    AuthPersistenceUnitOfWork,
)
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork

NOW = datetime(2026, 9, 3, 12, 0, tzinfo=UTC)
USER_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
SESSION_ID = UUID("11111111-2222-3333-4444-555555555555")
CORRELATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
EVENT_ID = UUID("12345678-1234-5678-1234-567812345678")
SESSION_KEY = b"s" * 32
CSRF_KEY = b"c" * 32
NEW_RAW = b"n" * 32
OLD_DIGEST = b"o" * 32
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


class _StringSubclass(str):
    pass


def _context(
    *,
    created_at: datetime = NOW - timedelta(days=1),
    last_seen_at: datetime = NOW,
    idle_expires_at: datetime = NOW + timedelta(hours=1),
    absolute_expires_at: datetime = NOW + timedelta(days=1),
) -> SafeAuthenticatedSessionContext:
    return SafeAuthenticatedSessionContext(
        user_id=USER_ID,
        user_role="user",
        session_id=SESSION_ID,
        created_at=created_at,
        last_seen_at=last_seen_at,
        idle_expires_at=idle_expires_at,
        absolute_expires_at=absolute_expires_at,
    )


def _request() -> SessionMutationRequestMetadata:
    return SessionMutationRequestMetadata(
        method="POST",
        origin="https://app.example.test",
        referer=None,
        sec_fetch_site="same-origin",
        content_type="application/json",
        csrf_token="c1.csrf_1.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        session_cookie="s1.session_1.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        correlation_id=CORRELATION_ID,
    )


def _codec(
    ledger: list[str] | None = None,
    *,
    raw: bytes = NEW_RAW,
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


def _current(codec: ApplicationSessionTokenCodec) -> CurrentSessionService:
    def pre_auth_factory() -> PreAuthPersistenceUnitOfWork:
        raise AssertionError("pre-auth must not run")

    def auth_factory() -> AuthPersistenceUnitOfWork:
        raise AssertionError("current-session auth UoW must not run")

    return CurrentSessionService(
        codec,
        pre_auth_uow_factory=pre_auth_factory,
        auth_uow_factory=auth_factory,
        clock=lambda: (_ for _ in ()).throw(AssertionError("clock must not run")),
        uuid_factory=lambda: (_ for _ in ()).throw(AssertionError("UUID must not run")),
    )


def _guard(codec: ApplicationSessionTokenCodec) -> SessionMutationGuard:
    return SessionMutationGuard(
        _current(codec),
        csrf_keyring=CsrfHmacKeyring(
            active_key_id="csrf_1",
            active_key_bytes=CSRF_KEY,
        ),
        expected_origin="https://app.example.test",
        clock=lambda: (_ for _ in ()).throw(AssertionError("clock must not run")),
    )


def _authorization_material(
    outcome: str = "authorized",
    *,
    context: SafeAuthenticatedSessionContext | None = None,
    observed_at: datetime = NOW,
) -> mutation_guard._SessionMutationAuthorizationMaterial:
    dispositions = {
        "not_applicable": "no_cookie_action",
        "authorized": "retain_cookie",
        "rejected": "no_cookie_action",
        "anonymous": "no_cookie_action",
        "invalid_session": "clear_cookie",
        "account_unavailable": "clear_cookie",
        "deletion_pending": "clear_cookie",
        "service_unavailable": "retain_cookie",
    }
    authorization = SessionMutationAuthorizationResult(
        cast(mutation_guard.SessionMutationOutcome, outcome),
        cast(CookieDisposition, dispositions[outcome]),
        (context or _context()) if outcome == "authorized" else None,
    )
    return mutation_guard._SessionMutationAuthorizationMaterial(
        authorization,
        OLD_DIGEST if outcome == "authorized" else None,
        observed_at if outcome == "authorized" else None,
    )


class _Gateway:
    def __init__(
        self,
        ledger: list[str],
        result_factory: Callable[
            [ApplicationSessionRotationRequest],
            object,
        ],
    ) -> None:
        self._ledger = ledger
        self._result_factory = result_factory
        self.requests: list[ApplicationSessionRotationRequest] = []

    def rotate_application_session(
        self,
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult:
        self._ledger.append("rotate")
        self.requests.append(request)
        return cast(ApplicationSessionRotationResult, self._result_factory(request))


class _UnitOfWork:
    def __init__(
        self,
        ledger: list[str],
        gateway: _Gateway,
        *,
        commit_error: Exception | BaseException | None = None,
        rollback_error: Exception | BaseException | None = None,
        close_error: Exception | BaseException | None = None,
    ) -> None:
        self._ledger = ledger
        self._gateway = gateway
        self._commit_error = commit_error
        self._rollback_error = rollback_error
        self._close_error = close_error
        self.gateway_accesses = 0
        self.commits = 0
        self.rollbacks = 0

    @property
    def gateway(self) -> AuthPersistenceGateway:
        self._ledger.append("gateway")
        self.gateway_accesses += 1
        return cast(AuthPersistenceGateway, self._gateway)

    def __enter__(self) -> _UnitOfWork:
        self._ledger.append("enter")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        del exc_type, exc_value, traceback
        self._ledger.append("exit")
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


def _rotated(
    request: ApplicationSessionRotationRequest,
) -> ApplicationSessionRotationResult:
    return ApplicationSessionRotationResult(
        "rotated",
        request.expected_user_id,
        request.current_session_id,
        request.observed_at,
        min(request.observed_at + timedelta(hours=12), _context().absolute_expires_at),
        _context().absolute_expires_at,
        1,
    )


def _unavailable(
    _request_value: ApplicationSessionRotationRequest,
) -> ApplicationSessionRotationResult:
    return ApplicationSessionRotationResult(
        "unavailable",
        None,
        None,
        None,
        None,
        None,
        None,
    )


def _install_material(
    monkeypatch: pytest.MonkeyPatch,
    material: object,
    ledger: list[str],
) -> None:
    def authorize(
        _self: SessionMutationGuard,
        _request_value: SessionMutationRequestMetadata,
    ) -> mutation_guard._SessionMutationAuthorizationMaterial:
        ledger.append("guard")
        if isinstance(material, BaseException):
            raise material
        return cast(mutation_guard._SessionMutationAuthorizationMaterial, material)

    monkeypatch.setattr(
        SessionMutationGuard,
        "_authorize_with_mutation_material",
        authorize,
    )


def _service(
    monkeypatch: pytest.MonkeyPatch,
    *,
    result_factory: Callable[[ApplicationSessionRotationRequest], object] = _rotated,
    material: object | None = None,
    commit_error: Exception | BaseException | None = None,
    rollback_error: Exception | BaseException | None = None,
    close_error: Exception | BaseException | None = None,
) -> tuple[
    CurrentSessionRotationService,
    list[str],
    _UnitOfWork,
    _Gateway,
    ApplicationSessionTokenCodec,
]:
    ledger: list[str] = []
    codec = _codec(ledger)
    guard = _guard(codec)
    _install_material(
        monkeypatch,
        _authorization_material() if material is None else material,
        ledger,
    )
    gateway = _Gateway(ledger, result_factory)
    unit_of_work = _UnitOfWork(
        ledger,
        gateway,
        commit_error=commit_error,
        rollback_error=rollback_error,
        close_error=close_error,
    )

    def factory() -> AuthPersistenceUnitOfWork:
        ledger.append("factory")
        return cast(AuthPersistenceUnitOfWork, unit_of_work)

    def uuid_factory() -> UUID:
        ledger.append("uuid")
        return EVENT_ID

    service = CurrentSessionRotationService(
        guard,
        token_codec=codec,
        auth_uow_factory=factory,
        uuid_factory=uuid_factory,
    )
    return service, ledger, unit_of_work, gateway, codec


def test_package_surface_is_exact_ordered_and_private_names_are_hidden() -> None:
    assert authentication.__all__ == EXPECTED_EXPORTS
    for name in (
        "_SessionMutationAuthorizationMaterial",
        "_CurrentSessionProofResolution",
        "_CurrentApplicationSessionProof",
        "_IssuedApplicationSessionToken",
        "_DecodedApplicationSessionToken",
        "_SessionBoundCsrfTokenCodec",
        "_TrustedOrigin",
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


@pytest.mark.parametrize(
    ("browser", "operating_system"),
    [
        (None, None),
        ("chrome", "windows"),
        ("edge", "macos"),
        ("firefox", "linux"),
        ("safari", "ios"),
        ("other", "android"),
        ("other", "other"),
    ],
)
def test_safe_browser_metadata_is_exact_frozen_slotted_and_closed(
    browser: str | None,
    operating_system: str | None,
) -> None:
    value = SafeBrowserClientMetadata(
        cast(ApplicationSessionBrowserFamily | None, browser),
        cast(
            ApplicationSessionOperatingSystemFamily | None,
            operating_system,
        ),
    )
    assert tuple(item.name for item in fields(value)) == (
        "browser_family",
        "operating_system_family",
    )
    assert not hasattr(value, "__dict__")
    with pytest.raises(FrozenInstanceError):
        value.browser_family = None  # type: ignore[misc]


@pytest.mark.parametrize(
    "value",
    ["", "Chrome", "chromium", "unknown", _StringSubclass("chrome"), {}, object()],
)
def test_safe_browser_metadata_rejects_noncanonical_values_generically(
    value: object,
) -> None:
    with pytest.raises(ValueError) as browser_error:
        SafeBrowserClientMetadata(value, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError) as os_error:
        SafeBrowserClientMetadata(None, value)  # type: ignore[arg-type]
    assert str(browser_error.value) == "Safe browser client metadata is invalid."
    assert str(os_error.value) == "Safe browser client metadata is invalid."
    assert repr(value) not in str(browser_error.value)


def test_metadata_and_rotation_modules_have_no_forbidden_runtime_coupling() -> None:
    metadata_source = inspect.getsource(
        authentication.session_client_metadata
        if hasattr(authentication, "session_client_metadata")
        else __import__(
            "game_market_intel.authentication.session_client_metadata",
            fromlist=["SafeBrowserClientMetadata"],
        )
    ).lower()
    rotation_source = inspect.getsource(session_rotation).lower()
    for source in (metadata_source, rotation_source):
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
        ):
            assert forbidden not in source


def _canonical_credentials() -> tuple[str, str]:
    issued = _codec().issue()
    proof = session_security._CurrentApplicationSessionProof(
        key_id=issued.key_id,
        raw_session_bytes=issued.raw_session_bytes,
        session_digest=issued.session_digest,
        context=_context(),
    )
    csrf_token = csrf._SessionBoundCsrfTokenCodec(
        CsrfHmacKeyring(active_key_id="csrf_1", active_key_bytes=CSRF_KEY)
    ).issue(proof)
    return issued.wire_token, csrf_token


def test_replacement_intent_is_exact_frozen_slotted_and_secret_suppressed() -> None:
    session_token, csrf_token = _canonical_credentials()
    intent = SessionCredentialReplacementIntent(session_token, csrf_token)
    assert tuple(item.name for item in fields(intent)) == (
        "session_cookie_value",
        "csrf_token",
    )
    assert repr(intent) == "SessionCredentialReplacementIntent()"
    assert session_token not in repr(intent)
    assert csrf_token not in repr(intent)
    assert not hasattr(intent, "__dict__")
    with pytest.raises(FrozenInstanceError):
        intent.csrf_token = csrf_token  # type: ignore[misc]


@pytest.mark.parametrize("key_id", ["a", "A_0123456789-bcd"])
def test_replacement_intent_accepts_canonical_minimum_and_maximum_key_ids(
    key_id: str,
) -> None:
    session_codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(
            active_key_id=key_id,
            active_key_bytes=SESSION_KEY,
        ),
        entropy=lambda: NEW_RAW,
    )
    issued = session_codec.issue()
    proof = session_security._CurrentApplicationSessionProof(
        key_id=issued.key_id,
        raw_session_bytes=issued.raw_session_bytes,
        session_digest=issued.session_digest,
        context=_context(),
    )
    csrf_token = csrf._SessionBoundCsrfTokenCodec(
        CsrfHmacKeyring(active_key_id=key_id, active_key_bytes=CSRF_KEY)
    ).issue(proof)

    intent = SessionCredentialReplacementIntent(issued.wire_token, csrf_token)

    assert intent.session_cookie_value == issued.wire_token
    assert intent.csrf_token == csrf_token


@pytest.mark.parametrize(
    ("field", "invalid"),
    [
        (
            "session_cookie_value",
            "s1.key.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB",
        ),
        (
            "csrf_token",
            "c1.key.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB",
        ),
        (
            "session_cookie_value",
            "s1.bad!.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        ),
        (
            "csrf_token",
            "c1.bad!.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        ),
        (
            "session_cookie_value",
            "s1.key.extra.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        ),
        (
            "csrf_token",
            "c1.key.extra.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        ),
    ],
)
def test_replacement_intent_rejects_noncanonical_payload_key_and_component_count(
    field: str,
    invalid: str,
) -> None:
    session_token, csrf_token = _canonical_credentials()
    values = {
        "session_cookie_value": session_token,
        "csrf_token": csrf_token,
    }
    values[field] = invalid

    with pytest.raises(ValueError) as raised:
        SessionCredentialReplacementIntent(**values)

    assert str(raised.value) == "Session credential replacement intent is invalid."
    assert invalid not in str(raised.value)


@pytest.mark.parametrize(
    "field",
    ["session_cookie_value", "csrf_token"],
)
@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "x1.key.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        "s1.key.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "s1..AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
        _StringSubclass("s1.key.AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"),
    ],
)
def test_replacement_intent_rejects_malformed_or_wrong_version_generically(
    field: str,
    invalid: str,
) -> None:
    session_token, csrf_token = _canonical_credentials()
    values = {
        "session_cookie_value": session_token,
        "csrf_token": csrf_token,
    }
    values[field] = invalid
    with pytest.raises(ValueError) as raised:
        SessionCredentialReplacementIntent(**values)
    assert str(raised.value) == "Session credential replacement intent is invalid."
    if invalid:
        assert invalid not in str(raised.value)


@pytest.mark.parametrize(
    ("outcome", "cookie_action", "has_values"),
    [
        ("not_applicable", "no_cookie_action", False),
        ("rotated", "replace_cookie", True),
        ("rejected", "no_cookie_action", False),
        ("rejected", "retain_cookie", False),
        ("anonymous", "no_cookie_action", False),
        ("invalid_session", "clear_cookie", False),
        ("account_unavailable", "clear_cookie", False),
        ("deletion_pending", "clear_cookie", False),
        ("service_unavailable", "retain_cookie", False),
        ("reauthentication_required", "clear_cookie", False),
    ],
)
def test_rotation_result_accepts_only_the_lawful_matrix(
    outcome: str,
    cookie_action: str,
    has_values: bool,
) -> None:
    session_token, csrf_token = _canonical_credentials()
    context = _context() if has_values else None
    intent = (
        SessionCredentialReplacementIntent(session_token, csrf_token)
        if has_values
        else None
    )
    result = CurrentSessionRotationResult(
        cast(session_rotation.CurrentSessionRotationOutcome, outcome),
        cast(session_rotation.CurrentSessionRotationCookieAction, cookie_action),
        context,
        intent,
    )
    assert tuple(item.name for item in fields(result)) == (
        "outcome",
        "cookie_action",
        "context",
        "replacement_intent",
    )
    rendered = repr(result)
    assert "context=" not in rendered
    assert "replacement_intent=" not in rendered
    assert "rotation_counter" not in rendered


@pytest.mark.parametrize(
    ("outcome", "cookie_action", "with_context", "with_intent"),
    [
        ("rotated", "retain_cookie", True, True),
        ("rotated", "replace_cookie", False, True),
        ("rotated", "replace_cookie", True, False),
        ("service_unavailable", "clear_cookie", False, False),
        ("reauthentication_required", "retain_cookie", False, False),
        ("invalid_session", "retain_cookie", False, False),
        ("anonymous", "no_cookie_action", True, False),
        ("rejected", "no_cookie_action", False, True),
    ],
)
def test_rotation_result_rejects_illegal_combinations(
    outcome: str,
    cookie_action: str,
    with_context: bool,
    with_intent: bool,
) -> None:
    session_token, csrf_token = _canonical_credentials()
    with pytest.raises(ValueError) as raised:
        CurrentSessionRotationResult(
            cast(session_rotation.CurrentSessionRotationOutcome, outcome),
            cast(session_rotation.CurrentSessionRotationCookieAction, cookie_action),
            _context() if with_context else None,
            SessionCredentialReplacementIntent(session_token, csrf_token)
            if with_intent
            else None,
        )
    assert str(raised.value) == "Current session rotation result is invalid."


def test_constructor_requires_exact_dependencies_and_is_lazy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    codec = _codec()
    guard = _guard(codec)
    calls: list[ApplicationSessionTokenCodec] = []

    def predicate(
        _self: SessionMutationGuard,
        candidate: ApplicationSessionTokenCodec,
    ) -> bool:
        calls.append(candidate)
        return True

    monkeypatch.setattr(SessionMutationGuard, "_uses_session_token_codec", predicate)
    service = CurrentSessionRotationService(
        guard,
        token_codec=codec,
        auth_uow_factory=lambda: (_ for _ in ()).throw(AssertionError()),
        uuid_factory=lambda: (_ for _ in ()).throw(AssertionError()),
    )
    assert calls == [codec]
    assert repr(service) == "CurrentSessionRotationService()"
    assert not hasattr(service, "__dict__")


def test_constructor_rejects_distinct_equivalent_codec_and_invalid_predicate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    codec = _codec()
    guard = _guard(codec)
    other = _codec()
    with pytest.raises(ValueError):
        CurrentSessionRotationService(
            guard,
            token_codec=other,
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            uuid_factory=lambda: EVENT_ID,
        )

    monkeypatch.setattr(
        SessionMutationGuard,
        "_uses_session_token_codec",
        lambda *_args: cast(bool, 1),
    )
    with pytest.raises(ValueError) as non_bool:
        CurrentSessionRotationService(
            guard,
            token_codec=codec,
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            uuid_factory=lambda: EVENT_ID,
        )
    assert str(non_bool.value) == (
        "Current session rotation service configuration is invalid."
    )

    def fail(*_args: object) -> bool:
        raise RuntimeError("private dependency marker")

    monkeypatch.setattr(SessionMutationGuard, "_uses_session_token_codec", fail)
    with pytest.raises(ValueError) as failed:
        CurrentSessionRotationService(
            guard,
            token_codec=codec,
            auth_uow_factory=lambda: cast(AuthPersistenceUnitOfWork, object()),
            uuid_factory=lambda: EVENT_ID,
        )
    assert "private" not in str(failed.value).lower()


@pytest.mark.parametrize("bad", [object(), None, _StringSubclass("x")])
def test_method_exact_type_failures_precede_all_dependencies(
    monkeypatch: pytest.MonkeyPatch,
    bad: object,
) -> None:
    service, ledger, _, _, _ = _service(monkeypatch)
    with pytest.raises(ValueError):
        service.rotate_current_session(
            bad,  # type: ignore[arg-type]
            client_metadata=SafeBrowserClientMetadata(None, None),
        )
    with pytest.raises(ValueError):
        service.rotate_current_session(
            _request(),
            client_metadata=bad,  # type: ignore[arg-type]
        )
    assert ledger == []


def test_forged_metadata_fails_before_guard_uuid_token_or_uow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, _, _, _ = _service(monkeypatch)
    forged = object.__new__(SafeBrowserClientMetadata)
    object.__setattr__(forged, "browser_family", "raw-user-agent")
    object.__setattr__(forged, "operating_system_family", None)
    result = service.rotate_current_session(_request(), client_metadata=forged)
    assert (result.outcome, result.cookie_action) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert ledger == []


@pytest.mark.parametrize(
    ("outcome", "disposition"),
    [
        ("not_applicable", "no_cookie_action"),
        ("rejected", "no_cookie_action"),
        ("anonymous", "no_cookie_action"),
        ("invalid_session", "clear_cookie"),
        ("account_unavailable", "clear_cookie"),
        ("deletion_pending", "clear_cookie"),
        ("service_unavailable", "retain_cookie"),
    ],
)
def test_every_non_authorized_guard_result_maps_without_credential_or_uow_work(
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
    disposition: str,
) -> None:
    service, ledger, _, _, _ = _service(
        monkeypatch,
        material=_authorization_material(outcome),
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == (outcome, disposition)
    assert result.context is None
    assert result.replacement_intent is None
    assert ledger == ["guard"]


def test_post_auth_rejection_retains_without_credential_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    material = _authorization_material("rejected")
    retained = object.__new__(SessionMutationAuthorizationResult)
    object.__setattr__(retained, "outcome", "rejected")
    object.__setattr__(retained, "cookie_disposition", "retain_cookie")
    object.__setattr__(retained, "context", None)
    object.__setattr__(material, "authorization", retained)
    service, ledger, _, _, _ = _service(monkeypatch, material=material)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == ("rejected", "retain_cookie")
    assert ledger == ["guard"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("last_seen_at", NOW + timedelta(seconds=1)),
        ("idle_expires_at", NOW),
        ("absolute_expires_at", NOW - timedelta(seconds=1)),
    ],
)
def test_temporal_failure_precedes_uuid_token_and_uow(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: datetime,
) -> None:
    context = _context()
    object.__setattr__(context, field, value)
    material = _authorization_material(context=context)
    service, ledger, _, _, _ = _service(monkeypatch, material=material)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert ledger == ["guard"]


def test_successful_rotation_builds_exact_request_and_orders_one_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, unit_of_work, gateway, _ = _service(monkeypatch)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata("edge", "windows"),
    )
    assert (result.outcome, result.cookie_action) == ("rotated", "replace_cookie")
    assert result.context == SafeAuthenticatedSessionContext(
        user_id=USER_ID,
        user_role="user",
        session_id=SESSION_ID,
        created_at=NOW - timedelta(days=1),
        last_seen_at=NOW,
        idle_expires_at=NOW + timedelta(hours=12),
        absolute_expires_at=NOW + timedelta(days=1),
        credential_digest=gateway.requests[0].new_session_token_hash,
    )
    assert type(result.replacement_intent) is SessionCredentialReplacementIntent
    assert ledger == [
        "guard",
        "uuid",
        "token",
        "factory",
        "enter",
        "gateway",
        "rotate",
        "commit",
        "exit",
    ]
    assert unit_of_work.gateway_accesses == 1
    assert unit_of_work.commits == 1
    assert unit_of_work.rollbacks == 0
    assert len(gateway.requests) == 1
    request = gateway.requests[0]
    assert request.expected_user_id == USER_ID
    assert request.current_session_id == SESSION_ID
    assert request.current_session_token_hash == OLD_DIGEST
    assert request.new_session_token_hash != OLD_DIGEST
    assert request.observed_at == NOW
    assert request.session_rotated_event_id == EVENT_ID
    assert request.correlation_id == CORRELATION_ID
    assert dict(request.safe_client_metadata) == {
        "client_kind": "browser",
        "browser_family": "edge",
        "operating_system_family": "windows",
    }
    assert type(request.user_session_set_lock_key) is int
    assert type(request.new_session_digest_lock_key) is int


def test_null_metadata_is_omitted_from_exact_persistence_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, gateway, _ = _service(monkeypatch)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "rotated"
    assert dict(gateway.requests[0].safe_client_metadata) == {"client_kind": "browser"}


def test_lock_helpers_and_replacement_c1_are_each_called_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, _, _ = _service(monkeypatch)
    lock_calls: list[str] = []
    c1_calls: list[session_security._CurrentApplicationSessionProof] = []
    original_user_lock = session_security._derive_user_session_set_advisory_lock_key
    original_digest_lock = session_security._derive_session_digest_advisory_lock_key
    original_c1 = SessionMutationGuard._issue_replacement_csrf_token

    def user_lock(user_id: UUID) -> int:
        lock_calls.append("user")
        return original_user_lock(user_id)

    def digest_lock(digest: bytes) -> int:
        lock_calls.append("digest")
        return original_digest_lock(digest)

    def issue_c1(
        guard: SessionMutationGuard,
        proof: session_security._CurrentApplicationSessionProof,
    ) -> str:
        c1_calls.append(proof)
        return original_c1(guard, proof)

    monkeypatch.setattr(
        session_rotation,
        "_derive_user_session_set_advisory_lock_key",
        user_lock,
    )
    monkeypatch.setattr(
        session_rotation,
        "_derive_session_digest_advisory_lock_key",
        digest_lock,
    )
    monkeypatch.setattr(
        SessionMutationGuard,
        "_issue_replacement_csrf_token",
        issue_c1,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "rotated"
    assert lock_calls == ["user", "digest"]
    assert len(c1_calls) == 1
    proof = c1_calls[0]
    assert proof.context == result.context
    assert result.replacement_intent is not None
    assert proof.session_digest != OLD_DIGEST
    assert csrf._SessionBoundCsrfTokenCodec(
        CsrfHmacKeyring(active_key_id="csrf_1", active_key_bytes=CSRF_KEY)
    ).verify(
        result.replacement_intent.csrf_token,
        proof=proof,
        observed_at=NOW,
    )


def test_generic_unavailable_explicitly_rolls_back_and_retains_without_oracle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, unit_of_work, _, _ = _service(
        monkeypatch,
        result_factory=_unavailable,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert result.context is None
    assert result.replacement_intent is None
    assert unit_of_work.rollbacks == 1
    assert unit_of_work.commits == 0
    assert ledger[-3:] == ["rotate", "rollback", "exit"]
    assert ledger.count("guard") == 1


@pytest.mark.parametrize(
    ("result_factory", "commit_error", "close_error", "expected"),
    [
        (lambda _request: object(), None, None, "service_unavailable"),
        (
            _rotated,
            RuntimeError("before durability"),
            None,
            "reauthentication_required",
        ),
        (
            _rotated,
            RuntimeError("durable then raised"),
            None,
            "reauthentication_required",
        ),
        (
            _rotated,
            None,
            RuntimeError("close after commit"),
            "reauthentication_required",
        ),
        (
            _unavailable,
            None,
            RuntimeError("close after rollback"),
            "service_unavailable",
        ),
    ],
)
def test_transaction_failure_state_machine_is_closed(
    monkeypatch: pytest.MonkeyPatch,
    result_factory: Callable[[ApplicationSessionRotationRequest], object],
    commit_error: Exception | None,
    close_error: Exception | None,
    expected: str,
) -> None:
    service, _, unit_of_work, _, _ = _service(
        monkeypatch,
        result_factory=result_factory,
        commit_error=commit_error,
        close_error=close_error,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == expected
    assert result.cookie_action == (
        "clear_cookie" if expected == "reauthentication_required" else "retain_cookie"
    )
    assert result.context is None
    assert result.replacement_intent is None
    assert unit_of_work.commits == (1 if expected == "reauthentication_required" else 0)
    assert unit_of_work.rollbacks == (1 if result_factory is _unavailable else 0)


def test_persistence_parity_mismatch_is_precommit_and_uses_context_exit_rollback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def mismatch(
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult:
        return ApplicationSessionRotationResult(
            "rotated",
            UUID(int=999),
            request.current_session_id,
            request.observed_at,
            request.observed_at + timedelta(hours=12),
            _context().absolute_expires_at,
            1,
        )

    service, ledger, unit_of_work, _, _ = _service(
        monkeypatch,
        result_factory=mismatch,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert unit_of_work.commits == 0
    assert unit_of_work.rollbacks == 0
    assert ledger[-2:] == ["rotate", "exit"]


def test_uuid_token_and_new_digest_failures_precede_uow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_issue = ApplicationSessionTokenCodec.issue
    service, ledger, _, _, _ = _service(monkeypatch)
    object.__setattr__(service, "_uuid_factory", lambda: cast(UUID, object()))
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert ledger == ["guard"]

    service, ledger, _, _, _ = _service(monkeypatch)
    forged = object.__new__(session_security._IssuedApplicationSessionToken)
    object.__setattr__(forged, "wire_token", "malformed")
    object.__setattr__(forged, "key_id", "session_1")
    object.__setattr__(forged, "raw_session_bytes", NEW_RAW)
    object.__setattr__(forged, "session_digest", b"d" * 32)
    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", lambda _self: forged)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert "factory" not in ledger

    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", original_issue)
    service, ledger, _, _, _ = _service(monkeypatch)
    issued = _codec().issue()
    same_digest = object.__new__(session_security._IssuedApplicationSessionToken)
    object.__setattr__(same_digest, "wire_token", issued.wire_token)
    object.__setattr__(same_digest, "key_id", issued.key_id)
    object.__setattr__(same_digest, "raw_session_bytes", issued.raw_session_bytes)
    object.__setattr__(same_digest, "session_digest", OLD_DIGEST)
    monkeypatch.setattr(
        ApplicationSessionTokenCodec,
        "issue",
        lambda _self: same_digest,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert "factory" not in ledger


def test_lock_and_replacement_c1_failures_are_precommit_and_open_no_uow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_user_lock = session_security._derive_user_session_set_advisory_lock_key
    service, ledger, _, _, _ = _service(monkeypatch)

    def lock_failure(_user_id: UUID) -> int:
        raise RuntimeError("private lock marker")

    monkeypatch.setattr(
        session_rotation,
        "_derive_user_session_set_advisory_lock_key",
        lock_failure,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert (result.outcome, result.cookie_action) == (
        "service_unavailable",
        "retain_cookie",
    )
    assert "factory" not in ledger

    monkeypatch.setattr(
        session_rotation,
        "_derive_user_session_set_advisory_lock_key",
        original_user_lock,
    )
    service, ledger, _, _, _ = _service(monkeypatch)
    monkeypatch.setattr(
        SessionMutationGuard,
        "_issue_replacement_csrf_token",
        lambda *_args: "malformed-private-c1",
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert "factory" not in ledger


def test_uow_factory_gateway_and_rollback_failures_close_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, ledger, _, _, _ = _service(monkeypatch)

    def factory_failure() -> AuthPersistenceUnitOfWork:
        ledger.append("factory-failure")
        raise RuntimeError("private factory marker")

    object.__setattr__(service, "_auth_uow_factory", factory_failure)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert ledger.count("factory-failure") == 1

    def gateway_failure(_request_value: ApplicationSessionRotationRequest) -> object:
        raise RuntimeError("private gateway marker")

    service, ledger, unit_of_work, _, _ = _service(
        monkeypatch,
        result_factory=gateway_failure,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert unit_of_work.commits == 0
    assert unit_of_work.rollbacks == 0
    assert ledger.count("rotate") == 1
    assert ledger.count("exit") == 1

    service, ledger, unit_of_work, _, _ = _service(
        monkeypatch,
        result_factory=_unavailable,
        rollback_error=RuntimeError("private rollback marker"),
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "service_unavailable"
    assert unit_of_work.rollbacks == 1
    assert ledger.count("rollback") == 1
    assert ledger.count("exit") == 1


def test_predicted_idle_expiry_uses_absolute_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    absolute = NOW + timedelta(hours=2)
    material = _authorization_material(
        context=_context(
            idle_expires_at=NOW + timedelta(hours=1),
            absolute_expires_at=absolute,
        )
    )

    def rotated_at_cap(
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult:
        return ApplicationSessionRotationResult(
            "rotated",
            request.expected_user_id,
            request.current_session_id,
            request.observed_at,
            absolute,
            absolute,
            2_147_483_647,
        )

    service, _, _, _, _ = _service(
        monkeypatch,
        material=material,
        result_factory=rotated_at_cap,
    )
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata(None, None),
    )
    assert result.outcome == "rotated"
    assert result.context is not None
    assert result.context.idle_expires_at == absolute


def test_baseexceptions_from_guard_token_c1_and_uow_propagate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, _, _ = _service(monkeypatch, material=KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        service.rotate_current_session(
            _request(),
            client_metadata=SafeBrowserClientMetadata(None, None),
        )

    service, _, _, _, _ = _service(monkeypatch)

    def c1_interrupt(*_args: object) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(
        SessionMutationGuard,
        "_issue_replacement_csrf_token",
        c1_interrupt,
    )
    with pytest.raises(KeyboardInterrupt):
        service.rotate_current_session(
            _request(),
            client_metadata=SafeBrowserClientMetadata(None, None),
        )

    service, _, _, _, _ = _service(monkeypatch)

    def token_interrupt(_self: ApplicationSessionTokenCodec) -> object:
        raise KeyboardInterrupt

    monkeypatch.setattr(ApplicationSessionTokenCodec, "issue", token_interrupt)
    with pytest.raises(KeyboardInterrupt):
        service.rotate_current_session(
            _request(),
            client_metadata=SafeBrowserClientMetadata(None, None),
        )


def test_result_repr_errors_and_captured_output_do_not_disclose_material(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    service, _, _, _, _ = _service(monkeypatch)
    result = service.rotate_current_session(
        _request(),
        client_metadata=SafeBrowserClientMetadata("chrome", "linux"),
    )
    assert result.replacement_intent is not None
    secrets = (
        _request().session_cookie,
        _request().csrf_token,
        result.replacement_intent.session_cookie_value,
        result.replacement_intent.csrf_token,
        OLD_DIGEST.hex(),
        NEW_RAW.hex(),
        str(USER_ID),
        str(SESSION_ID),
        str(CORRELATION_ID),
    )
    rendered = repr(result) + str(result)
    captured = capsys.readouterr()
    combined = rendered + captured.out + captured.err
    assert all(secret is None or secret not in combined for secret in secrets)
