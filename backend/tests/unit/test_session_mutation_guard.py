from __future__ import annotations

import inspect
import itertools
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import cast
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.csrf as csrf
import game_market_intel.authentication.current_session as current_session
import game_market_intel.authentication.mutation_guard as mutation_guard
import game_market_intel.authentication.session_security as session_security
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CsrfHmacKeyring,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
    SessionHmacKeyring,
    SessionMutationAuthorizationResult,
    SessionMutationGuard,
    SessionMutationOutcome,
    SessionMutationRequestMetadata,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork

NOW = datetime(2026, 9, 2, 12, 0, tzinfo=UTC)
USER_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
SESSION_ID = UUID("11111111-2222-3333-4444-555555555555")
CORRELATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
RAW = bytes(range(32))
OTHER_RAW = b"x" * 32
SESSION_KEY = b"s" * 32
CSRF_KEY = b"\x02" * 32
EXPECTED_ORIGIN = "https://app.example.test"


class _StringSubclass(str):
    pass


class _ExplodingTimezone(tzinfo):
    def utcoffset(self, value: datetime | None) -> timedelta | None:
        del value
        raise RuntimeError("private clock marker")

    def dst(self, value: datetime | None) -> timedelta | None:
        del value
        return None

    def tzname(self, value: datetime | None) -> str | None:
        del value
        return "synthetic"


def _context(*, session_id: UUID = SESSION_ID) -> SafeAuthenticatedSessionContext:
    return SafeAuthenticatedSessionContext(
        user_id=USER_ID,
        user_role="user",
        session_id=session_id,
        created_at=NOW - timedelta(days=1),
        last_seen_at=NOW,
        idle_expires_at=NOW + timedelta(hours=12),
        absolute_expires_at=NOW + timedelta(days=1),
    )


def _proof(
    raw: bytes = RAW,
    *,
    context: SafeAuthenticatedSessionContext | None = None,
) -> session_security._CurrentApplicationSessionProof:
    return session_security._CurrentApplicationSessionProof(
        key_id="session_1",
        raw_session_bytes=raw,
        session_digest=b"d" * 32,
        context=context or _context(),
    )


def _keyring(
    *,
    active_key_id: str = "csrf_1",
    active_key_bytes: bytes = CSRF_KEY,
    retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
) -> CsrfHmacKeyring:
    return CsrfHmacKeyring(
        active_key_id=active_key_id,
        active_key_bytes=active_key_bytes,
        retiring_keys=retiring_keys,
    )


def _current_service(calls: list[str] | None = None) -> CurrentSessionService:
    ledger = calls if calls is not None else []

    def entropy() -> bytes:
        ledger.append("entropy")
        return RAW

    token_codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(
            active_key_id="session_1",
            active_key_bytes=SESSION_KEY,
        ),
        entropy=entropy,
    )

    def pre_auth_factory() -> PreAuthPersistenceUnitOfWork:
        ledger.append("pre_auth")
        return cast(PreAuthPersistenceUnitOfWork, object())

    def auth_factory() -> AuthPersistenceUnitOfWork:
        ledger.append("auth")
        return cast(AuthPersistenceUnitOfWork, object())

    def clock() -> datetime:
        ledger.append("service_clock")
        return NOW

    def uuid_factory() -> UUID:
        ledger.append("uuid")
        return UUID(int=1)

    return CurrentSessionService(
        token_codec,
        pre_auth_uow_factory=pre_auth_factory,
        auth_uow_factory=auth_factory,
        clock=clock,
        uuid_factory=uuid_factory,
    )


def _request(**changes: object) -> SessionMutationRequestMetadata:
    values: dict[str, object] = {
        "method": "POST",
        "origin": EXPECTED_ORIGIN,
        "referer": None,
        "sec_fetch_site": "same-origin",
        "content_type": "application/json",
        "csrf_token": csrf._SessionBoundCsrfTokenCodec(_keyring()).issue(_proof()),
        "session_cookie": "synthetic-selected-cookie",
        "correlation_id": CORRELATION_ID,
    }
    values.update(changes)
    return SessionMutationRequestMetadata(**values)  # type: ignore[arg-type]


def _resolution(
    outcome: str,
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
        cast(current_session.CurrentSessionOutcome, outcome),
        cast(current_session.CookieDisposition, dispositions[outcome]),
        context,
    )


def _private_resolution(
    outcome: str = "authenticated",
    *,
    context: SafeAuthenticatedSessionContext | None = None,
    proof: session_security._CurrentApplicationSessionProof | None = None,
) -> current_session._CurrentSessionProofResolution:
    safe_context = context or _context()
    resolution = _resolution(
        outcome,
        context=safe_context if outcome == "authenticated" else None,
    )
    return current_session._CurrentSessionProofResolution(
        resolution,
        (proof or _proof(context=safe_context)) if outcome == "authenticated" else None,
    )


def _unchecked_private_resolution(
    resolution: object,
    proof: object,
) -> current_session._CurrentSessionProofResolution:
    value = object.__new__(current_session._CurrentSessionProofResolution)
    object.__setattr__(value, "resolution", resolution)
    object.__setattr__(value, "proof", proof)
    return value


def _guard(
    *,
    calls: list[str] | None = None,
    keyring: CsrfHmacKeyring | None = None,
    expected_origin: str = EXPECTED_ORIGIN,
    clock: Callable[[], datetime] | None = None,
) -> SessionMutationGuard:
    ledger = calls if calls is not None else []

    def default_clock() -> datetime:
        ledger.append("guard_clock")
        return NOW

    return SessionMutationGuard(
        _current_service(ledger),
        csrf_keyring=keyring or _keyring(),
        expected_origin=expected_origin,
        clock=clock or default_clock,
    )


def _install_resolution(
    monkeypatch: pytest.MonkeyPatch,
    value: object,
    calls: list[tuple[str | None, UUID]],
) -> None:
    def resolve(
        _self: CurrentSessionService,
        cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        calls.append((cookie, correlation_id))
        if isinstance(value, Exception):
            raise value
        return cast(current_session._CurrentSessionProofResolution, value)

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", resolve)


def test_private_authorization_material_is_exact_frozen_slotted_and_suppressed() -> (
    None
):
    digest = bytes(bytearray(b"d" * 32))
    offset_time = NOW.astimezone(timezone(timedelta(hours=8)))
    authorization = SessionMutationAuthorizationResult(
        "authorized",
        "retain_cookie",
        _context(),
    )
    material = mutation_guard._SessionMutationAuthorizationMaterial(
        authorization,
        digest,
        offset_time,
    )

    assert tuple(item.name for item in fields(material)) == (
        "authorization",
        "current_session_digest",
        "observed_at",
    )
    assert material.current_session_digest == digest
    assert material.current_session_digest is not digest
    assert material.observed_at == NOW
    assert material.observed_at is not offset_time
    assert repr(material) == "_SessionMutationAuthorizationMaterial()"
    assert not hasattr(material, "__dict__")
    with pytest.raises(FrozenInstanceError):
        material.observed_at = NOW  # type: ignore[misc]


@pytest.mark.parametrize(
    "outcome",
    [
        "not_applicable",
        "rejected",
        "anonymous",
        "invalid_session",
        "account_unavailable",
        "deletion_pending",
        "service_unavailable",
    ],
)
def test_private_material_requires_empty_private_values_for_denied_outcomes(
    outcome: str,
) -> None:
    dispositions = {
        "not_applicable": "no_cookie_action",
        "rejected": "no_cookie_action",
        "anonymous": "no_cookie_action",
        "invalid_session": "clear_cookie",
        "account_unavailable": "clear_cookie",
        "deletion_pending": "clear_cookie",
        "service_unavailable": "retain_cookie",
    }
    authorization = SessionMutationAuthorizationResult(
        cast(SessionMutationOutcome, outcome),
        cast(current_session.CookieDisposition, dispositions[outcome]),
        None,
    )
    material = mutation_guard._SessionMutationAuthorizationMaterial(
        authorization,
        None,
        None,
    )
    assert material.authorization is authorization
    for private_values in ((b"d" * 32, None), (None, NOW), (b"d" * 32, NOW)):
        with pytest.raises(ValueError) as raised:
            mutation_guard._SessionMutationAuthorizationMaterial(
                authorization,
                private_values[0],
                private_values[1],
            )
        assert str(raised.value) == (
            "Session mutation authorization material is invalid."
        )


@pytest.mark.parametrize(
    ("digest", "observed"),
    [
        (b"short", NOW),
        (bytearray(b"d" * 32), NOW),
        (b"d" * 32, datetime(2026, 9, 3, 12, 0)),
        (b"d" * 32, "private-observed-marker"),
    ],
)
def test_private_authorized_material_rejects_invalid_private_values_generically(
    digest: object,
    observed: object,
) -> None:
    authorization = SessionMutationAuthorizationResult(
        "authorized",
        "retain_cookie",
        _context(),
    )
    with pytest.raises(ValueError) as raised:
        mutation_guard._SessionMutationAuthorizationMaterial(
            authorization,
            digest,  # type: ignore[arg-type]
            observed,  # type: ignore[arg-type]
        )
    assert str(raised.value) == "Session mutation authorization material is invalid."
    assert "private-observed-marker" not in str(raised.value)


def test_public_authorize_delegates_once_and_returns_exact_authorization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard = _guard()
    authorization = SessionMutationAuthorizationResult(
        "rejected",
        "no_cookie_action",
        None,
    )
    material = mutation_guard._SessionMutationAuthorizationMaterial(
        authorization,
        None,
        None,
    )
    calls: list[SessionMutationRequestMetadata] = []

    def private_authorize(
        _self: SessionMutationGuard,
        request: SessionMutationRequestMetadata,
        *,
        business_activity: bool = False,
    ) -> mutation_guard._SessionMutationAuthorizationMaterial:
        assert business_activity is False
        calls.append(request)
        return material

    monkeypatch.setattr(
        SessionMutationGuard,
        "_authorize_with_mutation_material",
        private_authorize,
    )
    request = _request()
    assert guard.authorize(request) is authorization
    assert calls == [request]


def test_private_authorized_path_uses_one_resolution_clock_and_verification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard_clock_calls: list[str] = []

    def guard_clock() -> datetime:
        guard_clock_calls.append("clock")
        return NOW

    guard = _guard(clock=guard_clock)
    resolution_calls: list[tuple[str | None, UUID]] = []
    proof = _proof()
    _install_resolution(
        monkeypatch,
        _private_resolution(proof=proof),
        resolution_calls,
    )
    verification_calls: list[str] = []
    original_verify = csrf._SessionBoundCsrfTokenCodec.verify

    def verify(
        codec: csrf._SessionBoundCsrfTokenCodec,
        token: str,
        *,
        proof: session_security._CurrentApplicationSessionProof,
        observed_at: datetime,
    ) -> bool:
        verification_calls.append(token)
        return original_verify(codec, token, proof=proof, observed_at=observed_at)

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", verify)
    request = _request()
    material = guard._authorize_with_mutation_material(request)
    assert material.authorization.outcome == "authorized"
    assert material.current_session_digest == proof.session_digest
    assert material.observed_at == NOW
    assert resolution_calls == [(request.session_cookie, CORRELATION_ID)]
    assert guard_clock_calls == ["clock"]
    assert verification_calls == [request.csrf_token]


def test_guard_codec_identity_is_exact_object_and_side_effect_free() -> None:
    calls: list[str] = []
    current = _current_service(calls)

    def guard_clock() -> datetime:
        calls.append("guard_clock")
        return NOW

    guard = SessionMutationGuard(
        current,
        csrf_keyring=_keyring(),
        expected_origin=EXPECTED_ORIGIN,
        clock=guard_clock,
    )
    exact = current._token_codec

    def equivalent_entropy() -> bytes:
        calls.append("equivalent_entropy")
        return RAW

    equivalent = ApplicationSessionTokenCodec(
        SessionHmacKeyring(
            active_key_id="session_1",
            active_key_bytes=SESSION_KEY,
        ),
        entropy=equivalent_entropy,
    )
    assert guard._uses_session_token_codec(exact) is True
    assert guard._uses_session_token_codec(equivalent) is False
    assert guard._uses_session_token_codec(object()) is False  # type: ignore[arg-type]
    assert calls == []


def test_guard_owned_replacement_csrf_issue_is_canonical_single_call_and_private(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard = _guard()
    proof = _proof()
    calls: list[session_security._CurrentApplicationSessionProof] = []
    original_issue = csrf._SessionBoundCsrfTokenCodec.issue

    def issue(
        codec: csrf._SessionBoundCsrfTokenCodec,
        value: session_security._CurrentApplicationSessionProof,
    ) -> str:
        calls.append(value)
        return original_issue(codec, value)

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "issue", issue)
    token = guard._issue_replacement_csrf_token(proof)
    assert csrf._parse_wire_token(token) is not None
    assert calls == [proof]
    assert token not in repr(guard)


def test_guard_owned_replacement_csrf_issue_closes_ordinary_errors_and_propagates_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard = _guard()
    with pytest.raises(ValueError) as wrong_proof:
        guard._issue_replacement_csrf_token(object())  # type: ignore[arg-type]
    assert str(wrong_proof.value) == (
        "Session mutation guard private operation is invalid."
    )

    monkeypatch.setattr(
        csrf._SessionBoundCsrfTokenCodec,
        "issue",
        lambda *_args: "malformed-private-token",
    )
    with pytest.raises(ValueError) as malformed:
        guard._issue_replacement_csrf_token(_proof())
    assert "malformed" not in str(malformed.value)

    def interrupt(*_args: object) -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "issue", interrupt)
    with pytest.raises(KeyboardInterrupt):
        guard._issue_replacement_csrf_token(_proof())


def test_package_surface_is_exact_ordered_and_private_seams_remain_hidden() -> None:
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
        "_TrustedOrigin",
        "_CurrentSessionProofResolution",
        "_CurrentApplicationSessionProof",
        "_SessionBoundCsrfTokenCodec",
        "_CsrfHmacKeyRecord",
        "_DecodedCsrfToken",
        "_SessionHmacKeyRecord",
        "_DecodedApplicationSessionToken",
        "_IssuedApplicationSessionToken",
        "AuthenticatedApplicationSessionSummary",
        "AuthenticatedPersistenceUnitOfWork",
        "ApplicationSessionBrowserFamily",
        "ApplicationSessionOperatingSystemFamily",
        "_validate_project_and_mark_current",
        "_SessionMutationAuthorizationMaterial",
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


def test_module_has_no_framework_persistence_environment_or_network_surface() -> None:
    source = inspect.getsource(mutation_guard).lower()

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
    assert "datetime.now" not in source
    assert "secrets" not in source


def test_request_record_is_exact_frozen_slotted_and_fully_repr_suppressed() -> None:
    request = _request()

    assert tuple(item.name for item in fields(type(request))) == (
        "method",
        "origin",
        "referer",
        "sec_fetch_site",
        "content_type",
        "csrf_token",
        "session_cookie",
        "correlation_id",
    )
    assert not hasattr(request, "__dict__")
    assert repr(request) == "SessionMutationRequestMetadata()"
    for value in (
        request.method,
        request.origin,
        request.sec_fetch_site,
        request.content_type,
        request.csrf_token,
        request.session_cookie,
        str(request.correlation_id),
    ):
        assert value is None or value not in repr(request)
    with pytest.raises(FrozenInstanceError):
        request.method = "DELETE"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("field_name", "invalid"),
    [
        ("method", _StringSubclass("POST")),
        ("method", b"POST"),
        ("origin", _StringSubclass(EXPECTED_ORIGIN)),
        ("origin", 1),
        ("referer", b"https://app.example.test/path"),
        ("sec_fetch_site", _StringSubclass("same-origin")),
        ("content_type", 1),
        ("csrf_token", b"c1.synthetic"),
        ("session_cookie", bytearray()),
        ("correlation_id", str(CORRELATION_ID)),
    ],
)
def test_request_record_rejects_coercion_and_subclasses_generically(
    field_name: str,
    invalid: object,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session mutation request metadata is invalid\.$",
    ) as raised:
        _request(**{field_name: invalid})
    assert repr(invalid) not in str(raised.value)


_LAWFUL_RESULTS = {
    ("not_applicable", "no_cookie_action", False),
    ("authorized", "retain_cookie", True),
    ("rejected", "no_cookie_action", False),
    ("rejected", "retain_cookie", False),
    ("anonymous", "no_cookie_action", False),
    ("invalid_session", "clear_cookie", False),
    ("account_unavailable", "clear_cookie", False),
    ("deletion_pending", "clear_cookie", False),
    ("service_unavailable", "retain_cookie", False),
}
_OUTCOMES = tuple(item[0] for item in _LAWFUL_RESULTS)
_DISPOSITIONS = ("no_cookie_action", "retain_cookie", "clear_cookie")


@pytest.mark.parametrize(
    ("outcome", "disposition", "has_context"),
    sorted(_LAWFUL_RESULTS),
)
def test_result_accepts_every_lawful_combination_and_hides_context(
    outcome: str,
    disposition: str,
    has_context: bool,
) -> None:
    context = _context() if has_context else None
    result = SessionMutationAuthorizationResult(
        cast(mutation_guard.SessionMutationOutcome, outcome),
        cast(current_session.CookieDisposition, disposition),
        context,
    )

    assert result.outcome == outcome
    assert result.cookie_disposition == disposition
    assert result.context is context
    assert not hasattr(result, "__dict__")
    assert str(USER_ID) not in repr(result)
    assert str(SESSION_ID) not in repr(result)


@pytest.mark.parametrize(
    ("outcome", "disposition", "has_context"),
    [
        item
        for item in itertools.product(
            sorted(set(_OUTCOMES)),
            _DISPOSITIONS,
            (False, True),
        )
        if item not in _LAWFUL_RESULTS
    ],
)
def test_result_rejects_every_illegal_closed_combination(
    outcome: str,
    disposition: str,
    has_context: bool,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session mutation authorization result is invalid\.$",
    ):
        SessionMutationAuthorizationResult(
            cast(mutation_guard.SessionMutationOutcome, outcome),
            cast(current_session.CookieDisposition, disposition),
            _context() if has_context else None,
        )


def test_result_rejects_unknown_and_string_subclass_values() -> None:
    for outcome, disposition in (
        ("unknown", "no_cookie_action"),
        (_StringSubclass("anonymous"), "no_cookie_action"),
        ("anonymous", _StringSubclass("no_cookie_action")),
    ):
        with pytest.raises(ValueError, match="result is invalid"):
            SessionMutationAuthorizationResult(
                cast(mutation_guard.SessionMutationOutcome, outcome),
                cast(current_session.CookieDisposition, disposition),
                None,
            )


def test_constructor_is_exact_lazy_slotted_and_repr_safe() -> None:
    calls: list[str] = []
    guard = _guard(calls=calls)

    assert calls == []
    assert repr(guard) == "SessionMutationGuard()"
    assert not hasattr(guard, "__dict__")
    rendered = repr(guard)
    assert EXPECTED_ORIGIN not in rendered
    assert "csrf_1" not in rendered
    assert repr(guard._current_session_service) not in rendered


@pytest.mark.parametrize(
    ("service", "keyring", "origin", "clock"),
    [
        (object(), _keyring(), EXPECTED_ORIGIN, lambda: NOW),
        (_current_service(), object(), EXPECTED_ORIGIN, lambda: NOW),
        (_current_service(), _keyring(), b"https://app.example.test", lambda: NOW),
        (_current_service(), _keyring(), EXPECTED_ORIGIN, object()),
    ],
)
def test_constructor_rejects_invalid_dependency_types_generically(
    service: object,
    keyring: object,
    origin: object,
    clock: object,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session mutation guard configuration is invalid\.$",
    ) as raised:
        SessionMutationGuard(
            cast(CurrentSessionService, service),
            csrf_keyring=cast(CsrfHmacKeyring, keyring),
            expected_origin=cast(str, origin),
            clock=cast(Callable[[], datetime], clock),
        )
    for marker in (repr(service), repr(keyring), repr(origin), repr(clock)):
        assert marker not in str(raised.value)


def test_constructor_rejects_exact_class_substitution() -> None:
    class ServiceSubclass(CurrentSessionService):
        pass

    class KeyringSubclass(CsrfHmacKeyring):
        pass

    service = _current_service()
    keyring = _keyring()
    for candidate_service, candidate_keyring in (
        (
            cast(CurrentSessionService, ServiceSubclass.__new__(ServiceSubclass)),
            keyring,
        ),
        (service, cast(CsrfHmacKeyring, KeyringSubclass.__new__(KeyringSubclass))),
    ):
        with pytest.raises(ValueError, match="guard configuration is invalid"):
            SessionMutationGuard(
                candidate_service,
                csrf_keyring=candidate_keyring,
                expected_origin=EXPECTED_ORIGIN,
                clock=lambda: NOW,
            )


_HOST_253 = ".".join(("a" * 63, "b" * 63, "c" * 63, "d" * 61))


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test",
        EXPECTED_ORIGIN,
        "https://example.test:443",
        "https://example.test:8443",
        "https://xn--synthetic-label.example",
        "https://a.b",
        "https://" + _HOST_253,
        "https://" + "a" * 63 + ".example",
    ],
)
def test_trusted_origin_accepts_canonical_host_and_port_boundaries(origin: str) -> None:
    assert _guard(expected_origin=origin)._trusted_origin.scheme == "https"


@pytest.mark.parametrize(
    "origin",
    [
        "",
        "http://example.test",
        "HTTPS://example.test",
        "https://EXAMPLE.test",
        "https://localhost",
        "https://single",
        "https://127.0.0.1",
        "https://123.456",
        "https://[2001:db8::1]",
        "https://2001:db8::1",
        "https://éxample.test",
        "https://xn--é.example",
        "https://.example.test",
        "https://example..test",
        "https://-bad.example",
        "https://bad-.example",
        "https://" + "a" * 64 + ".example",
        "https://" + _HOST_253 + "e",
        "https://example.test.",
        "https://user@example.test",
        "https://example.test/",
        "https://example.test/path",
        "https://example.test?query",
        "https://example.test#fragment",
        "https://example%2Etest",
        "https://example.test\\path",
        "https://example.test\x00",
        " https://example.test",
        "https://example.test ",
        "https://example.test,https://other.test",
        "https://example.test:",
        "https://example.test:+443",
        "https://example.test:-1",
        "https://example.test:0443",
        "https://example.test:port",
        "https://example.test:0",
        "https://example.test:65536",
        "https://example.test:https://other.test",
        "x" * 2049,
    ],
)
def test_trusted_origin_rejects_every_noncanonical_category(origin: str) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session mutation guard configuration is invalid\.$",
    ) as raised:
        _guard(expected_origin=origin)
    assert not origin or origin not in str(raised.value)


def test_default_and_explicit_443_are_tuple_equivalent() -> None:
    absent = _guard(expected_origin="https://example.test")._trusted_origin
    explicit = _guard(expected_origin="https://example.test:443")._trusted_origin

    assert (
        absent
        == explicit
        == mutation_guard._TrustedOrigin("https", "example.test", 443)
    )
    assert "example.test" not in repr(absent)


def test_safe_methods_ignore_hostile_semantics_and_make_zero_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def forbidden(*_args: object, **_kwargs: object) -> bool:
        calls.append("preflight")
        raise AssertionError

    monkeypatch.setattr(mutation_guard, "_preflight_passes", forbidden)
    guard = _guard(calls=calls)
    for method in ("GET", "HEAD", "OPTIONS"):
        result = guard.authorize(
            _request(
                method=method,
                origin="hostile metadata",
                referer="hostile metadata",
                sec_fetch_site="hostile metadata",
                content_type="hostile metadata",
                csrf_token="hostile metadata",
                session_cookie="hostile metadata",
            )
        )
        assert result == SessionMutationAuthorizationResult(
            "not_applicable", "no_cookie_action", None
        )
    assert calls == []


@pytest.mark.parametrize(
    "method",
    [
        "TRACE",
        "",
        "CONNECT",
        "post",
        "Post",
        "PÖST",
        "POST ",
        "POST\x00",
        "X" * 17,
    ],
)
def test_unknown_or_malformed_methods_reject_before_metadata(
    monkeypatch: pytest.MonkeyPatch,
    method: str,
) -> None:
    calls: list[str] = []

    def forbidden(*_args: object, **_kwargs: object) -> bool:
        calls.append("preflight")
        raise AssertionError

    monkeypatch.setattr(mutation_guard, "_preflight_passes", forbidden)
    result = _guard(calls=calls).authorize(_request(method=method))

    assert result == SessionMutationAuthorizationResult(
        "rejected", "no_cookie_action", None
    )
    assert calls == []


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_each_protected_method_authorizes_once(
    monkeypatch: pytest.MonkeyPatch,
    method: str,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), session_calls)
    verify_calls: list[str] = []
    original_verify = csrf._SessionBoundCsrfTokenCodec.verify

    def verify(
        self: csrf._SessionBoundCsrfTokenCodec,
        token: str,
        *,
        proof: session_security._CurrentApplicationSessionProof,
        observed_at: datetime,
    ) -> bool:
        verify_calls.append(token)
        return original_verify(self, token, proof=proof, observed_at=observed_at)

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", verify)
    clock_calls: list[str] = []
    result = _guard(calls=clock_calls).authorize(_request(method=method))

    assert result.outcome == "authorized"
    assert result.cookie_disposition == "retain_cookie"
    assert result.context == _context()
    assert session_calls == [("synthetic-selected-cookie", CORRELATION_ID)]
    assert clock_calls == ["guard_clock"]
    assert len(verify_calls) == 1


@pytest.mark.parametrize(
    ("origin", "referer"),
    [
        (EXPECTED_ORIGIN, None),
        ("HTTPS://APP.EXAMPLE.TEST", None),
        ("https://app.example.test:443", None),
        (None, EXPECTED_ORIGIN),
        (None, EXPECTED_ORIGIN + "/path/to/resource"),
        (None, EXPECTED_ORIGIN + "?page=1"),
        (None, EXPECTED_ORIGIN + "/path%2Fsegment?value=%20"),
    ],
)
def test_origin_and_referer_accept_exact_same_origin_tuple(
    monkeypatch: pytest.MonkeyPatch,
    origin: str | None,
    referer: str | None,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(origin=origin, referer=referer))

    assert result.outcome == "authorized"
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("origin", "referer"),
    [
        (None, None),
        ("null", EXPECTED_ORIGIN),
        ("https://foreign.example.test", EXPECTED_ORIGIN),
        ("http://app.example.test", EXPECTED_ORIGIN),
        (EXPECTED_ORIGIN + "/path", EXPECTED_ORIGIN),
        (EXPECTED_ORIGIN + "?query", EXPECTED_ORIGIN),
        (EXPECTED_ORIGIN + "#fragment", EXPECTED_ORIGIN),
        ("https://user@app.example.test", EXPECTED_ORIGIN),
        ("https://127.0.0.1", EXPECTED_ORIGIN),
        ("https://[2001:db8::1]", EXPECTED_ORIGIN),
        ("https://localhost", EXPECTED_ORIGIN),
        ("https://app.example.test.", EXPECTED_ORIGIN),
        (EXPECTED_ORIGIN + ",https://foreign.test", EXPECTED_ORIGIN),
        (None, "relative/path"),
        (None, "http://app.example.test/path"),
        (None, "https://foreign.example.test/path"),
        (None, "https://user@app.example.test/path"),
        (None, EXPECTED_ORIGIN + "/path#fragment"),
        (None, "https://app%2Eexample.test/path"),
        (None, EXPECTED_ORIGIN + "/bad%escape"),
        (None, EXPECTED_ORIGIN + ":0443/path"),
        (None, EXPECTED_ORIGIN + "\\path"),
    ],
)
def test_origin_authority_and_referer_fallback_fail_closed_before_session(
    monkeypatch: pytest.MonkeyPatch,
    origin: str | None,
    referer: str | None,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(origin=origin, referer=referer))

    assert result == SessionMutationAuthorizationResult(
        "rejected", "no_cookie_action", None
    )
    assert calls == []


def test_nondefault_port_must_match_exactly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)
    guard = _guard(expected_origin="https://app.example.test:8443")

    assert guard.authorize(
        _request(origin="https://app.example.test:8443")
    ).outcome == ("authorized")
    assert guard.authorize(_request(origin=EXPECTED_ORIGIN)).outcome == "rejected"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "same-site",
        "cross-site",
        "none",
        "Same-Origin",
        "same-origin ",
        "same origin",
        "same-origin,cross-site",
        "é",
        "same-origin\x00",
        "x" * 17,
    ],
)
def test_fetch_metadata_requires_exact_same_origin_and_zero_session_on_failure(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(sec_fetch_site=value))

    assert result.outcome == "rejected"
    assert result.cookie_disposition == "no_cookie_action"
    assert calls == []


@pytest.mark.parametrize(
    "value",
    ["application/json", "Application/JSON", "APPLICATION/JSON"],
)
def test_json_media_type_accepts_only_case_variants(
    monkeypatch: pytest.MonkeyPatch,
    value: str,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    assert _guard().authorize(_request(content_type=value)).outcome == "authorized"
    assert len(calls) == 1


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "application/json;",
        "application/json;charset=utf-8",
        "application/json; charset=utf-8",
        "application/json;foo=bar",
        "application/problem+json",
        "application/vnd.synthetic+json",
        "text/json",
        "text/plain",
        "application/x-www-form-urlencoded",
        "multipart/form-data",
        "application/json,text/plain",
        " application/json",
        "application/json ",
        "application /json",
        "application/ json",
        "application//json",
        "application/json\x00",
        "äpplication/json",
        "x" * 257,
    ],
)
def test_json_media_type_rejects_parameters_suffixes_lists_and_malformed_values(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(content_type=value))

    assert result == SessionMutationAuthorizationResult(
        "rejected", "no_cookie_action", None
    )
    assert calls == []


@pytest.mark.parametrize(
    ("changes", "session_expected"),
    [
        ({"csrf_token": "x" * 47}, False),
        ({"csrf_token": "x" * 48}, True),
        ({"csrf_token": "x" * 63}, True),
        ({"csrf_token": "x" * 64}, False),
        ({"csrf_token": "é" * 48}, False),
        ({"session_cookie": None}, True),
        ({"session_cookie": ""}, True),
        ({"session_cookie": "x" * 4096}, True),
        ({"session_cookie": "x" * 4097}, False),
        ({"session_cookie": "é"}, False),
        ({"origin": "x" * 2048}, False),
        ({"origin": "x" * 2049}, False),
        (
            {
                "origin": None,
                "referer": EXPECTED_ORIGIN
                + "/"
                + "x" * (4096 - len(EXPECTED_ORIGIN) - 1),
            },
            True,
        ),
        (
            {
                "origin": None,
                "referer": EXPECTED_ORIGIN
                + "/"
                + "x" * (4097 - len(EXPECTED_ORIGIN) - 1),
            },
            False,
        ),
    ],
)
def test_selected_value_bounds_control_preflight_session_calls(
    monkeypatch: pytest.MonkeyPatch,
    changes: dict[str, object],
    session_expected: bool,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(**changes))

    assert len(calls) == int(session_expected)
    if not session_expected:
        assert result.cookie_disposition == "no_cookie_action"
    elif changes.get("csrf_token") in {"x" * 48, "x" * 63}:
        assert result == SessionMutationAuthorizationResult(
            "rejected", "retain_cookie", None
        )


@pytest.mark.parametrize(
    ("outcome", "expected", "cookie"),
    [
        ("anonymous", "anonymous", "no_cookie_action"),
        ("invalid_session", "invalid_session", "clear_cookie"),
        ("account_unavailable", "account_unavailable", "clear_cookie"),
        ("deletion_pending", "deletion_pending", "clear_cookie"),
        ("service_unavailable", "service_unavailable", "retain_cookie"),
    ],
)
def test_non_authenticated_current_session_mapping_stops_before_clock_and_c1(
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
    expected: str,
    cookie: str,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(outcome), session_calls)
    guard_calls: list[str] = []

    def forbidden_verify(*_args: object, **_kwargs: object) -> bool:
        guard_calls.append("verify")
        raise AssertionError

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", forbidden_verify)
    result = _guard(calls=guard_calls).authorize(_request())

    assert result.outcome == expected
    assert result.cookie_disposition == cookie
    assert result.context is None
    assert len(session_calls) == 1
    assert guard_calls == []


@pytest.mark.parametrize(
    "private",
    [
        object(),
        _unchecked_private_resolution(object(), None),
        _unchecked_private_resolution(_resolution("anonymous"), _proof()),
        _unchecked_private_resolution(
            _resolution("authenticated", context=_context()), None
        ),
        _unchecked_private_resolution(
            _resolution("authenticated", context=_context()),
            _proof(context=_context(session_id=UUID(int=99))),
        ),
    ],
)
def test_invalid_private_result_or_proof_parity_closes_as_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
    private: object,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, private, calls)

    result = _guard().authorize(_request())

    assert result == SessionMutationAuthorizationResult(
        "service_unavailable", "retain_cookie", None
    )
    assert len(calls) == 1


@pytest.mark.parametrize(
    "clock_value",
    [
        object(),
        datetime(2026, 9, 2, 12, 0),
        datetime(2026, 9, 2, 12, 0, tzinfo=_ExplodingTimezone()),
    ],
)
def test_invalid_guard_clock_closes_and_never_verifies(
    monkeypatch: pytest.MonkeyPatch,
    clock_value: object,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), session_calls)
    calls: list[str] = []

    def clock() -> datetime:
        calls.append("clock")
        return cast(datetime, clock_value)

    def verify(*_args: object, **_kwargs: object) -> bool:
        calls.append("verify")
        return True

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", verify)
    result = _guard(clock=clock).authorize(_request())

    assert result.outcome == "service_unavailable"
    assert result.cookie_disposition == "retain_cookie"
    assert result.context is None
    assert calls == ["clock"]


def test_offset_guard_clock_is_normalized_to_utc_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), session_calls)
    observed: list[datetime] = []
    clock_calls: list[str] = []

    def clock() -> datetime:
        clock_calls.append("clock")
        return datetime(2026, 9, 2, 20, 0, tzinfo=timezone(timedelta(hours=8)))

    def verify(
        _self: csrf._SessionBoundCsrfTokenCodec,
        _token: str,
        *,
        proof: session_security._CurrentApplicationSessionProof,
        observed_at: datetime,
    ) -> bool:
        assert type(proof) is session_security._CurrentApplicationSessionProof
        observed.append(observed_at)
        return True

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", verify)
    result = _guard(clock=clock).authorize(_request())

    assert result.outcome == "authorized"
    assert clock_calls == ["clock"]
    assert observed == [NOW]


def test_active_and_eligible_retiring_c1_authorize_and_day_31_rejects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    proof = _proof()
    _install_resolution(monkeypatch, _private_resolution(proof=proof), calls)
    active_token = csrf._SessionBoundCsrfTokenCodec(_keyring()).issue(proof)
    retired_at = NOW - timedelta(days=30)
    retiring_keyring = _keyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("csrf_1", CSRF_KEY, retired_at),),
    )

    assert _guard().authorize(_request(csrf_token=active_token)).outcome == "authorized"
    assert (
        _guard(keyring=retiring_keyring)
        .authorize(_request(csrf_token=active_token))
        .outcome
        == "authorized"
    )
    expired_keyring = _keyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("csrf_1", CSRF_KEY, NOW - timedelta(days=31)),),
    )
    expired = _guard(keyring=expired_keyring).authorize(
        _request(csrf_token=active_token)
    )
    assert expired == SessionMutationAuthorizationResult(
        "rejected", "retain_cookie", None
    )


@pytest.mark.parametrize(
    "token",
    [
        "x" * 53,
        "c1.unknown." + "A" * 43,
        csrf._SessionBoundCsrfTokenCodec(_keyring()).issue(_proof(OTHER_RAW)),
        csrf._SessionBoundCsrfTokenCodec(_keyring(active_key_bytes=b"z" * 32)).issue(
            _proof()
        ),
    ],
)
def test_canonical_length_invalid_wrong_session_unknown_key_and_hmac_retain_cookie(
    monkeypatch: pytest.MonkeyPatch,
    token: str,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), calls)

    result = _guard().authorize(_request(csrf_token=token))

    assert result == SessionMutationAuthorizationResult(
        "rejected", "retain_cookie", None
    )
    assert result.context is None
    assert len(calls) == 1


def test_ordinary_parser_session_clock_and_codec_exceptions_close_by_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        mutation_guard,
        "_preflight_passes",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("private parser marker")),
    )
    assert _guard().authorize(_request()) == SessionMutationAuthorizationResult(
        "rejected", "no_cookie_action", None
    )

    monkeypatch.undo()
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(
        monkeypatch,
        RuntimeError("private session marker"),
        session_calls,
    )
    assert _guard().authorize(_request()).outcome == "service_unavailable"

    monkeypatch.undo()
    session_calls = []
    _install_resolution(monkeypatch, _private_resolution(), session_calls)

    def clock_failure() -> datetime:
        raise RuntimeError("private clock marker")

    assert _guard(clock=clock_failure).authorize(_request()).outcome == (
        "service_unavailable"
    )

    def codec_failure(*_args: object, **_kwargs: object) -> bool:
        raise RuntimeError("private codec marker")

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", codec_failure)
    assert _guard().authorize(_request()).outcome == "service_unavailable"


@pytest.mark.parametrize("stage", ["session", "clock", "codec"])
def test_base_exceptions_propagate(
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    if stage == "session":

        def interrupt_session(
            _self: CurrentSessionService,
            _cookie: str | None,
            *,
            correlation_id: UUID,
        ) -> current_session._CurrentSessionProofResolution:
            del correlation_id
            raise KeyboardInterrupt

        monkeypatch.setattr(
            CurrentSessionService,
            "_resolve_with_proof",
            interrupt_session,
        )
        guard = _guard()
    else:
        _install_resolution(monkeypatch, _private_resolution(), session_calls)
        if stage == "clock":

            def interrupt_clock() -> datetime:
                raise KeyboardInterrupt

            guard = _guard(clock=interrupt_clock)
        else:

            def interrupt_codec(*_args: object, **_kwargs: object) -> bool:
                raise KeyboardInterrupt

            monkeypatch.setattr(
                csrf._SessionBoundCsrfTokenCodec,
                "verify",
                interrupt_codec,
            )
            guard = _guard()

    with pytest.raises(KeyboardInterrupt):
        guard.authorize(_request())


def test_authorize_revalidates_exact_request_object_before_dependencies() -> None:
    guard = _guard()
    with pytest.raises(ValueError, match="request metadata is invalid"):
        guard.authorize(cast(SessionMutationRequestMetadata, object()))

    forged = object.__new__(SessionMutationRequestMetadata)
    object.__setattr__(forged, "method", "GET")
    object.__setattr__(forged, "origin", EXPECTED_ORIGIN)
    object.__setattr__(forged, "referer", None)
    object.__setattr__(forged, "sec_fetch_site", "same-origin")
    object.__setattr__(forged, "content_type", "application/json")
    object.__setattr__(forged, "csrf_token", "x" * 48)
    object.__setattr__(forged, "session_cookie", "cookie")
    object.__setattr__(forged, "correlation_id", "not-a-uuid")
    with pytest.raises(ValueError, match="request metadata is invalid"):
        guard.authorize(forged)


def test_privacy_boundary_covers_repr_errors_results_and_captured_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    raw_cookie = "synthetic-private-cookie-marker"
    raw_csrf = csrf._SessionBoundCsrfTokenCodec(_keyring()).issue(_proof())
    origin = EXPECTED_ORIGIN
    referer = EXPECTED_ORIGIN + "/synthetic-private-path"
    content_type = "application/json"
    request = _request(
        origin=origin,
        referer=referer,
        content_type=content_type,
        csrf_token=raw_csrf,
        session_cookie=raw_cookie,
    )
    calls: list[tuple[str | None, UUID]] = []
    _install_resolution(
        monkeypatch,
        RuntimeError("synthetic private dependency marker"),
        calls,
    )
    result = _guard().authorize(request)
    captured = capsys.readouterr()
    combined = repr(request) + repr(result) + captured.out + captured.err

    for secret in (
        raw_cookie,
        raw_csrf,
        RAW.hex(),
        (b"d" * 32).hex(),
        str(USER_ID),
        str(SESSION_ID),
        str(CORRELATION_ID),
        origin,
        referer,
        content_type,
        "dependency marker",
    ):
        assert secret not in combined
    assert result == SessionMutationAuthorizationResult(
        "service_unavailable", "retain_cookie", None
    )


def test_authorization_performs_one_session_one_clock_one_verify_and_no_issue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session_calls: list[tuple[str | None, UUID]] = []
    _install_resolution(monkeypatch, _private_resolution(), session_calls)
    calls: list[str] = []
    original_verify = csrf._SessionBoundCsrfTokenCodec.verify
    request = _request()

    def verify(
        self: csrf._SessionBoundCsrfTokenCodec,
        token: str,
        *,
        proof: session_security._CurrentApplicationSessionProof,
        observed_at: datetime,
    ) -> bool:
        calls.append("verify")
        return original_verify(self, token, proof=proof, observed_at=observed_at)

    def issue(*_args: object, **_kwargs: object) -> str:
        calls.append("issue")
        raise AssertionError

    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "verify", verify)
    monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "issue", issue)
    result = _guard(calls=calls).authorize(request)

    assert result.outcome == "authorized"
    assert len(session_calls) == 1
    assert calls == ["guard_clock", "verify"]  # Accepted authorization order.


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({}, True),
        ({"method": "GET"}, False),
        ({"method": "POST", "origin": "https://evil.example.test"}, False),
        ({"origin": None, "referer": EXPECTED_ORIGIN + "/account"}, True),
        ({"origin": "null", "referer": EXPECTED_ORIGIN}, False),
        ({"csrf_token": None}, False),
        ({"content_type": "application/json; charset=utf-8"}, False),
        ({"sec_fetch_site": "same-site"}, False),
    ],
)
def test_http_metadata_preflight_is_pure_and_preserves_guard_decision(
    changes: dict[str, object],
    expected: bool,
) -> None:
    calls: list[str] = []
    guard = _guard(calls=calls)
    request = _request(**changes)
    assert guard.preflight_metadata(request) is expected
    assert calls == []
    assert (
        guard.preflight_metadata(cast(SessionMutationRequestMetadata, object()))
        is False
    )
    assert calls == []
    assert guard.preflight_metadata(request) == (
        request.method in mutation_guard._PROTECTED_METHODS
        and mutation_guard._preflight_passes(request, guard._trusted_origin)
    )


@pytest.mark.parametrize(
    "origin, referer, site, expected",
    [
        (EXPECTED_ORIGIN, None, "same-origin", True),
        ("HTTPS://APP.EXAMPLE.TEST:443", None, "same-origin", True),
        (None, EXPECTED_ORIGIN + "/account?tab=sessions", "same-origin", True),
        ("null", EXPECTED_ORIGIN, "same-origin", False),
        (EXPECTED_ORIGIN, None, "none", False),
        (None, None, "same-origin", False),
        (EXPECTED_ORIGIN, "x" * 4097, "same-origin", False),
    ],
)
def test_http_origin_public_boolean_matches_existing_preflight(
    origin: str | None,
    referer: str | None,
    site: str,
    expected: bool,
) -> None:
    request = _request(origin=origin, referer=referer, sec_fetch_site=site)
    trusted = mutation_guard._trusted_origin(EXPECTED_ORIGIN)
    assert trusted is not None
    assert (
        mutation_guard.http_origin_matches(
            EXPECTED_ORIGIN,
            origin=origin,
            referer=referer,
            sec_fetch_site=site,
        )
        is expected
    )
    assert mutation_guard._preflight_passes(request, trusted) is expected
    assert not hasattr(authentication, "http_origin_matches")
