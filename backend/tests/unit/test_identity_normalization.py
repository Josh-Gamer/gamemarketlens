from __future__ import annotations

import inspect
import sys
import unicodedata
from dataclasses import FrozenInstanceError, fields

import idna
import pytest

import game_market_intel.authentication as authentication
import game_market_intel.authentication.identity_normalization as normalization
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
    normalize_verified_email,
)

_ERROR = "Verified email normalization failed."


class _StringSubclass(str):
    pass


def _domain_of_length(length: int) -> str:
    remaining = length
    labels: list[str] = []
    while remaining:
        label_length = min(63, remaining)
        if remaining > 63:
            label_length = min(63, remaining - 2)
        labels.append("a" * label_length)
        remaining -= label_length
        if remaining:
            remaining -= 1
    value = ".".join(labels)
    assert len(value) == length
    return value


def _assert_invalid(value: object) -> None:
    with pytest.raises(ValueError, match=f"^{_ERROR}$") as captured:
        normalize_verified_email(value)  # type: ignore[arg-type]
    assert str(captured.value) == _ERROR
    assert repr(captured.value) == f"ValueError('{_ERROR}')"
    assert captured.value.__cause__ is None


def test_exact_surface_record_shape_and_package_root_boundary() -> None:
    assert normalization.__all__ == (
        "NormalizedVerifiedEmail",
        "normalize_verified_email",
    )
    assert fields(NormalizedVerifiedEmail) == (
        NormalizedVerifiedEmail.__dataclass_fields__["normalized_email"],
    )
    assert NormalizedVerifiedEmail.__dataclass_params__.frozen is True  # type: ignore[attr-defined]
    value = NormalizedVerifiedEmail("user@example.com")
    assert value.normalized_email == "user@example.com"
    assert repr(value) == "<NormalizedVerifiedEmail redacted>"
    assert not hasattr(value, "__dict__")
    assert not hasattr(value, "as_dict")
    assert not hasattr(value, "model_dump")
    with pytest.raises(FrozenInstanceError):
        value.normalized_email = "other@example.com"  # type: ignore[misc]
    assert "NormalizedVerifiedEmail" not in authentication.__all__
    assert "normalize_verified_email" not in authentication.__all__
    assert len(authentication.__all__) == 28


def test_direct_construction_requires_the_exact_canonical_fixed_point() -> None:
    assert NormalizedVerifiedEmail("j\u030c@example.com").normalized_email == (
        "j\u030c@example.com"
    )
    for value in (
        "USER@example.com",
        "user@EXAMPLE.COM",
        "ǰ@example.com",
        "user@bücher.example",
        "user@example.com.",
    ):
        with pytest.raises(ValueError, match=f"^{_ERROR}$"):
            NormalizedVerifiedEmail(value)


def test_runtime_profile_and_dependency_authority(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profile = normalization._normalizer_runtime_profile()
    assert profile == (
        "gmi_verified_email_v1",
        f"{sys.version_info.major}.{sys.version_info.minor}",
        unicodedata.unidata_version,
        idna.__version__,
        "17.0.0",
    )
    assert idna.__version__.split(".")[:2] == ["3", "19"]
    assert idna.unicode_version == "17.0.0"
    monkeypatch.setattr(idna, "unicode_version", "future-table")
    _assert_invalid("user@example.com")


def test_known_success_vectors_and_nontransitional_domain_behavior() -> None:
    vectors = {
        "Straße@BÜCHER.example": "strasse@xn--bcher-kva.example",
        "ǰ@EXAMPLE.COM": "j\u030c@example.com",
        "user@faß.de": "user@xn--fa-hia.de",
        "USER@EXAMPLE.COM": "user@example.com",
        "user@XN--BCHER-KVA.EXAMPLE": "user@xn--bcher-kva.example",
        "user@example\u3002com": "user@example.com",
    }
    assert {
        raw: normalize_verified_email(raw).normalized_email for raw in vectors
    } == vectors


def test_no_second_nfc_after_casefold_is_a_deliberate_fixed_point() -> None:
    result = normalize_verified_email("ǰ@EXAMPLE.COM")
    local = result.normalized_email.split("@")[0]
    assert local == "j\u030c"
    assert not unicodedata.is_normalized("NFC", local)
    assert unicodedata.normalize("NFC", local) == "ǰ"
    assert NormalizedVerifiedEmail(result.normalized_email) == result


@pytest.mark.parametrize(
    "value",
    [
        None,
        1,
        b"user@example.com",
        _StringSubclass("user@example.com"),
        "user\ud800@example.com",
        "user\x00@example.com",
        "user\x01@example.com",
        "user\x7f@example.com",
        "user\x80@example.com",
        "user @example.com",
        "user\u00a0@example.com",
        "user\ufdd0@example.com",
        "user\ufffe@example.com",
        "user\U0001ffff@example.com",
        "user\u0378@example.com",
        "user.example.com",
        "user@@example.com",
        "user＠example.com",
        "@example.com",
        "user@",
        "a@",
        f"{'a' * 65}@example.com",
    ],
)
def test_raw_input_rejection_is_exact_and_value_free(value: object) -> None:
    _assert_invalid(value)


def test_raw_total_byte_limits_are_enforced_before_domain_mapping() -> None:
    _assert_invalid(f"a@{_domain_of_length(253)}")
    _assert_invalid(f"{'a' * 64}@{_domain_of_length(190)}")


def test_local_nfc_casefold_expansion_and_combining_mark_behavior() -> None:
    assert normalize_verified_email("e\u0301@example.com").normalized_email == (
        "é@example.com"
    )
    assert normalize_verified_email("İ@example.com").normalized_email == (
        "i\u0307@example.com"
    )
    assert normalize_verified_email("ﬃ@example.com").normalized_email == (
        "ffi@example.com"
    )
    assert normalize_verified_email("\u0301A@example.com").normalized_email == (
        "\u0301a@example.com"
    )
    _assert_invalid(f"{'İ' * 32}@example.com")
    _assert_invalid(f"{'\u0344' * 32}@example.com")


@pytest.mark.parametrize(
    "value",
    [
        "user@example_com",
        "user@.example.com",
        "user@example.com.",
        "user@\u3002example.com",
        "user@example.com\u3002",
        "user@\uff0eexample.com",
        "user@example.com\uff0e",
        "user@\uff61example.com",
        "user@example.com\uff61",
        "user@example..com",
        "user@xn--.example",
        "user@xn--abc-.example",
        "user@-label.example",
        "user@label-.example",
        "user@ab--cd.example",
        "user@a\u200db.example",
        "user@a·b.example",
        "user@aא.example",
        "user@\u0301a.example",
        f"user@{'a' * 64}.example",
        f"u@{_domain_of_length(254)}",
    ],
)
def test_domain_idna_rejections_are_value_free(value: str) -> None:
    _assert_invalid(value)


@pytest.mark.parametrize("separator", ["\u3002", "\uff0e", "\uff61"])
def test_internal_uts46_separators_map_but_never_as_root_dots(separator: str) -> None:
    assert (
        normalize_verified_email(f"user@example{separator}com").normalized_email
        == "user@example.com"
    )
    _assert_invalid(f"user@{separator}example.com")
    _assert_invalid(f"user@example.com{separator}")


def test_label_domain_and_final_boundaries_are_exact() -> None:
    label_63 = "a" * 63
    assert normalize_verified_email(f"u@{label_63}.example").normalized_email == (
        f"u@{label_63}.example"
    )
    domain_253 = _domain_of_length(253)
    assert normalization._canonical_ascii_domain(domain_253) == domain_253
    with pytest.raises(ValueError, match=f"^{_ERROR}$"):
        normalization._canonical_ascii_domain(_domain_of_length(254))
    domain_252 = _domain_of_length(252)
    accepted = normalize_verified_email(f"a@{domain_252}")
    assert len(accepted.normalized_email.encode("utf-8")) == 254
    _assert_invalid(f"aa@{domain_252}")


def test_canonical_idna_round_trip_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    original_decode = idna.decode

    def divergent_decode(*args: object, **kwargs: object) -> str:
        original_decode(*args, **kwargs)  # type: ignore[arg-type]
        return "different.example"

    monkeypatch.setattr(idna, "decode", divergent_decode)
    _assert_invalid("user@example.com")


def test_source_owns_exact_idna_and_local_normalization_contract() -> None:
    source = inspect.getsource(normalization)
    assert "import idna" in source
    assert "encodings.idna" not in source
    assert "transitional" not in source
    assert "std3_rules=True" in source
    assert "strict=True" in source
    assert "uts46=False" in source
    assert "display=False" in source
    assert source.count('unicodedata.normalize("NFC", raw_local)') == 1
    assert ".casefold()" in source
    assert "email as an identity" not in source.casefold()
    for forbidden in (
        "fastapi",
        "starlette",
        "sqlalchemy",
        "alembic",
        "httpx",
        "socket",
        "logging",
        "os.environ",
        "getenv",
    ):
        assert forbidden not in source.casefold()


def test_third_party_error_text_never_escapes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    _assert_invalid("user@xn--invalid-")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
