from __future__ import annotations

import hmac
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.session_security as security
from game_market_intel.authentication import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)

NOW = datetime(2026, 9, 2, 12, 0, tzinfo=UTC)
RAW = bytes(range(32))
PAYLOAD = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"
TOKEN = f"s1.key_1.{PAYLOAD}"
KEY = b"\x01" * 32
DIGEST = bytes.fromhex(
    "55c15be99eaf6027160b7fc41e501abd11c2f3efb989aeffeebf2dc2894b03f4"
)


def _keyring(
    *,
    active_key_id: str = "key_1",
    active_key_bytes: bytes = KEY,
    retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
) -> SessionHmacKeyring:
    return SessionHmacKeyring(
        active_key_id=active_key_id,
        active_key_bytes=active_key_bytes,
        retiring_keys=retiring_keys,
    )


def _codec(
    raw: bytes = RAW,
    *,
    keyring: SessionHmacKeyring | None = None,
) -> ApplicationSessionTokenCodec:
    return ApplicationSessionTokenCodec(keyring or _keyring(), entropy=lambda: raw)


def test_package_exports_are_exact_ordered_and_secret_minimized() -> None:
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
        "_SessionHmacKeyRecord",
        "_DecodedApplicationSessionToken",
        "_IssuedApplicationSessionToken",
        "_CurrentSessionProofResolution",
        "_CurrentApplicationSessionProof",
        "_CsrfHmacKeyRecord",
        "_SessionBoundCsrfTokenCodec",
        "_DecodedCsrfToken",
        "_TrustedOrigin",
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


def test_construction_has_no_entropy_or_time_side_effect() -> None:
    calls: list[str] = []

    def entropy() -> bytes:
        calls.append("entropy")
        return RAW

    codec = ApplicationSessionTokenCodec(
        _keyring(),
        entropy=entropy,
    )

    assert calls == []
    assert repr(codec) == "ApplicationSessionTokenCodec()"
    assert repr(_keyring()) == "SessionHmacKeyring()"


def test_issue_matches_all_fixed_token_and_digest_vectors() -> None:
    issued = _codec().issue()

    assert issued.wire_token == TOKEN
    assert len(issued.wire_token) == 52
    assert issued.key_id == "key_1"
    assert issued.raw_session_bytes == RAW
    assert issued.session_digest == DIGEST
    assert repr(issued) == "_IssuedApplicationSessionToken()"


def test_issue_calls_entropy_once_and_uses_only_active_key() -> None:
    calls = 0

    def entropy() -> bytes:
        nonlocal calls
        calls += 1
        return RAW

    keyring = _keyring(retiring_keys=(("old", b"o" * 32, NOW),))
    issued = ApplicationSessionTokenCodec(keyring, entropy=entropy).issue()

    assert calls == 1
    assert issued.key_id == "key_1"


@pytest.mark.parametrize(
    "invalid", [bytearray(32), memoryview(bytes(32)), b"x" * 31, b"x" * 33, "x" * 32]
)
def test_issue_rejects_invalid_entropy_with_one_generic_error(invalid: object) -> None:
    codec = ApplicationSessionTokenCodec(_keyring(), entropy=lambda: invalid)  # type: ignore[arg-type,return-value]

    with pytest.raises(
        ValueError,
        match=r"^Application session token codec configuration is invalid\.$",
    ) as raised:
        codec.issue()
    assert repr(invalid) not in str(raised.value)


def test_issue_hides_entropy_exception_text() -> None:
    def fail() -> bytes:
        raise RuntimeError("private entropy marker")

    with pytest.raises(ValueError) as raised:
        ApplicationSessionTokenCodec(_keyring(), entropy=fail).issue()
    assert "private" not in str(raised.value).lower()
    assert raised.value.__cause__ is None


def test_distinct_secrets_produce_distinct_tokens_and_digests() -> None:
    first = _codec(b"a" * 32).issue()
    second = _codec(b"b" * 32).issue()

    assert first.wire_token != second.wire_token
    assert first.session_digest != second.session_digest


def test_decode_active_and_retiring_keys() -> None:
    active = _codec().decode_and_digest(TOKEN, observed_at=NOW)
    retired_at = NOW - timedelta(days=2)
    retiring_codec = _codec(
        keyring=_keyring(
            active_key_id="new",
            active_key_bytes=b"n" * 32,
            retiring_keys=(("key_1", KEY, retired_at),),
        )
    )
    retiring = retiring_codec.decode_and_digest(TOKEN, observed_at=NOW)

    assert active is not None and active[0].raw_session_bytes == RAW
    assert active[1] == DIGEST
    assert retiring is not None and retiring[1] == DIGEST


@pytest.mark.parametrize(
    "token",
    [
        "",
        " " + TOKEN,
        TOKEN + " ",
        TOKEN.replace("s1", "S1", 1),
        TOKEN.replace("s1", "S1".lower().upper(), 1),
        TOKEN.replace("s1", "s2", 1),
        TOKEN.replace("key_1", "", 1),
        TOKEN.replace("key_1", "x" * 17, 1),
        TOKEN.replace("key_1", "bad.key", 1),
        TOKEN.replace("key_1", "bad key", 1),
        TOKEN.replace(PAYLOAD, PAYLOAD[:-1], 1),
        TOKEN.replace(PAYLOAD, PAYLOAD + "A", 1),
        TOKEN.replace(PAYLOAD, PAYLOAD[:-1] + "=", 1),
        TOKEN.replace(PAYLOAD, "+" + PAYLOAD[1:], 1),
        TOKEN.replace(PAYLOAD, "/" + PAYLOAD[1:], 1),
        TOKEN + ".extra",
        TOKEN.replace(".", "", 1),
        TOKEN.replace("key_1", "kéy", 1),
        TOKEN.replace("key_1", "key\x00", 1),
        TOKEN.replace("key_1", "key\t", 1),
        TOKEN.replace("key_1", "key\n", 1),
        TOKEN.replace(PAYLOAD, PAYLOAD[:-1] + "9", 1),
    ],
)
def test_decode_rejects_malformed_and_noncanonical_tokens(token: str) -> None:
    assert _codec().decode_and_digest(token, observed_at=NOW) is None


def test_decode_accepts_minimum_and_maximum_key_identifiers() -> None:
    for key_id in ("a", "A1_-z9A1_-z9A1_-"):
        issued = _codec(keyring=_keyring(active_key_id=key_id)).issue()
        assert len(key_id) in {1, 16}
        assert (
            _codec(keyring=_keyring(active_key_id=key_id)).decode_and_digest(
                issued.wire_token,
                observed_at=NOW,
            )
            is not None
        )


def test_unknown_removed_future_and_expired_retiring_keys_are_indistinguishable() -> (
    None
):
    unknown = _codec(keyring=_keyring(active_key_id="other"))
    future = _codec(
        keyring=_keyring(
            active_key_id="other",
            retiring_keys=(("key_1", KEY, NOW + timedelta(seconds=1)),),
        )
    )
    expired = _codec(
        keyring=_keyring(
            active_key_id="other",
            retiring_keys=(("key_1", KEY, NOW - timedelta(days=31)),),
        )
    )

    assert unknown.decode_and_digest(TOKEN, observed_at=NOW) is None
    assert future.decode_and_digest(TOKEN, observed_at=NOW) is None
    assert expired.decode_and_digest(TOKEN, observed_at=NOW) is None


def test_retiring_key_exact_window_and_datetime_fail_closed() -> None:
    retired_at = NOW - timedelta(days=31)
    codec = _codec(
        keyring=_keyring(
            active_key_id="other",
            retiring_keys=(("key_1", KEY, retired_at),),
        )
    )

    assert (
        codec.decode_and_digest(
            TOKEN,
            observed_at=retired_at + timedelta(days=31, microseconds=-1),
        )
        is not None
    )
    assert codec.decode_and_digest(TOKEN, observed_at=retired_at) is not None
    assert codec.decode_and_digest(TOKEN, observed_at=datetime(2026, 9, 2)) is None


def test_keyring_supports_zero_one_two_retiring_and_is_immutable() -> None:
    zero = _keyring()
    one = _keyring(retiring_keys=(("old1", b"1" * 32, NOW),))
    two = _keyring(
        retiring_keys=(
            ("old1", b"1" * 32, NOW),
            ("old2", b"2" * 32, NOW),
        )
    )

    assert repr(zero) == repr(one) == repr(two) == "SessionHmacKeyring()"
    with pytest.raises(FrozenInstanceError):
        zero._active = one._active  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"active_key_id": "", "active_key_bytes": KEY},
        {"active_key_id": "x" * 17, "active_key_bytes": KEY},
        {"active_key_id": "bad.key", "active_key_bytes": KEY},
        {"active_key_id": "é", "active_key_bytes": KEY},
        {"active_key_id": "active", "active_key_bytes": bytearray(32)},
        {"active_key_id": "active", "active_key_bytes": b"x" * 31},
        {
            "active_key_id": "active",
            "active_key_bytes": KEY,
            "retiring_keys": (("active", b"o" * 32, NOW),),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": KEY,
            "retiring_keys": (
                ("one", b"1" * 32, NOW),
                ("two", b"2" * 32, NOW),
                ("three", b"3" * 32, NOW),
            ),
        },
        {
            "active_key_id": "active",
            "active_key_bytes": KEY,
            "retiring_keys": (("old", b"o" * 32, datetime(2026, 9, 2)),),
        },
    ],
)
def test_keyring_rejects_invalid_configuration_generically(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(
        ValueError,
        match=r"^Session HMAC keyring configuration is invalid\.$",
    ):
        SessionHmacKeyring(**kwargs)  # type: ignore[arg-type]


def test_key_ids_are_case_sensitive_and_same_key_bytes_under_two_ids_are_allowed() -> (
    None
):
    keyring = _keyring(retiring_keys=(("KEY_1", KEY, NOW),))

    assert keyring._verification_key("key_1", NOW) is not None
    assert keyring._verification_key("KEY_1", NOW) is not None
    assert keyring._verification_key("Key_1", NOW) is None


def test_key_and_record_bytes_are_defensively_copied_and_secret_safe() -> None:
    source = bytes(bytearray(KEY))
    record = security._SessionHmacKeyRecord("safe_id", source, "active", None)
    decoded = security._DecodedApplicationSessionToken("safe_id", RAW)

    assert record.key_bytes == source and record.key_bytes is not source
    assert decoded.raw_session_bytes == RAW and decoded.raw_session_bytes is not RAW
    for value in (record, decoded):
        rendered = repr(value)
        assert "safe_id" not in rendered
        assert "0101" not in rendered
        assert not hasattr(value, "__dict__")


def test_secret_record_shapes_are_exact_frozen_slotted_and_not_serializable() -> None:
    assert tuple(
        item.name for item in fields(security._DecodedApplicationSessionToken)
    ) == (
        "key_id",
        "raw_session_bytes",
    )
    assert tuple(
        item.name for item in fields(security._IssuedApplicationSessionToken)
    ) == (
        "wire_token",
        "key_id",
        "raw_session_bytes",
        "session_digest",
    )
    assert tuple(
        item.name for item in fields(security._CurrentApplicationSessionProof)
    ) == (
        "key_id",
        "raw_session_bytes",
        "session_digest",
        "context",
    )
    issued = _codec().issue()
    assert all(item.repr is False for item in fields(type(issued)))
    assert not hasattr(issued, "__dict__")
    assert not hasattr(issued, "as_dict")
    assert not hasattr(issued, "model_dump")
    with pytest.raises(FrozenInstanceError):
        issued.key_id = "other"  # type: ignore[misc]


def test_digest_domain_separator_and_exact_input_lengths() -> None:
    assert security._derive_session_digest(KEY, RAW) == DIGEST
    assert security._derive_session_digest(KEY, RAW) != hmac.digest(
        KEY,
        b"gmi.application-session.v1" + RAW,
        "sha256",
    )
    for invalid in (b"x" * 31, b"x" * 33):
        with pytest.raises(ValueError):
            security._derive_session_digest(KEY, invalid)


def test_advisory_lock_fixed_vectors_and_domains() -> None:
    zero_uuid = UUID("00000000-0000-0000-0000-000000000000")
    sample_uuid = UUID("00112233-4455-6677-8899-aabbccddeeff")

    assert security._derive_user_session_set_advisory_lock_key(zero_uuid) == (
        -7568818703673959662
    )
    assert security._derive_user_session_set_advisory_lock_key(sample_uuid) == (
        -1051505432071356339
    )
    assert security._derive_session_digest_advisory_lock_key(bytes(32)) == (
        1034253869152459095
    )
    assert security._derive_session_digest_advisory_lock_key(RAW) == (
        -2083736738292931100
    )
    assert security._derive_user_session_set_advisory_lock_key(zero_uuid) != (
        security._derive_session_digest_advisory_lock_key(bytes(32))
    )


def test_signed_projection_endpoints_and_range() -> None:
    assert security._signed_bigint_from_first_eight(
        bytes.fromhex("8000000000000000")
    ) == -(2**63)
    assert (
        security._signed_bigint_from_first_eight(bytes.fromhex("7fffffffffffffff"))
        == 2**63 - 1
    )
    for value in (
        security._derive_user_session_set_advisory_lock_key(UUID(int=0)),
        security._derive_session_digest_advisory_lock_key(RAW),
    ):
        assert -(2**63) <= value <= 2**63 - 1


def test_advisory_keys_are_deterministic_and_do_not_consume_keyring_state() -> None:
    user_id = UUID("00112233-4455-6677-8899-aabbccddeeff")
    first = security._derive_user_session_set_advisory_lock_key(user_id)
    _keyring(active_key_id="different", active_key_bytes=b"z" * 32)
    second = security._derive_user_session_set_advisory_lock_key(user_id)

    assert first == second
    with pytest.raises(ValueError):
        security._derive_session_digest_advisory_lock_key(b"short")
