from __future__ import annotations

import hashlib
import hmac
import inspect
import json
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from types import MappingProxyType
from typing import Any
from uuid import UUID

import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.auth_mutation_security as security
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
)
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)

_CONFIGURATION_ERROR = "Auth mutation HMAC keyring configuration is invalid."
_INPUT_ERROR = "Auth mutation security input is invalid."
_T0 = datetime(2026, 1, 1, tzinfo=UTC)
_T1 = datetime(2026, 2, 1, tzinfo=UTC)
_T2 = datetime(2026, 3, 1, tzinfo=UTC)
_T3 = datetime(2026, 4, 1, tzinfo=UTC)


class _BytesSubclass(bytes):
    pass


class _IntSubclass(int):
    pass


class _DatetimeSubclass(datetime):
    pass


class _MetadataSubclass(SafeBrowserClientMetadata):
    pass


def _key(fill: int) -> bytes:
    return bytes([fill]) * 32


def _ring(
    *,
    current_key: bytes | None = None,
    historical: tuple[tuple[str, bytes, datetime, datetime], ...] = (),
    current_from: datetime = _T0,
) -> AuthMutationHmacKeyring:
    return AuthMutationHmacKeyring(
        current_key_id="current",
        current_key_bytes=_key(3) if current_key is None else current_key,
        current_effective_from=current_from,
        historical_epochs=historical,
    )


def _selected_epoch(
    key: bytes | None = None,
) -> security._AuthMutationHmacEpochRecord:
    ring = _ring(current_key=key)
    epoch = ring._select_epoch(_T1)
    assert epoch is not None
    return epoch


def _assert_configuration_invalid(**changes: object) -> None:
    arguments: dict[str, object] = {
        "current_key_id": "current",
        "current_key_bytes": _key(3),
        "current_effective_from": _T2,
        "historical_epochs": (),
    }
    arguments.update(changes)
    with pytest.raises(ValueError, match=f"^{_CONFIGURATION_ERROR}$") as captured:
        AuthMutationHmacKeyring(**arguments)  # type: ignore[arg-type]
    assert captured.value.__cause__ is None
    assert str(captured.value) == _CONFIGURATION_ERROR


def _assert_input_invalid(call: Any, /, *args: object, **kwargs: object) -> None:
    with pytest.raises(ValueError, match=f"^{_INPUT_ERROR}$") as captured:
        call(*args, **kwargs)
    assert captured.value.__cause__ is None
    assert str(captured.value) == _INPUT_ERROR


def _frame(raw: bytes) -> bytes:
    return len(raw).to_bytes(4, "big", signed=False) + raw


def _manual_timestamp(value: datetime) -> bytes:
    delta = value - datetime(1970, 1, 1, tzinfo=UTC)
    micros = (
        delta.days * 86_400_000_000 + delta.seconds * 1_000_000 + delta.microseconds
    )
    return micros.to_bytes(8, "big", signed=True)


def test_exact_surface_record_shapes_and_package_root_boundary() -> None:
    assert security.__all__ == ("AuthMutationHmacKeyring",)
    public_definitions = {
        name
        for name, value in vars(security).items()
        if not name.startswith("_")
        and (inspect.isclass(value) or inspect.isfunction(value))
        and getattr(value, "__module__", None) == security.__name__
    }
    assert public_definitions == {"AuthMutationHmacKeyring"}
    assert tuple(
        field.name for field in fields(security._AuthMutationHmacEpochRecord)
    ) == ("key_id", "key_bytes", "effective_from", "effective_until")
    epoch = security._AuthMutationHmacEpochRecord("epoch", _key(1), _T0, _T1)
    assert repr(epoch) == "<_AuthMutationHmacEpochRecord redacted>"
    assert not hasattr(epoch, "__dict__")
    assert not hasattr(epoch, "as_dict")
    assert not hasattr(epoch, "model_dump")
    with pytest.raises(FrozenInstanceError):
        epoch.key_id = "changed"  # type: ignore[misc]
    ring = _ring()
    assert repr(ring) == "AuthMutationHmacKeyring()"
    assert not hasattr(ring, "__dict__")
    assert not hasattr(ring, "as_dict")
    assert "AuthMutationHmacKeyring" not in authentication.__all__
    assert len(authentication.__all__) == 28


def test_constructor_signature_is_exact() -> None:
    assert str(inspect.signature(AuthMutationHmacKeyring)) == (
        "(*, current_key_id: 'str', current_key_bytes: 'bytes', "
        "current_effective_from: 'datetime', historical_epochs: "
        "'tuple[tuple[str, bytes, datetime, datetime], ...]' = ()) -> 'None'"
    )


def test_zero_one_and_two_historical_epochs_are_contiguous_and_unsorted_never() -> None:
    zero = _ring(current_from=_T0)
    one = _ring(historical=(("h1", _key(1), _T0, _T1),), current_from=_T1)
    two = _ring(
        historical=(
            ("h1", _key(1), _T0, _T1),
            ("h2", _key(2), _T1, _T2),
        ),
        current_from=_T2,
    )
    assert len(zero._epochs) == 1
    assert len(one._epochs) == 2
    assert len(two._epochs) == 3
    assert [epoch.effective_from for epoch in two._epochs] == [_T0, _T1, _T2]


@pytest.mark.parametrize(
    "changes",
    [
        {"historical_epochs": []},
        {"historical_epochs": (("h", _key(1), _T0),)},
        {
            "historical_epochs": (
                ("h1", _key(1), _T0, _T1),
                ("h2", _key(2), _T1, _T2),
                ("h3", _key(4), _T2, _T3),
            )
        },
        {"current_key_id": ""},
        {"current_key_id": "bad key"},
        {"current_key_id": "a" * 17},
        {"current_key_id": 1},
        {"current_key_bytes": b"short"},
        {"current_key_bytes": bytearray(32)},
        {"current_key_bytes": _BytesSubclass(_key(3))},
        {"current_effective_from": datetime(2026, 1, 1)},
        {"current_effective_from": _DatetimeSubclass(2026, 1, 1, tzinfo=UTC)},
        {
            "historical_epochs": (("h", _key(1), _T1, _T1),),
            "current_effective_from": _T1,
        },
        {
            "historical_epochs": (("h", _key(1), _T2, _T1),),
            "current_effective_from": _T1,
        },
        {
            "historical_epochs": (
                ("h2", _key(2), _T1, _T2),
                ("h1", _key(1), _T0, _T1),
            ),
            "current_effective_from": _T2,
        },
        {
            "historical_epochs": (
                ("h1", _key(1), _T0, _T1),
                ("h2", _key(2), _T2, _T3),
            ),
            "current_effective_from": _T3,
        },
        {
            "historical_epochs": (
                ("h1", _key(1), _T0, _T2),
                ("h2", _key(2), _T1, _T3),
            ),
            "current_effective_from": _T3,
        },
        {
            "historical_epochs": (("h", _key(1), _T0, _T1),),
            "current_effective_from": _T2,
        },
        {
            "historical_epochs": (("current", _key(1), _T0, _T1),),
            "current_effective_from": _T1,
        },
        {
            "historical_epochs": (("h", _key(3), _T0, _T1),),
            "current_effective_from": _T1,
        },
    ],
)
def test_keyring_rejects_invalid_configuration_without_sorting(
    changes: dict[str, object],
) -> None:
    _assert_configuration_invalid(**changes)


def test_key_bytes_are_defensively_copied_and_never_rendered(
    capsys: pytest.CaptureFixture[str],
) -> None:
    supplied = bytes(range(32))
    ring = _ring(current_key=supplied)
    assert ring._epochs[0].key_bytes == supplied
    assert ring._epochs[0].key_bytes is not supplied
    rendered = repr(ring) + repr(ring._epochs[0])
    assert supplied.hex() not in rendered
    assert "current" not in rendered
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_epoch_selection_boundaries_no_fallback_and_invalid_observation() -> None:
    ring = _ring(
        historical=(
            ("h1", _key(1), _T0, _T1),
            ("h2", _key(2), _T1, _T2),
        ),
        current_from=_T2,
    )
    assert ring._select_epoch(_T0 - timedelta(microseconds=1)) is None
    assert ring._select_epoch(_T0) is ring._epochs[0]
    assert ring._select_epoch(_T1 - timedelta(microseconds=1)) is ring._epochs[0]
    assert ring._select_epoch(_T1) is ring._epochs[1]
    assert ring._select_epoch(_T2 - timedelta(microseconds=1)) is ring._epochs[1]
    assert ring._select_epoch(_T2) is ring._epochs[2]
    assert ring._select_epoch(_T3) is ring._epochs[2]
    assert ring._select_epoch(datetime(2026, 1, 1)) is None
    assert ring._select_epoch(_DatetimeSubclass(2026, 1, 1, tzinfo=UTC)) is None


@pytest.mark.parametrize(
    ("metadata", "expected"),
    [
        (SafeBrowserClientMetadata(None, None), {"client_kind": "browser"}),
        (
            SafeBrowserClientMetadata("edge", None),
            {"client_kind": "browser", "browser_family": "edge"},
        ),
        (
            SafeBrowserClientMetadata(None, "windows"),
            {"client_kind": "browser", "operating_system_family": "windows"},
        ),
        (
            SafeBrowserClientMetadata("edge", "windows"),
            {
                "client_kind": "browser",
                "browser_family": "edge",
                "operating_system_family": "windows",
            },
        ),
    ],
)
def test_safe_metadata_mapping_is_closed_immutable_and_defensive(
    metadata: SafeBrowserClientMetadata,
    expected: dict[str, str],
) -> None:
    mapped = security._safe_browser_client_metadata_mapping(metadata)
    assert type(mapped) is MappingProxyType
    assert dict(mapped) == expected
    assert len(mapped) <= 3
    with pytest.raises(TypeError):
        mapped["raw_user_agent"] = "forbidden"  # type: ignore[index]


def test_safe_metadata_rejects_wrong_subclass_and_forged_values() -> None:
    _assert_input_invalid(security._safe_browser_client_metadata_mapping, object())
    _assert_input_invalid(
        security._safe_browser_client_metadata_mapping,
        _MetadataSubclass(None, None),
    )
    forged = SafeBrowserClientMetadata(None, None)
    object.__setattr__(forged, "browser_family", "raw-user-agent")
    _assert_input_invalid(security._safe_browser_client_metadata_mapping, forged)


def test_canonical_uuid_text_bytes_integer_and_timestamp_primitives() -> None:
    value = UUID("01234567-89ab-4cde-8fab-0123456789ab")
    assert security._encode_uuid(value) == value.bytes
    assert security._encode_variable_text("é") == b"\x00\x00\x00\x02\xc3\xa9"
    assert security._encode_variable_bytes(b"abc") == b"\x00\x00\x00\x03abc"
    assert security._encode_uint32(0) == b"\x00" * 4
    assert security._encode_uint32(0xFFFFFFFF) == b"\xff" * 4
    assert security._encode_signed_int64(-(1 << 63)) == b"\x80" + b"\x00" * 7
    assert security._encode_signed_int64((1 << 63) - 1) == b"\x7f" + b"\xff" * 7
    assert security._encode_timestamp(datetime(1970, 1, 1, tzinfo=UTC)) == b"\x00" * 8
    assert security._encode_timestamp(datetime(1970, 1, 1, 0, 0, 0, 1, tzinfo=UTC)) == (
        1
    ).to_bytes(8, "big", signed=True)
    assert security._encode_timestamp(
        datetime(1969, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)
    ) == (-1).to_bytes(8, "big", signed=True)
    offset = timezone(timedelta(hours=8))
    assert (
        security._encode_timestamp(datetime(1970, 1, 1, 8, 0, tzinfo=offset))
        == b"\x00" * 8
    )


@pytest.mark.parametrize(
    ("call", "value"),
    [
        (security._encode_uuid, "01234567-89ab-4cde-8fab-0123456789ab"),
        (security._encode_text_raw, "\ud800"),
        (security._encode_variable_bytes, bytearray(b"a")),
        (security._encode_uint32, True),
        (security._encode_uint32, _IntSubclass(1)),
        (security._encode_uint32, -1),
        (security._encode_uint32, 1 << 32),
        (security._encode_signed_int64, True),
        (security._encode_signed_int64, _IntSubclass(1)),
        (security._encode_signed_int64, -(1 << 63) - 1),
        (security._encode_signed_int64, 1 << 63),
        (security._encode_timestamp, datetime(1970, 1, 1)),
        (security._encode_timestamp, _DatetimeSubclass(1970, 1, 1, tzinfo=UTC)),
        (
            security._encode_timestamp,
            datetime.min.replace(tzinfo=timezone(timedelta(hours=1))),
        ),
    ],
)
def test_canonical_primitive_rejections_are_value_free(
    call: Any, value: object
) -> None:
    _assert_input_invalid(call, value)


def test_canonical_metadata_json_is_exact_and_rejects_open_json() -> None:
    metadata = MappingProxyType(
        {
            "operating_system_family": "windows",
            "client_kind": "browser",
            "browser_family": "edge",
        }
    )
    assert security._encode_safe_metadata_json(metadata) == (
        b'{"browser_family":"edge","client_kind":"browser",'
        b'"operating_system_family":"windows"}'
    )
    for invalid in (
        {},
        {"client_kind": "mobile"},
        {"client_kind": "browser", "raw_user_agent": "raw"},
        {"client_kind": "browser", "browser_family": 1},
        {"client_kind": "browser", "browser_family": {"nested": "no"}},
        {"client_kind": "browser", 1: "edge"},
    ):
        _assert_input_invalid(security._encode_safe_metadata_json, invalid)


def test_independent_known_answer_lock_and_replay_vectors() -> None:
    key = bytes(range(0x00, 0x20))
    ring = AuthMutationHmacKeyring(
        current_key_id="kat",
        current_key_bytes=key,
        current_effective_from=datetime(2026, 1, 1, tzinfo=UTC),
    )
    observed_at = datetime(2026, 9, 4, 12, 34, 56, 123456, tzinfo=UTC)
    epoch = ring._select_epoch(observed_at)
    assert epoch is not None
    issuer = "https://issuer.example/"
    subject = "subject-123"
    email = NormalizedVerifiedEmail("strasse@xn--bcher-kva.example")
    attempt = UUID("01234567-89ab-4cde-8fab-0123456789ab")
    user = UUID("11111111-2222-4333-8444-555555555555")
    external_identity = UUID("66666666-7777-4888-8999-aaaaaaaaaaaa")
    session = UUID("bbbbbbbb-cccc-4ddd-8eee-ffffffffffff")
    token_hash = bytes(range(0x20, 0x40))
    metadata = security._safe_browser_client_metadata_mapping(
        SafeBrowserClientMetadata("edge", "windows")
    )
    completed = UUID("10000000-0000-4000-8000-000000000001")
    activated = UUID("20000000-0000-4000-8000-000000000002")
    issued = UUID("30000000-0000-4000-8000-000000000003")
    failed = UUID("40000000-0000-4000-8000-000000000004")
    login = UUID("50000000-0000-4000-8000-000000000005")
    terminal = UUID("60000000-0000-4000-8000-000000000006")
    correlation = UUID("70000000-0000-4000-8000-000000000007")

    identity_message = _frame(issuer.encode()) + _frame(subject.encode())
    email_message = _frame(email.normalized_email.encode())
    user_message = user.bytes
    digest_message = _frame(token_hash)
    manual_lock_messages = (
        (b"gmi.auth.lock.identity.v1\x00", identity_message),
        (b"gmi.auth.lock.normalized-email.v1\x00", email_message),
        (b"gmi.auth.lock.user-session-set.v1\x00", user_message),
        (b"gmi.auth.lock.session-digest.v1\x00", digest_message),
    )
    manual_lock_hmacs = tuple(
        hmac.new(key, domain + message, hashlib.sha256).digest()
        for domain, message in manual_lock_messages
    )
    assert tuple(value.hex() for value in manual_lock_hmacs) == (
        "3e1a936a3affb6ba3f34e382fc94116900efa4e7b1f5e6610bd99a3e54b2cbc6",
        "d684caa59fe4d08da8fe462292883848afbc2f115008d23e945d1fffa80eb17c",
        "db8afe9ffe704f823c10b46889e24657ef355c99a503fe21acc35abf4bcfc07c",
        "6fe76ec1369780f01e491c64a73e163ae7def3632629b931d6b8166a0756eccd",
    )
    expected_locks = tuple(
        int.from_bytes(value[:8], "big", signed=True) for value in manual_lock_hmacs
    )
    assert expected_locks == (
        4475051264211662522,
        -2989041439966179187,
        -2627007469495234686,
        8063535433953804528,
    )
    actual_locks = (
        security._derive_identity_lock_key(epoch, issuer=issuer, subject=subject),
        security._derive_normalized_email_lock_key(epoch, normalized_email=email),
        security._derive_user_session_set_lock_key(epoch, user_id=user),
        security._derive_session_digest_lock_key(epoch, session_token_hash=token_hash),
    )
    assert actual_locks == expected_locks

    metadata_json = json.dumps(
        {
            "browser_family": "edge",
            "client_kind": "browser",
            "operating_system_family": "windows",
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    activation_payload = b"".join(
        (
            attempt.bytes,
            _frame(subject.encode()),
            _frame(email.normalized_email.encode()),
            expected_locks[0].to_bytes(8, "big", signed=True),
            expected_locks[1].to_bytes(8, "big", signed=True),
            expected_locks[3].to_bytes(8, "big", signed=True),
            user.bytes,
            external_identity.bytes,
            session.bytes,
            _frame(token_hash),
            _frame(metadata_json),
            _manual_timestamp(observed_at),
            completed.bytes,
            activated.bytes,
            issued.bytes,
            failed.bytes,
            correlation.bytes,
        )
    )
    assert len(activation_payload) == 349
    expected_activation = hmac.new(
        key,
        b"gmi.auth.activation-replay.v1\x00" + activation_payload,
        hashlib.sha256,
    ).digest()
    assert expected_activation.hex() == (
        "917d743529a2b08ba14ffb777573475ade24eefe19beccc26f974d4f37a0dfbb"
    )
    assert (
        security._derive_activation_replay_digest(
            epoch,
            authorization_attempt_id=attempt,
            provider_subject=subject,
            normalized_email=email,
            identity_lock_key=expected_locks[0],
            email_lock_key=expected_locks[1],
            session_lock_key=expected_locks[3],
            user_id=user,
            external_identity_id=external_identity,
            session_id=session,
            session_token_hash=token_hash,
            safe_client_metadata=metadata,
            observed_at=observed_at,
            self_registration_completed_event_id=completed,
            account_activated_event_id=activated,
            session_issued_event_id=issued,
            self_registration_failed_event_id=failed,
            correlation_id=correlation,
        )
        == expected_activation
    )

    sign_in_raw_fields = (
        attempt.bytes,
        issuer.encode(),
        subject.encode(),
        email.normalized_email.encode(),
        expected_locks[0].to_bytes(8, "big", signed=True),
        expected_locks[1].to_bytes(8, "big", signed=True),
        expected_locks[2].to_bytes(8, "big", signed=True),
        expected_locks[3].to_bytes(8, "big", signed=True),
        external_identity.bytes,
        user.bytes,
        session.bytes,
        token_hash,
        metadata_json,
        _manual_timestamp(observed_at),
        login.bytes,
        issued.bytes,
        terminal.bytes,
        correlation.bytes,
        (10).to_bytes(4, "big", signed=False),
        b"stable-lrs-eviction-v1",
    )
    sign_in_payload = b"".join(_frame(value) for value in sign_in_raw_fields)
    assert len(sign_in_payload) == 454
    expected_sign_in = hmac.new(
        key,
        b"gmi.auth.sign-in-session-replay.v2\x00" + sign_in_payload,
        hashlib.sha256,
    ).digest()
    assert expected_sign_in.hex() == (
        "c5a96274c9547133e0fc6fcedefbbe1369b109b33c5cc84cfc1a28341fa7e8bb"
    )
    assert (
        security._derive_sign_in_replay_digest(
            epoch,
            authorization_attempt_id=attempt,
            provider_issuer=issuer,
            provider_subject=subject,
            normalized_email=email,
            identity_lock_key=expected_locks[0],
            email_lock_key=expected_locks[1],
            user_session_set_lock_key=expected_locks[2],
            session_digest_lock_key=expected_locks[3],
            expected_external_identity_id=external_identity,
            expected_user_id=user,
            session_id=session,
            session_token_hash=token_hash,
            safe_client_metadata=metadata,
            observed_at=observed_at,
            login_succeeded_event_id=login,
            session_issued_event_id=issued,
            terminal_event_id=terminal,
            correlation_id=correlation,
        )
        == expected_sign_in
    )


def test_lock_derivations_are_deterministic_domain_and_epoch_separated() -> None:
    epoch = _selected_epoch(_key(1))
    other_epoch = _selected_epoch(_key(2))
    email = NormalizedVerifiedEmail("user@example.com")
    user = UUID("11111111-2222-4333-8444-555555555555")
    token_hash = _key(9)
    first = security._derive_identity_lock_key(
        epoch, issuer="https://issuer.example/", subject="subject"
    )
    assert first == security._derive_identity_lock_key(
        epoch, issuer="https://issuer.example/", subject="subject"
    )
    assert first != security._derive_identity_lock_key(
        epoch, issuer="https://issuer.example/", subject="different"
    )
    assert first != security._derive_identity_lock_key(
        other_epoch, issuer="https://issuer.example/", subject="subject"
    )
    values = {
        first,
        security._derive_normalized_email_lock_key(epoch, normalized_email=email),
        security._derive_user_session_set_lock_key(epoch, user_id=user),
        security._derive_session_digest_lock_key(epoch, session_token_hash=token_hash),
    }
    assert len(values) == 4


def test_lock_builders_reject_wrong_epoch_and_inputs() -> None:
    epoch = _selected_epoch()
    email = NormalizedVerifiedEmail("user@example.com")
    _assert_input_invalid(
        security._derive_identity_lock_key,
        object(),
        issuer="https://issuer.example/",
        subject="subject",
    )
    for issuer, subject in (("", "subject"), ("https://issuer.example/", "é")):
        _assert_input_invalid(
            security._derive_identity_lock_key,
            epoch,
            issuer=issuer,
            subject=subject,
        )
    _assert_input_invalid(
        security._derive_normalized_email_lock_key,
        epoch,
        normalized_email="user@example.com",
    )
    _assert_input_invalid(
        security._derive_user_session_set_lock_key,
        epoch,
        user_id=str(UUID(int=1)),
    )
    _assert_input_invalid(
        security._derive_session_digest_lock_key,
        epoch,
        session_token_hash=b"short",
    )
    assert security._derive_normalized_email_lock_key(
        epoch, normalized_email=email
    ) == security._derive_normalized_email_lock_key(epoch, normalized_email=email)


def test_replay_digest_changes_for_event_time_metadata_and_epoch() -> None:
    epoch = _selected_epoch(_key(1))
    other_epoch = _selected_epoch(_key(2))
    email = NormalizedVerifiedEmail("user@example.com")
    base: dict[str, object] = {
        "authorization_attempt_id": UUID(int=1),
        "provider_subject": "subject",
        "normalized_email": email,
        "identity_lock_key": 1,
        "email_lock_key": 2,
        "session_lock_key": 3,
        "user_id": UUID(int=2),
        "external_identity_id": UUID(int=3),
        "session_id": UUID(int=4),
        "session_token_hash": _key(4),
        "safe_client_metadata": MappingProxyType({"client_kind": "browser"}),
        "observed_at": _T1,
        "self_registration_completed_event_id": UUID(int=5),
        "account_activated_event_id": UUID(int=6),
        "session_issued_event_id": UUID(int=7),
        "self_registration_failed_event_id": UUID(int=8),
        "correlation_id": UUID(int=9),
    }
    first = security._derive_activation_replay_digest(epoch, **base)  # type: ignore[arg-type]
    assert first == security._derive_activation_replay_digest(
        epoch,
        **base,  # type: ignore[arg-type]
    )
    assert first != security._derive_activation_replay_digest(
        other_epoch,
        **base,  # type: ignore[arg-type]
    )
    for name, changed in (
        ("session_issued_event_id", UUID(int=70)),
        ("correlation_id", UUID(int=90)),
        ("observed_at", _T1 + timedelta(microseconds=1)),
        (
            "safe_client_metadata",
            MappingProxyType({"client_kind": "browser", "browser_family": "edge"}),
        ),
    ):
        mutated = {**base, name: changed}
        assert first != security._derive_activation_replay_digest(
            epoch,
            **mutated,  # type: ignore[arg-type]
        )


def test_sign_in_replay_is_deterministic_and_binds_event_time_metadata_epoch() -> None:
    epoch = _selected_epoch(_key(1))
    other_epoch = _selected_epoch(_key(2))
    base: dict[str, object] = {
        "authorization_attempt_id": UUID(int=1),
        "provider_issuer": "https://issuer.example/",
        "provider_subject": "subject",
        "normalized_email": NormalizedVerifiedEmail("user@example.com"),
        "identity_lock_key": 1,
        "email_lock_key": 2,
        "user_session_set_lock_key": 3,
        "session_digest_lock_key": 4,
        "expected_external_identity_id": UUID(int=2),
        "expected_user_id": UUID(int=3),
        "session_id": UUID(int=4),
        "session_token_hash": _key(4),
        "safe_client_metadata": MappingProxyType({"client_kind": "browser"}),
        "observed_at": _T1,
        "login_succeeded_event_id": UUID(int=5),
        "session_issued_event_id": UUID(int=6),
        "terminal_event_id": UUID(int=7),
        "correlation_id": UUID(int=8),
    }
    first = security._derive_sign_in_replay_digest(epoch, **base)  # type: ignore[arg-type]
    assert first == security._derive_sign_in_replay_digest(
        epoch,
        **base,  # type: ignore[arg-type]
    )
    assert first != security._derive_sign_in_replay_digest(
        other_epoch,
        **base,  # type: ignore[arg-type]
    )
    for name, changed in (
        ("terminal_event_id", UUID(int=70)),
        ("correlation_id", UUID(int=80)),
        ("observed_at", _T1 + timedelta(microseconds=1)),
        (
            "safe_client_metadata",
            MappingProxyType({"client_kind": "browser", "browser_family": "edge"}),
        ),
    ):
        mutated = {**base, name: changed}
        assert first != security._derive_sign_in_replay_digest(
            epoch,
            **mutated,  # type: ignore[arg-type]
        )


def test_sign_in_capacity_constants_are_hardcoded_and_v2_only() -> None:
    signature = inspect.signature(security._derive_sign_in_replay_digest)
    assert "active_session_maximum" not in signature.parameters
    assert "capacity_mode" not in signature.parameters
    source = inspect.getsource(security._derive_sign_in_replay_digest)
    assert "_SIGN_IN_ACTIVE_SESSION_MAXIMUM" in source
    assert "_SIGN_IN_CAPACITY_MODE" in source
    assert security._SIGN_IN_ACTIVE_SESSION_MAXIMUM == 10
    assert security._SIGN_IN_CAPACITY_MODE == "stable-lrs-eviction-v1"
    assert security._SIGN_IN_REPLAY_DOMAIN == "gmi.auth.sign-in-session-replay.v2"
    assert "sign-in-session-replay.v1" not in inspect.getsource(security)


def test_static_privacy_dependency_and_no_hidden_io_boundaries() -> None:
    source = inspect.getsource(security)
    assert "bytes(range(0x00, 0x20))" not in source
    assert "secrets" not in source
    assert "token_bytes" not in source
    for forbidden in (
        "sqlalchemy",
        "alembic",
        "fastapi",
        "starlette",
        "httpx",
        "socket",
        "logging",
        "os.environ",
        "getenv",
        "storage.",
        "unitofwork",
        "gateway",
        "auth0",
    ):
        assert forbidden not in source.casefold()
    for domain in (
        "gmi.auth.lock.identity.v1",
        "gmi.auth.lock.normalized-email.v1",
        "gmi.auth.lock.user-session-set.v1",
        "gmi.auth.lock.session-digest.v1",
        "gmi.auth.activation-replay.v1",
        "gmi.auth.sign-in-session-replay.v2",
    ):
        assert source.count(domain) == 1
