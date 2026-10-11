from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone
from types import MappingProxyType
from typing import cast

import jwt
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

import game_market_intel.authentication as authentication
import game_market_intel.authentication.oidc_jwt as oidc_jwt
from game_market_intel.authentication.oidc_discovery import ValidatedOidcJwk
from game_market_intel.authentication.oidc_json import _deep_freeze_oidc_json
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy,
    OidcValidatedIdTokenClaims,
    _claim_validation_timestamp,
    _construct_rsa_public_key,
    _OidcIdTokenValidationError,
    _OidcProviderClaimPolicyError,
    _OidcProviderKeyError,
    _preparse_oidc_id_token,
    _validate_preparsed_oidc_id_token,
)

_ISSUER = "https://issuer.example"
_CLIENT = "client-id"
_NOW = datetime(2026, 9, 4, 8, tzinfo=UTC)
_NOW_SECONDS = int(_NOW.timestamp())
_NONCE = base64.urlsafe_b64encode(b"n" * 32).rstrip(b"=").decode()
_ACCESS = "access-token"
_CODE = "authorization-code"
_KID = "key-1"
_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PUBLIC_NUMBERS = _PRIVATE_KEY.public_key().public_numbers()
_JWK = ValidatedOidcJwk(_KID, _PUBLIC_NUMBERS.n, _PUBLIC_NUMBERS.e)


def _hash_claim(value: str) -> str:
    return (
        base64.urlsafe_b64encode(hashlib.sha256(value.encode("ascii")).digest()[:16])
        .rstrip(b"=")
        .decode()
    )


def _claims() -> dict[str, object]:
    return {
        "iss": _ISSUER,
        "sub": "subject-1",
        "aud": _CLIENT,
        "exp": _NOW_SECONDS + 300,
        "iat": _NOW_SECONDS,
        "email": "person@example.test",
        "email_verified": True,
        "nonce": _NONCE,
    }


def _token(
    *,
    claims: dict[str, object] | None = None,
    headers: dict[str, object] | None = None,
    key: rsa.RSAPrivateKey = _PRIVATE_KEY,
    algorithm: str = "RS256",
) -> str:
    selected_headers: dict[str, object] = {"kid": _KID, "typ": "JWT"}
    if headers is not None:
        selected_headers = headers
    selected_headers = {"alg": algorithm, **selected_headers}
    header = base64.urlsafe_b64encode(
        json.dumps(selected_headers, separators=(",", ":")).encode()
    ).rstrip(b"=")
    payload = base64.urlsafe_b64encode(
        json.dumps(claims or _claims(), separators=(",", ":")).encode()
    ).rstrip(b"=")
    signing_input = header + b"." + payload
    signature = key.sign(signing_input, PKCS1v15(), hashes.SHA256())
    return (
        signing_input + b"." + base64.urlsafe_b64encode(signature).rstrip(b"=")
    ).decode()


def _validate(
    token: str,
    *,
    jwk: ValidatedOidcJwk = _JWK,
    expected_issuer: str = _ISSUER,
    client_identity: str = _CLIENT,
    now: int = _NOW_SECONDS,
    access_token: str = _ACCESS,
    authorization_code: str = _CODE,
    policy: OidcProviderClaimPolicy | None = None,
) -> OidcValidatedIdTokenClaims:
    return _validate_preparsed_oidc_id_token(
        _preparse_oidc_id_token(token),
        jwk=jwk,
        expected_issuer=expected_issuer,
        client_identity=client_identity,
        now=now,
        access_token=access_token,
        authorization_code=authorization_code,
        provider_claim_policy=policy
        or OidcProviderClaimPolicy(validator=lambda _claims: True),
    )


def _compact(header: bytes, payload: bytes, signature: bytes = b"s" * 256) -> str:
    return ".".join(
        base64.urlsafe_b64encode(value).rstrip(b"=").decode()
        for value in (header, payload, signature)
    )


def test_validated_claims_shape_frozen_slots_redaction_and_boundaries() -> None:
    assert [field.name for field in fields(OidcValidatedIdTokenClaims)] == [
        "issuer",
        "subject",
        "verified_email",
        "nonce",
        "auth_time",
        "issued_at",
        "authentication_methods",
    ]
    claims = OidcValidatedIdTokenClaims(
        _ISSUER,
        "s" * 255,
        "é@example.test",
        _NONCE,
    )
    assert not hasattr(claims, "__dict__")
    assert repr(claims) == "<OidcValidatedIdTokenClaims redacted>"
    assert not hasattr(claims, "as_dict") and not hasattr(claims, "model_dump")
    with pytest.raises((FrozenInstanceError, AttributeError)):
        claims.subject = "changed"  # type: ignore[misc]


class _Text(str):
    pass


@pytest.mark.parametrize(
    "values",
    [
        ("", "subject", "a@example.test", _NONCE),
        (_ISSUER, "", "a@example.test", _NONCE),
        (_ISSUER, "é", "a@example.test", _NONCE),
        (_ISSUER, "s" * 256, "a@example.test", _NONCE),
        (_ISSUER, "subject", "missing-at", _NONCE),
        (_ISSUER, "subject", "a@@example.test", _NONCE),
        (_ISSUER, "subject", " a@example.test", _NONCE),
        (_ISSUER, "subject", "a@example.test", "bad"),
        (_Text(_ISSUER), "subject", "a@example.test", _NONCE),
        (_ISSUER, _Text("subject"), "a@example.test", _NONCE),
        (_ISSUER, "subject", _Text("a@example.test"), _NONCE),
        (_ISSUER, "subject", "a@example.test", _Text(_NONCE)),
    ],
)
def test_validated_claims_reject_invalid_or_subclass_values(
    values: tuple[object, object, object, object],
) -> None:
    with pytest.raises(ValueError, match="^invalid OIDC ID token$"):
        OidcValidatedIdTokenClaims(*values)  # type: ignore[arg-type]


def test_provider_policy_contract_and_deep_frozen_input() -> None:
    calls: list[MappingProxyType[str, object]] = []

    def validator(claims: Mapping[str, object]) -> bool:
        calls.append(cast(MappingProxyType[str, object], claims))
        assert type(claims["nested"]) is MappingProxyType
        assert type(claims["items"]) is tuple
        return True

    policy = OidcProviderClaimPolicy(validator=validator)
    assert repr(policy) == "OidcProviderClaimPolicy()" and calls == []
    frozen = _deep_freeze_oidc_json({"nested": {"truth": True}, "items": [1, "two"]})
    assert type(frozen) is MappingProxyType
    assert policy.validate(cast(MappingProxyType[str, object], frozen)) is True
    assert len(calls) == 1


async def _async_policy(_claims: object) -> bool:
    return True


@pytest.mark.parametrize("validator", [None, 1, _async_policy])
def test_provider_policy_rejects_non_sync_callable(validator: object) -> None:
    with pytest.raises(ValueError, match="^invalid OIDC provider claim policy$"):
        OidcProviderClaimPolicy(validator=validator)  # type: ignore[arg-type]


@pytest.mark.parametrize("returned", [None, 1, "true", object()])
def test_provider_policy_rejects_non_bool(returned: object) -> None:
    policy = OidcProviderClaimPolicy(validator=lambda _claims: returned)  # type: ignore[arg-type,return-value]
    frozen = cast(
        MappingProxyType[str, object], _deep_freeze_oidc_json({"value": True})
    )
    with pytest.raises(_OidcProviderClaimPolicyError):
        policy.validate(frozen)


def test_provider_policy_false_exception_and_base_exception() -> None:
    frozen = cast(MappingProxyType[str, object], _deep_freeze_oidc_json({}))
    assert (
        OidcProviderClaimPolicy(validator=lambda _claims: False).validate(frozen)
        is False
    )

    def ordinary(_claims: object) -> bool:
        raise RuntimeError("private")

    with pytest.raises(
        ValueError, match="^invalid OIDC provider claim policy$"
    ) as error:
        OidcProviderClaimPolicy(validator=ordinary).validate(frozen)
    assert "private" not in repr(error.value)

    def control(_claims: object) -> bool:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        OidcProviderClaimPolicy(validator=control).validate(frozen)


def test_provider_policy_rejects_mutable_mapping_without_call() -> None:
    calls = 0

    def validator(_claims: object) -> bool:
        nonlocal calls
        calls += 1
        return True

    with pytest.raises(_OidcProviderClaimPolicyError):
        OidcProviderClaimPolicy(validator=validator).validate({})
    assert calls == 0


@pytest.mark.parametrize(
    "token",
    [
        "",
        "one",
        "one.two",
        "one.two.three.four",
        ".two.three",
        "one..three",
        "one.two.",
        "one.two.three=",
        "one.two.thr+ee",
        "one.two.thr ee",
        "é.two.three",
        "A" * 32769,
        f"{'A' * 4097}.e30.cw",
        f"e30.{'A' * 24577}.cw",
        _compact(
            b'{"alg":"RS256","kid":"key-1"}',
            b"{}",
            b"s" * 1025,
        ),
    ],
    ids=(
        "empty",
        "no-period",
        "two-segments",
        "four-segments",
        "empty-header",
        "empty-payload",
        "empty-signature",
        "padding",
        "alphabet",
        "whitespace",
        "non-ascii",
        "total-limit",
        "header-limit",
        "payload-limit",
        "signature-limit",
    ),
)
def test_compact_preparse_rejects_invalid_wire(token: str) -> None:
    with pytest.raises(_OidcIdTokenValidationError):
        _preparse_oidc_id_token(token)


@pytest.mark.parametrize(
    "header",
    [
        {"alg": "HS256", "kid": _KID},
        {"alg": "PS256", "kid": _KID},
        {"alg": "ES256", "kid": _KID},
        {"alg": "none", "kid": _KID},
        {"alg": "RS256", "kid": ""},
        {"alg": "RS256", "kid": "x" * 129},
        {"alg": "RS256", "kid": "é"},
        {"alg": "RS256", "kid": _KID, "typ": "jwt"},
        {"alg": "RS256", "kid": _KID, "crit": ["b64"]},
        {"alg": "RS256", "kid": _KID, "b64": False},
        {"alg": "RS256", "kid": _KID, "jku": "https://bad.example"},
        {"alg": "RS256", "kid": _KID, "x5u": "https://bad.example"},
        {"alg": "RS256", "kid": _KID, "jwk": {}},
        {"alg": "RS256", "kid": _KID, "x5c": []},
        {"alg": "RS256", "kid": _KID, "zip": "DEF"},
        {"alg": "RS256", "kid": _KID, "cty": "JWT"},
        {"alg": "RS256", "kid": _KID, "enc": "A256GCM"},
        {"alg": "RS256", "kid": _KID, "unknown": True},
    ],
)
def test_protected_header_allowlist_is_exact(header: dict[str, object]) -> None:
    token = _compact(
        json.dumps(header, separators=(",", ":")).encode(),
        json.dumps(_claims(), separators=(",", ":")).encode(),
    )
    with pytest.raises(_OidcIdTokenValidationError):
        _preparse_oidc_id_token(token)


@pytest.mark.parametrize(
    "header",
    [
        {"alg": "RS256", "kid": _KID},
        {"alg": "RS256", "kid": _KID, "typ": "JWT"},
    ],
)
def test_protected_header_accepts_only_optional_exact_typ(
    header: dict[str, object],
) -> None:
    parsed = _preparse_oidc_id_token(
        _compact(
            json.dumps(header, separators=(",", ":")).encode(),
            json.dumps(_claims(), separators=(",", ":")).encode(),
        )
    )
    assert parsed.kid == _KID


@pytest.mark.parametrize(
    ("header", "payload"),
    [
        (b'{"alg":"RS256","alg":"RS256","kid":"key-1"}', b"{}"),
        (b'{"alg":"RS256","kid":"key-1","kid":"key-1"}', b"{}"),
        (b'{"alg":"RS256","kid":"key-1"}', b'{"iss":"a","iss":"a"}'),
        (
            b'{"alg":"RS256","kid":"key-1"}',
            b'{"outer":{"value":1,"value":1}}',
        ),
    ],
)
def test_duplicate_members_are_rejected_at_every_depth(
    header: bytes, payload: bytes
) -> None:
    with pytest.raises(_OidcIdTokenValidationError):
        _preparse_oidc_id_token(_compact(header, payload))


def test_rsa_key_construction_and_signature_length() -> None:
    parsed = _preparse_oidc_id_token(_token())
    key = _construct_rsa_public_key(parsed, _JWK)
    assert key.public_numbers() == _PUBLIC_NUMBERS
    wrong_kid = ValidatedOidcJwk("other", _PUBLIC_NUMBERS.n, _PUBLIC_NUMBERS.e)
    with pytest.raises(_OidcProviderKeyError):
        _construct_rsa_public_key(parsed, wrong_kid)
    shortened = _compact(
        json.dumps({"alg": "RS256", "kid": _KID}).encode(),
        json.dumps(_claims()).encode(),
        b"s",
    )
    with pytest.raises(_OidcIdTokenValidationError):
        _construct_rsa_public_key(_preparse_oidc_id_token(shortened), _JWK)


class _ValidatedJwkSubclass(ValidatedOidcJwk):
    pass


def test_rsa_key_rejects_subclass_and_revalidates_every_integer_boundary() -> None:
    parsed = _preparse_oidc_id_token(_token())
    subclass = _ValidatedJwkSubclass(
        _KID,
        _PUBLIC_NUMBERS.n,
        _PUBLIC_NUMBERS.e,
    )
    with pytest.raises(_OidcProviderKeyError):
        _construct_rsa_public_key(parsed, subclass)

    invalid_values: tuple[tuple[str, object], ...] = (
        ("kid", "bad key"),
        ("modulus", True),
        ("modulus", (1 << 2046) | 1),
        ("modulus", (1 << 8192) | 1),
        ("modulus", 1 << 2047),
        ("exponent", True),
        ("exponent", 2),
        ("exponent", 4),
        ("exponent", 4294967297),
    )
    for name, value in invalid_values:
        candidate = ValidatedOidcJwk(
            _KID,
            _PUBLIC_NUMBERS.n,
            _PUBLIC_NUMBERS.e,
        )
        object.__setattr__(candidate, name, value)
        with pytest.raises(_OidcProviderKeyError):
            _construct_rsa_public_key(parsed, candidate)


def test_rsa_8192_bit_boundary_and_one_construction_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    modulus = (1 << 8191) | 1
    token = _compact(
        b'{"alg":"RS256","kid":"key-1"}',
        json.dumps(_claims(), separators=(",", ":")).encode(),
        b"s" * 1024,
    )
    signature_segment = token.rsplit(".", 1)[1]
    assert len(signature_segment) == 1366
    parsed = _preparse_oidc_id_token(token)
    assert parsed.signature == b"s" * 1024
    jwk = ValidatedOidcJwk(_KID, modulus, 65537)
    original = rsa.RSAPublicNumbers
    calls = 0

    def construct(exponent: int, value: int) -> rsa.RSAPublicNumbers:
        nonlocal calls
        calls += 1
        return original(exponent, value)

    monkeypatch.setattr(rsa, "RSAPublicNumbers", construct)
    assert _construct_rsa_public_key(parsed, jwk).key_size == 8192
    assert calls == 1


def test_rsa_4096_bit_production_wire_boundary_is_accepted() -> None:
    token = _compact(
        b'{"alg":"RS256","kid":"key-1"}',
        json.dumps(_claims(), separators=(",", ":")).encode(),
        b"s" * 512,
    )
    signature_segment = token.rsplit(".", 1)[1]
    assert len(signature_segment) == 683
    parsed = _preparse_oidc_id_token(token)
    jwk = ValidatedOidcJwk(_KID, (1 << 4095) | 1, 65537)
    assert _construct_rsa_public_key(parsed, jwk).key_size == 4096


def test_signature_wire_rejects_1025_decoded_bytes() -> None:
    token = _compact(
        b'{"alg":"RS256","kid":"key-1"}',
        json.dumps(_claims(), separators=(",", ":")).encode(),
        b"s" * 1025,
    )
    assert len(token.rsplit(".", 1)[1]) == 1367
    with pytest.raises(_OidcIdTokenValidationError):
        _preparse_oidc_id_token(token)


def test_rsa_construction_failure_is_provider_key_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    parsed = _preparse_oidc_id_token(_token())

    def reject(_exponent: int, _modulus: int) -> rsa.RSAPublicNumbers:
        raise ValueError("private key detail")

    monkeypatch.setattr(rsa, "RSAPublicNumbers", reject)
    with pytest.raises(
        _OidcProviderKeyError,
        match="^invalid OIDC provider key$",
    ) as error:
        _construct_rsa_public_key(parsed, _JWK)
    assert "private key detail" not in repr(error.value)


def test_real_signature_and_complete_standard_claims_validate() -> None:
    claims = _claims()
    claims.update(
        {
            "aud": [_CLIENT],
            "azp": _CLIENT,
            "nbf": _NOW_SECONDS - 1,
            "auth_time": _NOW_SECONDS - 5,
            "amr": ["pwd", "mfa"],
            "at_hash": _hash_claim(_ACCESS),
            "c_hash": _hash_claim(_CODE),
            "provider.example/connection": {"version": 1},
        }
    )
    seen = 0

    def policy(payload: object) -> bool:
        nonlocal seen
        seen += 1
        assert type(payload) is MappingProxyType
        return True

    result = _validate(
        _token(claims=claims),
        policy=OidcProviderClaimPolicy(validator=policy),
    )
    assert result == OidcValidatedIdTokenClaims(
        _ISSUER,
        "subject-1",
        "person@example.test",
        _NONCE,
        auth_time=_NOW_SECONDS - 5,
        issued_at=_NOW_SECONDS,
        authentication_methods=("pwd", "mfa"),
    )
    assert seen == 1


@pytest.mark.parametrize(
    ("change", "value"),
    [
        ("iss", "https://wrong.example"),
        ("iss", 1),
        ("aud", []),
        ("aud", [_CLIENT, "extra"]),
        ("aud", [1]),
        ("aud", "wrong"),
        ("azp", "wrong"),
        ("exp", None),
        ("exp", True),
        ("exp", float(_NOW_SECONDS + 10)),
        ("exp", str(_NOW_SECONDS + 10)),
        ("iat", None),
        ("iat", True),
        ("sub", ""),
        ("sub", "é"),
        ("sub", "x" * 256),
        ("email", "missing-at"),
        ("email", "a@@example.test"),
        ("email", "a@ example.test"),
        ("email_verified", False),
        ("email_verified", 1),
        ("nonce", "bad"),
        ("auth_time", True),
        ("amr", []),
        ("amr", ["pwd", "pwd"]),
        ("amr", ["é"]),
        ("amr", ["x" * 65]),
        ("at_hash", "A" * 22),
        ("c_hash", "A" * 22),
    ],
)
def test_invalid_standard_claims_fail_before_policy(change: str, value: object) -> None:
    claims = _claims()
    if value is None:
        claims.pop(change)
    else:
        claims[change] = value
    calls = 0

    def policy(_payload: object) -> bool:
        nonlocal calls
        calls += 1
        return True

    with pytest.raises(_OidcIdTokenValidationError):
        _validate(
            _token(claims=claims),
            policy=OidcProviderClaimPolicy(validator=policy),
        )
    assert calls == 0


@pytest.mark.parametrize(
    ("name", "value", "valid"),
    [
        ("exp", _NOW_SECONDS - 59, True),
        ("exp", _NOW_SECONDS - 60, False),
        ("iat", _NOW_SECONDS - 300, True),
        ("iat", _NOW_SECONDS - 301, False),
        ("iat", _NOW_SECONDS + 60, True),
        ("iat", _NOW_SECONDS + 61, False),
        ("nbf", _NOW_SECONDS + 60, True),
        ("nbf", _NOW_SECONDS + 61, False),
        ("auth_time", _NOW_SECONDS + 60, True),
        ("auth_time", _NOW_SECONDS + 61, False),
    ],
)
def test_numeric_date_leeway_boundaries(name: str, value: int, valid: bool) -> None:
    claims = _claims()
    claims[name] = value
    if valid:
        assert _validate(_token(claims=claims)).subject == "subject-1"
    else:
        with pytest.raises(_OidcIdTokenValidationError):
            _validate(_token(claims=claims))


def test_subject_spaces_case_and_raw_email_are_preserved() -> None:
    claims = _claims()
    claims["sub"] = " Subject "
    claims["email"] = "Éxample@例子.test"
    result = _validate(_token(claims=claims))
    assert result.subject == " Subject "
    assert result.verified_email == "Éxample@例子.test"


@pytest.mark.parametrize(
    "email",
    [
        "a" * 64 + "@example.test",
        "a@" + "d" * 252,
        "é" * 32 + "@example.test",
    ],
)
def test_raw_email_byte_boundaries(email: str) -> None:
    claims = _claims()
    claims["email"] = email
    if len(email.encode()) <= 254:
        assert _validate(_token(claims=claims)).verified_email == email
    else:
        with pytest.raises(_OidcIdTokenValidationError):
            _validate(_token(claims=claims))


def test_hash_claims_are_optional_and_not_retained() -> None:
    result = _validate(_token())
    assert [field.name for field in fields(result)] == [
        "issuer",
        "subject",
        "verified_email",
        "nonce",
        "auth_time",
        "issued_at",
        "authentication_methods",
    ]
    assert result.authentication_methods == ()
    assert result.auth_time is None
    assert result.issued_at == _NOW_SECONDS


def test_fixed_pyjwt_call_uses_same_bytes_key_algorithm_and_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _token()
    parsed = _preparse_oidc_id_token(token)
    original = jwt.decode_complete
    captured: dict[str, object] = {}

    def capture(*args: object, **kwargs: object) -> dict[str, object]:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(jwt, "decode_complete", capture)
    _validate_preparsed_oidc_id_token(
        parsed,
        jwk=_JWK,
        expected_issuer=_ISSUER,
        client_identity=_CLIENT,
        now=_NOW_SECONDS,
        access_token=_ACCESS,
        authorization_code=_CODE,
        provider_claim_policy=OidcProviderClaimPolicy(validator=lambda _claims: True),
    )
    assert captured["args"] == (parsed.compact_token,)
    kwargs = cast(dict[str, object], captured["kwargs"])
    assert kwargs["algorithms"] == ["RS256"]
    assert isinstance(kwargs["key"], rsa.RSAPublicKey)
    assert kwargs["options"] == {
        "verify_signature": True,
        "verify_exp": False,
        "verify_iat": False,
        "verify_nbf": False,
        "verify_aud": False,
        "verify_iss": False,
        "verify_sub": False,
        "verify_jti": False,
        "enforce_minimum_key_length": True,
        "require": [],
    }


@pytest.mark.parametrize("part", ["header", "payload", "signature", "shape"])
def test_pyjwt_parser_differential_is_closed(
    monkeypatch: pytest.MonkeyPatch, part: str
) -> None:
    parsed = _preparse_oidc_id_token(_token())

    def differential(*_args: object, **_kwargs: object) -> dict[str, object]:
        result: dict[str, object] = {
            "header": dict(parsed.header),
            "payload": dict(parsed.payload),
            "signature": parsed.signature,
        }
        if part == "header":
            result["header"] = {**dict(parsed.header), "kid": "different"}
        elif part == "payload":
            result["payload"] = {**dict(parsed.payload), "email_verified": 1}
        elif part == "signature":
            result["signature"] = b"x" * len(parsed.signature)
        else:
            result["extra"] = True
        return result

    monkeypatch.setattr(jwt, "decode_complete", differential)
    with pytest.raises(_OidcIdTokenValidationError):
        _validate_preparsed_oidc_id_token(
            parsed,
            jwk=_JWK,
            expected_issuer=_ISSUER,
            client_identity=_CLIENT,
            now=_NOW_SECONDS,
            access_token=_ACCESS,
            authorization_code=_CODE,
            provider_claim_policy=OidcProviderClaimPolicy(
                validator=lambda _claims: True
            ),
        )


def test_policy_false_is_token_invalid_and_control_flow_propagates() -> None:
    with pytest.raises(_OidcIdTokenValidationError):
        _validate(
            _token(),
            policy=OidcProviderClaimPolicy(validator=lambda _claims: False),
        )

    def control(_claims: object) -> bool:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _validate(_token(), policy=OidcProviderClaimPolicy(validator=control))


@pytest.mark.parametrize(
    "value",
    [
        datetime(2026, 9, 4),
        _Text("not-a-clock"),
        datetime.max.replace(tzinfo=timezone(timedelta(hours=-23, minutes=-59))),
    ],
)
def test_invalid_validation_clock_is_configuration_failure(value: object) -> None:
    with pytest.raises(_OidcProviderKeyError, match="^invalid OIDC provider key$"):
        _claim_validation_timestamp(value)


def test_validation_clock_normalizes_timezone_and_truncates_to_unix_second() -> None:
    shifted = _NOW.astimezone(timezone(timedelta(hours=8))) + timedelta(
        microseconds=900000
    )
    assert _claim_validation_timestamp(shifted) == _NOW_SECONDS


def test_runtime_two_b_names_are_direct_module_only() -> None:
    assert not {
        "OidcProviderClaimPolicy",
        "OidcValidatedIdTokenClaims",
    }.intersection(authentication.__all__)


def test_source_has_no_network_framework_database_or_provider_specific_coupling() -> (
    None
):
    source = __import__("inspect").getsource(oidc_jwt)
    for prohibited in (
        "httpx",
        "FastAPI",
        "Starlette",
        "SQLAlchemy",
        "Alembic",
        "storage",
        "AuthDB",
        "logging",
        "socket",
        "requests",
        "PyJWKClient",
        "auth0.com/",
    ):
        assert prohibited not in source
