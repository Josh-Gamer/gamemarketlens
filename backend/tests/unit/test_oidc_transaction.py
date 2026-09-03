from __future__ import annotations

import ast
import base64
import hmac as stdlib_hmac
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest
from cryptography.exceptions import InvalidTag

import game_market_intel.authentication as authentication
import game_market_intel.authentication.oidc_transaction as module
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
    _build_pkce_aad,
    _canonical_base64url_encode,
    _decode_transaction_cookie,
    _decode_transaction_cookie_wire,
    _derive_handle_digest,
    _derive_nonce_digest,
    _derive_pkce_challenge,
    _derive_state_digest,
    _encode_pkce_verifier,
    _encode_transaction_cookie,
    _seal_pkce_verifier,
    _strict_canonical_base64url_decode,
    _unseal_pkce_verifier,
    _unseal_pkce_verifier_from_keyring,
)

_ERROR = "invalid OIDC transaction material"
_NOW = datetime(2026, 9, 3, 10, tzinfo=UTC)


class _StringSubclass(str):
    pass


class _BytesSubclass(bytes):
    pass


class _TupleSubclass(tuple[object, ...]):
    pass


class _DatetimeSubclass(datetime):
    pass


def _hmac_keyring(
    *,
    retiring: tuple[tuple[str, bytes, bytes, bytes, datetime], ...] = (),
) -> OidcTransactionHmacKeyring:
    return OidcTransactionHmacKeyring(
        active_bundle_key_id="active_1",
        active_handle_key_bytes=bytes(bytearray(b"h" * 32)),
        active_state_key_bytes=bytes(bytearray(b"s" * 32)),
        active_nonce_key_bytes=bytes(bytearray(b"n" * 32)),
        retiring_bundles=retiring,
    )


def _sealing_keyring(
    *,
    retiring: tuple[tuple[str, bytes, datetime], ...] = (),
) -> OidcPkceSealingKeyring:
    return OidcPkceSealingKeyring(
        active_key_id="seal_1",
        active_key_bytes=bytes(bytearray(b"a" * 32)),
        retiring_keys=retiring,
    )


def test_transaction_hmac_keyring_is_exact_frozen_slotted_and_private() -> None:
    ring = _hmac_keyring()
    assert repr(ring) == "OidcTransactionHmacKeyring()"
    assert not hasattr(ring, "__dict__")
    assert tuple(field.name for field in fields(ring)) == ("_active", "_records")
    active = ring._active_bundle()
    assert active.bundle_key_id == "active_1"
    assert active.state == "active"
    assert active.retired_at is None
    assert active.handle_key_bytes == b"h" * 32
    assert active.handle_key_bytes is not b"h" * 32
    with pytest.raises(FrozenInstanceError):
        ring._active = active  # type: ignore[misc]


@pytest.mark.parametrize(
    "arguments",
    (
        {"active_bundle_key_id": "short"},
        {"active_bundle_key_id": "bad.dot!"},
        {"active_bundle_key_id": _StringSubclass("active_1")},
        {"active_handle_key_bytes": b"h" * 31},
        {"active_handle_key_bytes": bytearray(b"h" * 32)},
        {"active_handle_key_bytes": _BytesSubclass(b"h" * 32)},
        {"active_state_key_bytes": b"h" * 32},
        {"active_nonce_key_bytes": b"h" * 32},
        {"retiring_bundles": []},
        {"retiring_bundles": _TupleSubclass()},
        {"retiring_bundles": (("retire_1", b"1" * 32),)},
        {
            "retiring_bundles": tuple(
                (f"retire_{index}", b"h" * 32, b"s" * 32, b"n" * 32, _NOW)
                for index in range(3)
            )
        },
    ),
)
def test_transaction_hmac_keyring_rejects_noncanonical_shapes(
    arguments: dict[str, object],
) -> None:
    values: dict[str, object] = {
        "active_bundle_key_id": "active_1",
        "active_handle_key_bytes": b"h" * 32,
        "active_state_key_bytes": b"s" * 32,
        "active_nonce_key_bytes": b"n" * 32,
    }
    values.update(arguments)
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        OidcTransactionHmacKeyring(**values)  # type: ignore[arg-type]


def test_transaction_hmac_retiring_boundaries_and_utc_normalization() -> None:
    retired_local = datetime(
        2026,
        9,
        3,
        18,
        tzinfo=timezone(timedelta(hours=8)),
    )
    ring = _hmac_keyring(
        retiring=(("retire_1", b"1" * 32, b"2" * 32, b"3" * 32, retired_local),)
    )
    retired = ring._records[1]
    assert retired.retired_at == _NOW
    assert retired.retired_at is not None and retired.retired_at.tzinfo is UTC
    assert ring._verification_bundle("active_1", observed_at=_NOW) is ring._active
    assert ring._verification_bundle("retire_1", observed_at=_NOW) is retired
    assert (
        ring._verification_bundle(
            "retire_1", observed_at=_NOW + timedelta(minutes=10) - timedelta.resolution
        )
        is retired
    )
    assert (
        ring._verification_bundle("retire_1", observed_at=_NOW + timedelta(minutes=10))
        is None
    )
    assert (
        ring._verification_bundle("retire_1", observed_at=_NOW - timedelta.resolution)
        is None
    )
    assert ring._verification_bundle("unknown_", observed_at=_NOW) is None
    assert ring._verification_bundle("retire_1", observed_at=datetime.now()) is None


@pytest.mark.parametrize(
    "retired_at",
    (datetime(2026, 9, 3), _DatetimeSubclass(2026, 9, 3, tzinfo=UTC)),
)
def test_transaction_hmac_rejects_invalid_retirement_time(
    retired_at: datetime,
) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _hmac_keyring(
            retiring=(("retire_1", b"1" * 32, b"2" * 32, b"3" * 32, retired_at),)
        )


def test_transaction_hmac_ids_are_unique_and_defensively_copied() -> None:
    handle = bytes(bytearray(b"1" * 32))
    ring = OidcTransactionHmacKeyring(
        active_bundle_key_id="active_1",
        active_handle_key_bytes=handle,
        active_state_key_bytes=b"2" * 32,
        active_nonce_key_bytes=b"3" * 32,
    )
    assert ring._active.handle_key_bytes is not handle
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _hmac_keyring(retiring=(("active_1", b"1" * 32, b"2" * 32, b"3" * 32, _NOW),))


@pytest.mark.parametrize(
    "arguments",
    (
        {"active_key_id": ""},
        {"active_key_id": "x" * 17},
        {"active_key_id": "bad key"},
        {"active_key_id": _StringSubclass("seal_1")},
        {"active_key_bytes": b"a" * 31},
        {"active_key_bytes": bytearray(b"a" * 32)},
        {"active_key_bytes": _BytesSubclass(b"a" * 32)},
        {"retiring_keys": []},
        {"retiring_keys": _TupleSubclass()},
        {"retiring_keys": (("retire", b"b" * 32),)},
        {
            "retiring_keys": tuple(
                (f"retire{index}", b"b" * 32, _NOW) for index in range(3)
            )
        },
    ),
)
def test_sealing_keyring_rejects_noncanonical_shapes(
    arguments: dict[str, object],
) -> None:
    values: dict[str, object] = {
        "active_key_id": "seal_1",
        "active_key_bytes": b"a" * 32,
    }
    values.update(arguments)
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        OidcPkceSealingKeyring(**values)  # type: ignore[arg-type]


def test_sealing_keyring_active_retiring_and_removal_contract() -> None:
    active_source = bytes(bytearray(b"a" * 32))
    ring = OidcPkceSealingKeyring(
        active_key_id="seal_1",
        active_key_bytes=active_source,
        retiring_keys=(("old_1", b"b" * 32, _NOW),),
    )
    assert repr(ring) == "OidcPkceSealingKeyring()"
    assert not hasattr(ring, "__dict__")
    assert ring._active_key().key_bytes is not active_source
    assert ring._decryption_key("seal_1", observed_at=_NOW) is ring._active
    assert ring._decryption_key("old_1", observed_at=_NOW) is ring._records[1]
    assert (
        ring._decryption_key(
            "old_1", observed_at=_NOW + timedelta(minutes=10) - timedelta.resolution
        )
        is ring._records[1]
    )
    assert (
        ring._decryption_key("old_1", observed_at=_NOW + timedelta(minutes=10)) is None
    )
    assert ring._decryption_key("removed", observed_at=_NOW) is None
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        OidcPkceSealingKeyring(
            active_key_id="seal_1",
            active_key_bytes=b"a" * 32,
            retiring_keys=(("seal_1", b"b" * 32, _NOW),),
        )


def test_canonical_base64url_vectors_and_round_trip() -> None:
    raw = bytes(range(32))
    encoded = _canonical_base64url_encode(raw, decoded_length=32)
    assert encoded == "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"
    assert len(encoded) == 43
    assert "=" not in encoded
    assert _strict_canonical_base64url_decode(encoded, decoded_length=32) == raw


@pytest.mark.parametrize(
    "value",
    (
        "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=",
        " AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8",
        "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8\n",
        "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh+",
        "é" * 43,
        "A" * 42,
        "A" * 44,
        "A" * 42 + "B",
        _StringSubclass("A" * 43),
    ),
)
def test_canonical_base64url_rejects_invalid_or_noncanonical_wire(
    value: str,
) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _strict_canonical_base64url_decode(value, decoded_length=32)


@pytest.mark.parametrize(
    "value",
    (bytearray(32), _BytesSubclass(b"a" * 32), b"a" * 31, b"a" * 33),
)
def test_canonical_base64url_rejects_invalid_raw_values(value: object) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _canonical_base64url_encode(value, decoded_length=32)  # type: ignore[arg-type]


def test_k2_cookie_wire_is_exact_and_strict() -> None:
    raw = bytes(range(32))
    wire = _encode_transaction_cookie("active_1", raw)
    assert wire == "t1.active_1.AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"
    assert len(wire) == 55
    assert wire.count(".") == 2
    decoded = _decode_transaction_cookie_wire(wire)
    assert decoded.bundle_key_id == "active_1"
    assert decoded.raw_handle == raw


@pytest.mark.parametrize(
    "wire",
    (
        None,
        b"t1.active_1." + b"A" * 43,
        _StringSubclass("t1.active_1." + "A" * 43),
        "s1.active_1." + "A" * 43,
        "t1.short." + "A" * 43,
        "t1.active_1." + "A" * 42,
        "t1.active_1." + "A" * 43 + "=",
        "t1.active_1.extra." + "A" * 43,
        "prefix.t1.active_1." + "A" * 43,
        "t1.active_1." + "A" * 42 + "B",
    ),
)
def test_k2_cookie_wire_rejects_wrong_shape(wire: object) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _decode_transaction_cookie_wire(wire)


def test_k2_cookie_key_selection_honors_retiring_boundary() -> None:
    ring = _hmac_keyring(
        retiring=(("retire_1", b"1" * 32, b"2" * 32, b"3" * 32, _NOW),)
    )
    wire = _encode_transaction_cookie("retire_1", b"r" * 32)
    decoded, bundle = _decode_transaction_cookie(wire, keyring=ring, observed_at=_NOW)
    assert decoded.raw_handle == b"r" * 32
    assert bundle.bundle_key_id == "retire_1"
    for observed in (_NOW - timedelta.resolution, _NOW + timedelta(minutes=10)):
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            _decode_transaction_cookie(wire, keyring=ring, observed_at=observed)
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _decode_transaction_cookie(
            _encode_transaction_cookie("removed_", b"r" * 32),
            keyring=ring,
            observed_at=_NOW,
        )


def test_hmac_domains_have_exact_known_vectors_and_lengths() -> None:
    raw = b"\x04" * 32
    handle = _derive_handle_digest(b"\x01" * 32, raw)
    state = _derive_state_digest(b"\x02" * 32, raw)
    nonce = _derive_nonce_digest(b"\x03" * 32, raw)
    assert (
        handle.hex()
        == "c4e55fec459e484e2b90d962eb46e3ad72d7141649ff72f1a92c0e3f2e41e3cf"
    )
    assert (
        state.hex()
        == "8c76e72ac940d69cb5b87d60c01f2e4b924cff67b100ac1371a98f6508d4a7e5"
    )
    assert (
        nonce.hex()
        == "75d15176debbf2f8f5b03894108073a7a88bc2756f0421b0fe4de797b6b74c52"
    )
    assert len(handle) == len(state) == len(nonce) == 32
    assert len({handle, state, nonce}) == 3


@pytest.mark.parametrize("length", (0, 31, 33))
def test_hmac_rejects_wrong_key_or_raw_length(length: int) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _derive_handle_digest(b"k" * length, b"r" * 32)
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _derive_handle_digest(b"k" * 32, b"r" * length)


def test_strict_local_equality_uses_compare_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[object, object]] = []
    original = stdlib_hmac.compare_digest

    def probe(left: bytes, right: bytes) -> bool:
        calls.append((left, right))
        return original(left, right)

    monkeypatch.setattr(stdlib_hmac, "compare_digest", probe)
    _hmac_keyring()
    encoded = _canonical_base64url_encode(b"x" * 32, decoded_length=32)
    _strict_canonical_base64url_decode(encoded, decoded_length=32)
    assert len(calls) == 4


def test_pkce_rfc_7636_appendix_b_vector() -> None:
    raw = bytes(
        [
            116,
            24,
            223,
            180,
            151,
            153,
            224,
            37,
            79,
            250,
            96,
            125,
            216,
            173,
            187,
            186,
            22,
            212,
            37,
            77,
            105,
            214,
            191,
            240,
            91,
            88,
            5,
            88,
            83,
            132,
            141,
            121,
        ]
    )
    verifier = _encode_pkce_verifier(raw)
    assert verifier == "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert len(verifier) == 43 and verifier.isascii() and "=" not in verifier
    assert _derive_pkce_challenge(verifier) == (
        "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    )


def _fixed_aad() -> bytes:
    return _build_pkce_aad(
        authorization_attempt_id=UUID("00112233-4455-6677-8899-aabbccddeeff"),
        provider_issuer="https://issuer.example",
        client_identity="client-id",
        sealing_key_id="seal_1",
    )


def test_aad_exact_vector_and_maximum() -> None:
    aad = _fixed_aad()
    assert len(module._PKCE_AAD_DOMAIN) == 25
    assert aad.hex() == (
        "676d692e6f6964632e706b63652d656e76656c6f70652e763100"
        "00112233445566778899aabbccddeeff001668747470733a2f2f69"
        "73737565722e6578616d706c650009636c69656e742d6964067365"
        "616c5f31"
    )
    maximum = _build_pkce_aad(
        authorization_attempt_id=UUID(int=0),
        provider_issuer="é" * 1024,
        client_identity="c" * 255,
        sealing_key_id="k" * 16,
    )
    assert len(maximum) == 2366


@pytest.mark.parametrize(
    ("field", "value"),
    (
        ("authorization_attempt_id", "not-a-uuid"),
        ("provider_issuer", ""),
        ("provider_issuer", " issuer"),
        ("provider_issuer", "\x7fissuer"),
        ("provider_issuer", "é" * 1025),
        ("client_identity", ""),
        ("client_identity", "c" * 256),
        ("sealing_key_id", ""),
        ("sealing_key_id", "k" * 17),
    ),
)
def test_aad_rejects_invalid_shapes(field: str, value: object) -> None:
    arguments: dict[str, object] = {
        "authorization_attempt_id": UUID(int=0),
        "provider_issuer": "https://issuer.example",
        "client_identity": "client-id",
        "sealing_key_id": "seal_1",
    }
    arguments[field] = value
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _build_pkce_aad(**arguments)  # type: ignore[arg-type]


def test_aes_gcm_exact_envelope_vector_and_unseal() -> None:
    envelope = _seal_pkce_verifier(
        b"\x07" * 32,
        nonce=b"\x06" * 12,
        key_bytes=b"\x05" * 32,
        aad=_fixed_aad(),
    )
    assert envelope.hex() == (
        "010606060606060606060606069dbc7d765e8ee50aa46af4b2192ba7b38f97c0c5"
        "e1ef89aac4d74b10425fec709ff947e71178bce6cb573176e983e138"
    )
    assert len(envelope) == 61
    assert envelope[0] == 1
    assert envelope[1:13] == b"\x06" * 12
    assert len(envelope[13:45]) == 32
    assert len(envelope[45:]) == 16
    assert (
        _unseal_pkce_verifier(envelope, key_bytes=b"\x05" * 32, aad=_fixed_aad())
        == b"\x07" * 32
    )


def test_aes_gcm_fails_closed_for_wrong_key_aad_and_each_envelope_region() -> None:
    envelope = _seal_pkce_verifier(
        b"v" * 32,
        nonce=b"n" * 12,
        key_bytes=b"k" * 32,
        aad=_fixed_aad(),
    )
    wrong_aad = _build_pkce_aad(
        authorization_attempt_id=UUID("00112233-4455-6677-8899-aabbccddee00"),
        provider_issuer="https://issuer.example",
        client_identity="client-id",
        sealing_key_id="seal_1",
    )
    for key, aad in ((b"x" * 32, _fixed_aad()), (b"k" * 32, wrong_aad)):
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            _unseal_pkce_verifier(envelope, key_bytes=key, aad=aad)
    for index in (0, 1, 13, 60):
        tampered = bytearray(envelope)
        tampered[index] ^= 1
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            _unseal_pkce_verifier(
                bytes(tampered),
                key_bytes=b"k" * 32,
                aad=_fixed_aad(),
            )
    for invalid in (envelope[:-1], envelope + b"x", bytearray(envelope)):
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            _unseal_pkce_verifier(
                invalid,  # type: ignore[arg-type]
                key_bytes=b"k" * 32,
                aad=_fixed_aad(),
            )


def test_active_and_retiring_sealing_keys_decrypt_only_within_window() -> None:
    ring = OidcPkceSealingKeyring(
        active_key_id="new",
        active_key_bytes=b"n" * 32,
        retiring_keys=(("old", b"o" * 32, _NOW),),
    )
    aad = _build_pkce_aad(
        authorization_attempt_id=UUID(int=1),
        provider_issuer="https://issuer.example",
        client_identity="client",
        sealing_key_id="old",
    )
    envelope = _seal_pkce_verifier(
        b"v" * 32,
        nonce=b"q" * 12,
        key_bytes=b"o" * 32,
        aad=aad,
    )
    assert (
        _unseal_pkce_verifier_from_keyring(
            envelope,
            sealing_key_id="old",
            keyring=ring,
            observed_at=_NOW,
            aad=aad,
        )
        == b"v" * 32
    )
    for key_id, observed in (
        ("old", _NOW + timedelta(minutes=10)),
        ("removed", _NOW),
    ):
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            _unseal_pkce_verifier_from_keyring(
                envelope,
                sealing_key_id=key_id,
                keyring=ring,
                observed_at=observed,
                aad=aad,
            )


def test_transaction_privacy_package_boundary_and_forbidden_imports(
    capsys: pytest.CaptureFixture[str],
) -> None:
    ring = _hmac_keyring()
    sealing = _sealing_keyring()
    assert repr(ring) == "OidcTransactionHmacKeyring()"
    assert repr(sealing) == "OidcPkceSealingKeyring()"
    with pytest.raises(ValueError) as raised:
        _decode_transaction_cookie_wire("private-wire")
    assert str(raised.value) == _ERROR
    assert capsys.readouterr() == ("", "")
    for name in (
        "OidcTransactionHmacKeyring",
        "OidcPkceSealingKeyring",
    ):
        assert name not in authentication.__all__
        assert not hasattr(authentication, name)
    for value in (ring, sealing):
        for serializer in ("as_dict", "model_dump", "dict", "json"):
            assert not hasattr(value, serializer)

    source = Path(module.__file__).read_text(encoding="utf-8")
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    }
    assert imported.isdisjoint(
        {
            "fastapi",
            "starlette",
            "sqlalchemy",
            "alembic",
            "httpx",
            "jwt",
            "logging",
            "socket",
            "requests",
        }
    )


def test_invalid_tag_is_mapped_to_the_single_value_free_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _AesProbe:
        def __init__(self, _key: bytes) -> None:
            pass

        def decrypt(self, _nonce: bytes, _ciphertext: bytes, _aad: bytes) -> bytes:
            raise InvalidTag

    monkeypatch.setattr(module, "AESGCM", _AesProbe)
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        _unseal_pkce_verifier(
            b"\x01" + b"x" * 60,
            key_bytes=b"k" * 32,
            aad=_fixed_aad(),
        )


def test_base64_reference_encoding_matches_standard_library() -> None:
    raw = b"z" * 32
    assert _canonical_base64url_encode(raw, decoded_length=32) == (
        base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    )
