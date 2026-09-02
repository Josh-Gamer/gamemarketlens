from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from typing import cast
from uuid import UUID

import pytest

import game_market_intel.authentication.csrf as csrf
import game_market_intel.authentication.current_session as current_session
import game_market_intel.authentication.session_security as session_security
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    CsrfHmacKeyring,
    CurrentSessionResolution,
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
    SessionCsrfBootstrapResult,
    SessionCsrfBootstrapService,
    SessionHmacKeyring,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork

NOW = datetime(2026, 9, 2, 12, 0, tzinfo=UTC)
USER_ID = UUID("00112233-4455-6677-8899-aabbccddeeff")
SESSION_ID = UUID("11111111-2222-3333-4444-555555555555")
CORRELATION_ID = UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
RAW = bytes(range(32))
OTHER_RAW = b"x" * 32
CSRF_KEY = b"\x02" * 32
CSRF_DIGEST = bytes.fromhex(
    "521b048d493a0bbcb14d34d2fc90997d1d49d3d1b39fc99c3ea4038530a5f5ea"
)
CSRF_PAYLOAD = "UhsEjUk6C7yxTTTS_JCZfR1J09Gzn8mcPqQDhTCl9eo"
CSRF_TOKEN = f"c1.csrf_1.{CSRF_PAYLOAD}"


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
            active_key_bytes=b"s" * 32,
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
        ledger.append("clock")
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


def _authenticated_resolution(
    context: SafeAuthenticatedSessionContext | None = None,
) -> CurrentSessionResolution:
    return CurrentSessionResolution(
        "authenticated",
        "retain_cookie",
        context or _context(),
    )


def _unchecked_proof_resolution(
    resolution: CurrentSessionResolution,
    proof: session_security._CurrentApplicationSessionProof | None,
) -> current_session._CurrentSessionProofResolution:
    value = object.__new__(current_session._CurrentSessionProofResolution)
    object.__setattr__(value, "resolution", resolution)
    object.__setattr__(value, "proof", proof)
    return value


def test_keyring_supports_exact_bounded_inventory_and_safe_repr() -> None:
    zero = _keyring()
    one = _keyring(retiring_keys=(("old_1", b"1" * 32, NOW),))
    two = _keyring(
        retiring_keys=(
            ("old_1", b"1" * 32, NOW),
            ("old_2", b"2" * 32, NOW),
        )
    )

    assert repr(zero) == repr(one) == repr(two) == "CsrfHmacKeyring()"
    assert tuple(item.name for item in fields(CsrfHmacKeyring)) == (
        "_active",
        "_records",
    )
    assert not hasattr(zero, "__dict__")
    for name in ("keys", "active_key_bytes", "retiring_keys", "as_dict"):
        assert not hasattr(zero, name)
    with pytest.raises(FrozenInstanceError):
        zero._active = one._active  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"active_key_id": "", "active_key_bytes": CSRF_KEY},
        {"active_key_id": "x" * 17, "active_key_bytes": CSRF_KEY},
        {"active_key_id": "bad.key", "active_key_bytes": CSRF_KEY},
        {"active_key_id": "é", "active_key_bytes": CSRF_KEY},
        {"active_key_id": "active", "active_key_bytes": bytearray(32)},
        {"active_key_id": "active", "active_key_bytes": b"x" * 31},
        {"active_key_id": "active", "active_key_bytes": b"x" * 33},
        {
            "active_key_id": "active",
            "active_key_bytes": CSRF_KEY,
            "retiring_keys": (("active", b"o" * 32, NOW),),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": CSRF_KEY,
            "retiring_keys": (
                ("one", b"1" * 32, NOW),
                ("two", b"2" * 32, NOW),
                ("three", b"3" * 32, NOW),
            ),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": CSRF_KEY,
            "retiring_keys": (("old", b"o" * 32),),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": CSRF_KEY,
            "retiring_keys": (("old", b"o" * 32, datetime(2026, 9, 2)),),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": CSRF_KEY,
            "retiring_keys": cast(
                tuple[tuple[str, bytes, datetime], ...],
                [("old", b"o" * 32, NOW)],
            ),
        },
    ],
)
def test_keyring_rejects_invalid_configuration_generically(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^CSRF HMAC keyring configuration is invalid\.$",
    ) as raised:
        CsrfHmacKeyring(**kwargs)  # type: ignore[arg-type]
    assert "csrf_1" not in str(raised.value)
    assert CSRF_KEY.hex() not in str(raised.value)


def test_key_record_invariants_shape_and_utc_normalization() -> None:
    offset_time = datetime(2026, 9, 2, 20, 0, tzinfo=timezone(timedelta(hours=8)))
    record = csrf._CsrfHmacKeyRecord("old", b"o" * 32, "retiring", offset_time)

    assert tuple(item.name for item in fields(type(record))) == (
        "key_id",
        "key_bytes",
        "state",
        "retired_at",
    )
    assert all(item.repr is False for item in fields(type(record)))
    assert record.retired_at == NOW
    assert repr(record) == "_CsrfHmacKeyRecord()"
    assert not hasattr(record, "__dict__")
    for args in (
        ("active", CSRF_KEY, "active", NOW),
        ("old", CSRF_KEY, "retiring", None),
        ("old", CSRF_KEY, "removed", NOW),
    ):
        with pytest.raises(ValueError, match="keyring configuration is invalid"):
            csrf._CsrfHmacKeyRecord(*args)


def test_key_ids_are_case_sensitive_and_equal_bytes_across_ids_are_allowed() -> None:
    keyring = _keyring(retiring_keys=(("CSRF_1", CSRF_KEY, NOW),))

    assert keyring._verification_key("csrf_1", NOW) is not None
    assert keyring._verification_key("CSRF_1", NOW) is not None
    assert keyring._verification_key("Csrf_1", NOW) is None
    with pytest.raises(ValueError):
        csrf._SessionBoundCsrfTokenCodec(
            cast(
                CsrfHmacKeyring,
                SessionHmacKeyring(
                    active_key_id="session_1",
                    active_key_bytes=b"s" * 32,
                ),
            )
        )


def test_keyring_defensively_copies_bytes_and_caller_inventory() -> None:
    active = bytes(bytearray(CSRF_KEY))
    old = bytes(bytearray(b"o" * 32))
    caller_items = [("old", old, NOW)]
    keyring = _keyring(
        active_key_bytes=active,
        retiring_keys=tuple(caller_items),
    )
    caller_items[0] = ("changed", b"x" * 32, NOW)

    assert keyring._active.key_bytes == active
    assert keyring._active.key_bytes is not active
    assert keyring._records[1].key_bytes == old
    assert keyring._records[1].key_bytes is not old
    assert keyring._verification_key("old", NOW) is not None
    assert "old" not in repr(keyring)


def test_keyring_verification_boundaries_fail_closed() -> None:
    retired_at = NOW
    keyring = _keyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("old", CSRF_KEY, retired_at),),
    )

    assert keyring._verification_key("new", NOW) is not None
    assert keyring._verification_key("old", retired_at) is not None
    assert (
        keyring._verification_key(
            "old",
            retired_at + timedelta(days=31, microseconds=-1),
        )
        is not None
    )
    assert (
        keyring._verification_key("old", retired_at - timedelta(microseconds=1)) is None
    )
    assert keyring._verification_key("old", retired_at + timedelta(days=31)) is None
    assert keyring._verification_key("old", retired_at + timedelta(days=32)) is None
    assert keyring._verification_key("unknown", NOW) is None
    assert keyring._verification_key("old", datetime(2026, 9, 2)) is None
    overflow = _keyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("old", CSRF_KEY, datetime.max.replace(tzinfo=UTC)),),
    )
    assert overflow._verification_key("old", datetime.max.replace(tzinfo=UTC)) is None


def test_codec_fixed_vector_digest_payload_token_and_length_are_literal() -> None:
    codec = csrf._SessionBoundCsrfTokenCodec(_keyring())

    assert csrf._derive_csrf_hmac(CSRF_KEY, RAW) == CSRF_DIGEST
    assert csrf._canonical_payload(CSRF_DIGEST) == CSRF_PAYLOAD
    assert codec.issue(_proof()) == CSRF_TOKEN
    assert len(CSRF_TOKEN) == 53
    assert repr(codec) == "_SessionBoundCsrfTokenCodec()"


def test_codec_issue_is_deterministic_session_bound_and_active_only() -> None:
    first_codec = csrf._SessionBoundCsrfTokenCodec(
        _keyring(retiring_keys=(("old", b"o" * 32, NOW),))
    )
    first = first_codec.issue(_proof())
    repeat = first_codec.issue(_proof())
    other_session = first_codec.issue(_proof(OTHER_RAW))
    other_key = csrf._SessionBoundCsrfTokenCodec(
        _keyring(active_key_bytes=b"z" * 32)
    ).issue(_proof())

    assert first == repeat == CSRF_TOKEN
    assert other_session != first
    assert other_key != first
    assert first.startswith("c1.csrf_1.")
    assert "old" not in first


def test_codec_active_and_retiring_verification_and_hmac_mismatch() -> None:
    active_codec = csrf._SessionBoundCsrfTokenCodec(_keyring())
    retiring_codec = csrf._SessionBoundCsrfTokenCodec(
        _keyring(
            active_key_id="new",
            active_key_bytes=b"n" * 32,
            retiring_keys=(("csrf_1", CSRF_KEY, NOW - timedelta(days=1)),),
        )
    )

    assert active_codec.verify(CSRF_TOKEN, proof=_proof(), observed_at=NOW)
    assert retiring_codec.verify(CSRF_TOKEN, proof=_proof(), observed_at=NOW)
    assert not active_codec.verify(CSRF_TOKEN, proof=_proof(OTHER_RAW), observed_at=NOW)
    assert not csrf._SessionBoundCsrfTokenCodec(
        _keyring(active_key_bytes=b"z" * 32)
    ).verify(CSRF_TOKEN, proof=_proof(), observed_at=NOW)


@pytest.mark.parametrize(
    "token",
    [
        "",
        CSRF_TOKEN.replace("c1", "C1", 1),
        CSRF_TOKEN.replace("c1", "c2", 1),
        CSRF_TOKEN.replace("csrf_1", "", 1),
        CSRF_TOKEN.replace("csrf_1", "x" * 17, 1),
        CSRF_TOKEN.replace("csrf_1", "bad.key", 1),
        CSRF_TOKEN.replace("csrf_1", "bad key", 1),
        CSRF_TOKEN.replace("csrf_1", "kéy", 1),
        CSRF_TOKEN.replace("csrf_1", "key\x00", 1),
        CSRF_TOKEN.replace("csrf_1", "key\t", 1),
        CSRF_TOKEN.replace("csrf_1", "key\n", 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, CSRF_PAYLOAD[:-1], 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, CSRF_PAYLOAD + "A", 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, CSRF_PAYLOAD[:-1] + "=", 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, "+" + CSRF_PAYLOAD[1:], 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, "/" + CSRF_PAYLOAD[1:], 1),
        CSRF_TOKEN.replace(CSRF_PAYLOAD, CSRF_PAYLOAD[:-1] + "p", 1),
        " " + CSRF_TOKEN,
        CSRF_TOKEN + " ",
        CSRF_TOKEN + ".extra",
        CSRF_TOKEN.replace(".", "", 1),
    ],
)
def test_codec_strict_wire_failures_are_indistinguishable_false(token: str) -> None:
    codec = csrf._SessionBoundCsrfTokenCodec(_keyring())

    assert not codec.verify(token, proof=_proof(), observed_at=NOW)


def test_codec_unknown_removed_time_and_proof_failures_are_false() -> None:
    retired_at = NOW - timedelta(days=31)
    retiring = csrf._SessionBoundCsrfTokenCodec(
        _keyring(
            active_key_id="new",
            active_key_bytes=b"n" * 32,
            retiring_keys=(("csrf_1", CSRF_KEY, retired_at),),
        )
    )
    removed = csrf._SessionBoundCsrfTokenCodec(
        _keyring(active_key_id="new", active_key_bytes=b"n" * 32)
    )

    assert not retiring.verify(
        CSRF_TOKEN,
        proof=_proof(),
        observed_at=retired_at - timedelta(microseconds=1),
    )
    assert not retiring.verify(
        CSRF_TOKEN,
        proof=_proof(),
        observed_at=retired_at + timedelta(days=31),
    )
    assert not retiring.verify(
        CSRF_TOKEN,
        proof=_proof(),
        observed_at=datetime(2026, 9, 2),
    )
    assert not removed.verify(CSRF_TOKEN, proof=_proof(), observed_at=NOW)
    assert not retiring.verify(
        CSRF_TOKEN,
        proof=cast(session_security._CurrentApplicationSessionProof, object()),
        observed_at=NOW,
    )
    with pytest.raises(
        ValueError,
        match=r"^Session-bound CSRF token codec configuration is invalid\.$",
    ):
        retiring.issue(cast(session_security._CurrentApplicationSessionProof, object()))


def test_decoded_record_is_exact_defensive_and_secret_safe() -> None:
    source = bytes(bytearray(CSRF_DIGEST))
    decoded = csrf._DecodedCsrfToken("csrf_1", source)

    assert tuple(item.name for item in fields(type(decoded))) == (
        "key_id",
        "csrf_hmac",
    )
    assert decoded.csrf_hmac == source and decoded.csrf_hmac is not source
    assert all(item.repr is False for item in fields(type(decoded)))
    assert repr(decoded) == "_DecodedCsrfToken()"
    assert not hasattr(decoded, "__dict__")
    with pytest.raises(FrozenInstanceError):
        decoded.key_id = "changed"  # type: ignore[misc]
    for args in (("", source), ("csrf_1", b"x" * 31), ("csrf_1", bytearray(32))):
        with pytest.raises(ValueError, match="codec configuration is invalid"):
            csrf._DecodedCsrfToken(*args)


def test_codec_uses_constant_time_comparisons_and_no_entropy_or_clock() -> None:
    source = inspect.getsource(csrf._SessionBoundCsrfTokenCodec)
    module_source = inspect.getsource(csrf)

    assert "hmac.compare_digest" in source
    assert "secrets" not in module_source
    assert "datetime.now" not in module_source
    assert "os.environ" not in module_source
    for forbidden in ("fastapi", "starlette", "sqlalchemy", "alembic"):
        assert forbidden not in module_source.lower()


def test_bootstrap_result_is_exact_frozen_slotted_and_token_safe() -> None:
    resolution = _authenticated_resolution()
    result = SessionCsrfBootstrapResult(resolution, CSRF_TOKEN)

    assert tuple(item.name for item in fields(type(result))) == (
        "session_resolution",
        "csrf_token",
    )
    assert fields(type(result))[1].repr is False
    assert result.session_resolution is resolution
    assert result.csrf_token == CSRF_TOKEN
    assert not hasattr(result, "__dict__")
    rendered = repr(result)
    assert CSRF_TOKEN not in rendered
    assert RAW.hex() not in rendered
    assert str(USER_ID) not in rendered
    assert str(SESSION_ID) not in rendered
    with pytest.raises(FrozenInstanceError):
        result.csrf_token = None  # type: ignore[misc]


@pytest.mark.parametrize(
    ("resolution", "token"),
    [
        (cast(CurrentSessionResolution, object()), None),
        (_authenticated_resolution(), None),
        (_authenticated_resolution(), "bad"),
        (CurrentSessionResolution("anonymous", "no_cookie_action", None), CSRF_TOKEN),
        (CurrentSessionResolution("invalid_session", "clear_cookie", None), CSRF_TOKEN),
    ],
)
def test_bootstrap_result_rejects_invalid_combinations_generically(
    resolution: CurrentSessionResolution,
    token: str | None,
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session CSRF bootstrap result is invalid\.$",
    ) as raised:
        SessionCsrfBootstrapResult(resolution, token)
    assert CSRF_TOKEN not in str(raised.value)


def test_bootstrap_service_constructor_is_exact_lazy_and_safe() -> None:
    calls: list[str] = []
    current = _current_service(calls)
    service = SessionCsrfBootstrapService(current, csrf_keyring=_keyring())

    assert calls == []
    assert repr(service) == "SessionCsrfBootstrapService()"
    assert not hasattr(service, "__dict__")
    for current_candidate, keyring_candidate in (
        (cast(CurrentSessionService, object()), _keyring()),
        (current, cast(CsrfHmacKeyring, object())),
    ):
        with pytest.raises(
            ValueError,
            match=r"^Session CSRF bootstrap service configuration is invalid\.$",
        ):
            SessionCsrfBootstrapService(
                current_candidate,
                csrf_keyring=keyring_candidate,
            )


@pytest.mark.parametrize(
    ("cookie", "correlation_id"),
    [(123, CORRELATION_ID), (None, "bad"), (bytearray(), CORRELATION_ID)],
)
def test_bootstrap_invalid_input_has_zero_dependency_calls(
    monkeypatch: pytest.MonkeyPatch,
    cookie: object,
    correlation_id: object,
) -> None:
    current_calls: list[str] = []

    def forbidden(
        _self: CurrentSessionService,
        _cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        current_calls.append(str(type(correlation_id)))
        raise AssertionError

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", forbidden)
    service = SessionCsrfBootstrapService(
        _current_service(),
        csrf_keyring=_keyring(),
    )

    with pytest.raises(
        ValueError,
        match=r"^Session CSRF bootstrap service input is invalid\.$",
    ):
        service.bootstrap(cookie, correlation_id=correlation_id)  # type: ignore[arg-type]
    assert current_calls == []


@pytest.mark.parametrize(
    "resolution",
    [
        CurrentSessionResolution("anonymous", "no_cookie_action", None),
        CurrentSessionResolution("invalid_session", "clear_cookie", None),
        CurrentSessionResolution("account_unavailable", "clear_cookie", None),
        CurrentSessionResolution("deletion_pending", "clear_cookie", None),
        CurrentSessionResolution("service_unavailable", "retain_cookie", None),
    ],
)
def test_bootstrap_preserves_non_authenticated_resolution_with_no_token(
    monkeypatch: pytest.MonkeyPatch,
    resolution: CurrentSessionResolution,
) -> None:
    calls: list[tuple[str | None, UUID]] = []
    private = current_session._CurrentSessionProofResolution(resolution, None)

    def resolve(
        _self: CurrentSessionService,
        cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        calls.append((cookie, correlation_id))
        return private

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", resolve)
    service = SessionCsrfBootstrapService(
        _current_service(),
        csrf_keyring=_keyring(),
    )
    result = service.bootstrap("session", correlation_id=CORRELATION_ID)

    assert result.session_resolution is resolution
    assert result.csrf_token is None
    assert calls == [("session", CORRELATION_ID)]


def test_bootstrap_authenticated_calls_private_once_and_returns_safe_fixed_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dependency_calls: list[str] = []
    context = _context()
    resolution = _authenticated_resolution(context)
    proof = _proof(context=context)
    private = current_session._CurrentSessionProofResolution(resolution, proof)
    current_calls: list[tuple[str | None, UUID]] = []

    def resolve(
        _self: CurrentSessionService,
        cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        current_calls.append((cookie, correlation_id))
        return private

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", resolve)
    service = SessionCsrfBootstrapService(
        _current_service(dependency_calls),
        csrf_keyring=_keyring(),
    )
    result = service.bootstrap("session", correlation_id=CORRELATION_ID)

    assert result.session_resolution is resolution
    assert result.session_resolution.context is context
    assert result.csrf_token == CSRF_TOKEN
    assert current_calls == [("session", CORRELATION_ID)]
    assert dependency_calls == []
    assert not hasattr(result, "proof")
    assert CSRF_TOKEN not in repr(result)


def test_bootstrap_private_resolution_failures_map_to_one_closed_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    authenticated = _authenticated_resolution()
    anonymous = CurrentSessionResolution("anonymous", "no_cookie_action", None)
    mismatched_context = _context(session_id=UUID(int=99))
    cases: tuple[
        Callable[
            [CurrentSessionService, str | None, UUID],
            object,
        ],
        ...,
    ] = (
        lambda _service, _cookie, _correlation: object(),
        lambda _service, _cookie, _correlation: _unchecked_proof_resolution(
            authenticated,
            None,
        ),
        lambda _service, _cookie, _correlation: _unchecked_proof_resolution(
            anonymous,
            _proof(),
        ),
        lambda _service, _cookie, _correlation: _unchecked_proof_resolution(
            authenticated,
            _proof(context=mismatched_context),
        ),
    )

    for factory in cases:

        def resolve(
            self: CurrentSessionService,
            cookie: str | None,
            *,
            correlation_id: UUID,
        ) -> current_session._CurrentSessionProofResolution:
            return cast(
                current_session._CurrentSessionProofResolution,
                factory(self, cookie, correlation_id),
            )

        monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", resolve)
        service = SessionCsrfBootstrapService(
            _current_service(),
            csrf_keyring=_keyring(),
        )
        result = service.bootstrap("session", correlation_id=CORRELATION_ID)

        assert result == SessionCsrfBootstrapResult(
            CurrentSessionResolution(
                "service_unavailable",
                "retain_cookie",
                None,
            ),
            None,
        )


def test_bootstrap_dependency_and_codec_failures_are_closed_and_secret_free(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_private(
        _self: CurrentSessionService,
        _cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        del correlation_id
        raise RuntimeError("private session marker")

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", raise_private)
    service = SessionCsrfBootstrapService(
        _current_service(),
        csrf_keyring=_keyring(),
    )
    result = service.bootstrap("secret cookie", correlation_id=CORRELATION_ID)
    assert result.session_resolution.outcome == "service_unavailable"
    assert result.csrf_token is None
    assert "private" not in repr(result).lower()
    assert "secret cookie" not in repr(result)

    proof_resolution = current_session._CurrentSessionProofResolution(
        _authenticated_resolution(),
        _proof(),
    )

    def valid_private(
        _self: CurrentSessionService,
        _cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        del correlation_id
        return proof_resolution

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", valid_private)
    for issued in ("bad", RuntimeError("private codec marker")):

        def issue(
            _self: csrf._SessionBoundCsrfTokenCodec,
            _proof_value: session_security._CurrentApplicationSessionProof,
        ) -> str:
            if isinstance(issued, Exception):
                raise issued
            return issued

        monkeypatch.setattr(csrf._SessionBoundCsrfTokenCodec, "issue", issue)
        candidate = SessionCsrfBootstrapService(
            _current_service(),
            csrf_keyring=_keyring(),
        ).bootstrap("session", correlation_id=CORRELATION_ID)
        assert candidate.session_resolution.outcome == "service_unavailable"
        assert candidate.csrf_token is None


def test_bootstrap_does_not_catch_base_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def interrupt(
        _self: CurrentSessionService,
        _cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> current_session._CurrentSessionProofResolution:
        del correlation_id
        raise KeyboardInterrupt

    monkeypatch.setattr(CurrentSessionService, "_resolve_with_proof", interrupt)
    service = SessionCsrfBootstrapService(
        _current_service(),
        csrf_keyring=_keyring(),
    )

    with pytest.raises(KeyboardInterrupt):
        service.bootstrap("session", correlation_id=CORRELATION_ID)
