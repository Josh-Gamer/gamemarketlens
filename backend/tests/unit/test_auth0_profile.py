"""Offline functional owner for the exact G17U P1/A1/C1 profile contract."""

from __future__ import annotations

import ast
import base64
import builtins
import copy
import inspect
import os
import secrets
import socket
import time
import traceback
import uuid
from collections.abc import Callable, Mapping
from dataclasses import FrozenInstanceError, fields, replace
from pathlib import Path
from types import MappingProxyType
from typing import cast
from urllib.parse import urlencode

import httpx
import pytest
import sqlalchemy

import game_market_intel.authentication as authentication
import game_market_intel.authentication.auth0_profile as module
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
    adapt_auth0_authorization_request,
    build_auth0_provider_claim_policy,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome as Outcome,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationResult as Result,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationRedirectIntent as Redirect,
)
from game_market_intel.authentication.oidc_authorization import (
    _adapt_authorization_request,
)
from game_market_intel.authentication.oidc_discovery import (
    ValidatedOidcDiscoveryMetadata,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
)
from game_market_intel.authentication.oidc_jwt import OidcProviderClaimPolicy

_ERROR = "invalid Auth0 provider profile configuration"
_CLAIM = "https://claims.example/claims/auth0-session-attestation"
_ISSUER = "https://synthetic.auth0.com"
_FIELDS = (
    "client_identity",
    "connection_id",
    "connection_name",
    "attestation_claim_name",
)
_UNAVAILABLE = Result(Outcome.CONFIGURATION_UNAVAILABLE, None)


class _Text(str):
    pass


class _Tuple(tuple[object, ...]):
    pass


def _wire(value: bytes) -> str:
    return base64.urlsafe_b64encode(value * 32).rstrip(b"=").decode("ascii")


def _profile() -> Auth0ProviderProfileConfiguration:
    return Auth0ProviderProfileConfiguration(
        "synthetic-client", "synthetic-id", "Synthetic-Database", _CLAIM
    )


def _intent(kind: str = "sign_in") -> OidcAuthorizationRequestIntent:
    return OidcAuthorizationRequestIntent(
        _ISSUER,
        "synthetic-client",
        "https://app.example/callback",
        kind,
        "code",
        ("openid", "email"),
        _wire(b"s"),
        _wire(b"n"),
        _wire(b"p"),
        "S256",
    )


def _generic(intent: OidcAuthorizationRequestIntent) -> Result:
    metadata = ValidatedOidcDiscoveryMetadata(
        _ISSUER,
        _ISSUER + "/authorize",
        _ISSUER + "/oauth/token",
        _ISSUER + "/.well-known/jwks.json",
    )
    return _adapt_authorization_request(metadata=metadata, initiation_intent=intent)


def _decorate(
    profile: Auth0ProviderProfileConfiguration | None = None,
    result: Result | None = None,
    intent: OidcAuthorizationRequestIntent | None = None,
) -> Result:
    used_intent = _intent() if intent is None else intent
    return adapt_auth0_authorization_request(
        profile=_profile() if profile is None else profile,
        generic_result=_generic(used_intent) if result is None else result,
        initiation_intent=used_intent,
    )


def _tamper[T](value: T, name: str, replacement: object, *, missing: bool = False) -> T:
    changed = copy.copy(value)
    if missing:
        object.__delattr__(changed, name)
    else:
        object.__setattr__(changed, name, replacement)
    return changed


def _child() -> dict[str, object]:
    return {
        "v": 1,
        "connection_id": "synthetic-id",
        "connection_strategy": "auth0",
        "password_method_present": True,
    }


def _payload(child: object) -> Mapping[str, object]:
    return MappingProxyType(
        {
            _CLAIM: child,
            "iss": _ISSUER,
            "aud": "synthetic-client",
            "other": (None, MappingProxyType({"nested": True})),
        }
    )


@pytest.mark.parametrize(
    "locale,expected",
    [
        ("en", "en"),
        ("zh-CN", "zh-CN"),
        ("zh-TW", "zh-TW"),
        (None, "en"),
        ("", "en"),
        ("fr", "en"),
        ("zh-cn", "en"),
        ("zh-CN en", "en"),
        ("zh-TW&prompt=none", "en"),
    ],
)
@pytest.mark.parametrize("kind", ["sign_in", "sign_up"])
def test_ui_locale_is_finite_and_preserves_oauth_parameters(
    locale: str | None, expected: str, kind: str
) -> None:
    intent = _intent(kind)
    generic = _generic(intent)
    result = adapt_auth0_authorization_request(
        profile=_profile(),
        generic_result=generic,
        initiation_intent=intent,
        ui_locale=locale,
        fresh_authentication=True,
        controlled_account_activation=True,
    )
    assert generic.redirect_intent is not None and result.redirect_intent is not None
    parameters = result.redirect_intent.parameters
    assert parameters[-8:] == generic.redirect_intent.parameters
    assert dict(parameters)["ui_locales"] == expected
    assert dict(parameters)["max_age"] == "0"
    assert "screen_hint" not in dict(parameters)
    assert dict(parameters).get("prompt") == ("login" if kind == "sign_up" else None)


def test_exact_surface_record_privacy_and_package_nonexport() -> None:
    assert module.__all__ == (
        "Auth0ProviderProfileConfiguration",
        "adapt_auth0_authorization_request",
        "build_auth0_provider_claim_policy",
    )
    assert {
        name
        for name, value in vars(module).items()
        if not name.startswith("_")
        and (inspect.isclass(value) or inspect.isfunction(value))
    } == set(module.__all__)
    profile = _profile()
    assert tuple(field.name for field in fields(profile)) == _FIELDS
    assert not hasattr(profile, "__dict__")
    assert repr(profile) == "<Auth0ProviderProfileConfiguration redacted>"
    assert not any(
        hasattr(profile, name)
        for name in ("to_dict", "to_json", "model_dump", "url", "client_secret")
    )
    with pytest.raises(FrozenInstanceError):
        setattr(profile, "connection_name", "Different")
    for name in module.__all__:
        assert name not in authentication.__all__
        assert not hasattr(authentication, name)
    assert not inspect.iscoroutinefunction(adapt_auth0_authorization_request)
    assert not inspect.iscoroutinefunction(build_auth0_provider_claim_policy)


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", "a"),
        ("client_identity", "x" * 255),
        ("client_identity", "é" * 127 + "a"),
        ("client_identity", "internal space"),
        ("connection_id", "!"),
        ("connection_id", "~" * 128),
        ("connection_name", "A"),
        ("connection_name", "a" * 35),
        ("connection_name", "A" + "-" * 33 + "9"),
        (
            "attestation_claim_name",
            "https://claims.example:443/claims/auth0-session-attestation",
        ),
        *[
            (
                "attestation_claim_name",
                f"https://{host}/claims/auth0-session-attestation",
            )
            for host in (
                "notauth0.com",
                "auth0.com.example",
                "my-webtask.io",
                "webtask.run.example",
                "xn--bcher-kva.example",
            )
        ],
    ],
)
def test_valid_lexical_boundaries_do_not_claim_domain_ownership(
    name: str, value: str
) -> None:
    profile = replace(_profile(), **{name: value})
    assert getattr(profile, name) == value


@pytest.mark.parametrize("name", _FIELDS)
@pytest.mark.parametrize(
    "value", [None, False, 1, 1.0, b"value", [], _Text("synthetic-value")]
)
def test_exact_builtin_configuration_types(name: str, value: object) -> None:
    with pytest.raises(ValueError, match="^" + _ERROR + "$"):
        replace(_profile(), **{name: cast(str, value)})


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", ""),
        ("client_identity", "a" * 256),
        ("client_identity", "é" * 128),
        ("client_identity", " value"),
        ("client_identity", "value\u2003"),
        ("client_identity", "bad\ud800"),
        *[
            ("client_identity", "bad" + chr(code))
            for code in (0, 1, 9, 10, 31, 127, 128, 159)
        ],
        ("connection_id", ""),
        ("connection_id", "x" * 129),
        *[
            ("connection_id", value)
            for value in ("two words", "\t", "a\n", "é", "a\x7f", "\udfff")
        ],
        *[
            ("connection_name", value)
            for value in (
                "",
                "a" * 36,
                "a" * 128,
                "-a",
                "a-",
                "a_b",
                "a\n",
                "é",
                "a b",
                "a\x00",
            )
        ],
    ],
)
def test_invalid_configuration_text_is_value_free(name: str, value: object) -> None:
    with pytest.raises(ValueError) as caught:
        replace(_profile(), **{name: cast(str, value)})
    assert str(caught.value) == _ERROR
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__


@pytest.mark.parametrize(
    "value",
    [
        "",
        "http://claims.example/claims/auth0-session-attestation",
        "HTTPS://claims.example/claims/auth0-session-attestation",
        "https://CLAIMS.example/claims/auth0-session-attestation",
        "https://claims.example/claims/auth0-session-attestation?",
        "https://claims.example/claims/auth0-session-attestation#",
        "https://claims.example/claims/auth0-session-attestation?q=value",
        "https://claims.example/claims/auth0-session-attestation#fragment",
        "https://claims.example/claims/auth0-session-attestation/",
        "https://claims.example/claims/%61uth0-session-attestation",
        " https://claims.example/claims/auth0-session-attestation",
        "https://claims.example/claims/auth0-session-attestation\n",
        "https://claims.example/" + "a" * 2048,
        *[
            f"https://{host}/claims/auth0-session-attestation"
            for host in (
                "user@claims.example",
                "user:password@claims.example",
                "claims.example:444",
                "claims.example:",
                "claims.example:0443",
                "claims.example:99999",
                "[bad",
                "[::1]",
                "127.0.0.1",
                "localhost",
                "host.local",
                "claims.example.",
                "bad_host.example",
                "-bad.example",
                "bad..example",
                "é.example",
                "clai ms.example",
                "claims\\.example",
                "a" * 64 + ".example",
                ".".join(["a" * 63] * 5),
                "auth0.com",
                "child.auth0.com",
                "webtask.io",
                "child.webtask.io",
                "webtask.run",
                "child.webtask.run",
            )
        ],
    ],
)
def test_namespace_rejects_without_repair_or_parser_disclosure(value: str) -> None:
    with pytest.raises(ValueError) as caught:
        replace(_profile(), attestation_claim_name=value)
    assert str(caught.value) == _ERROR
    assert caught.value.__cause__ is None


@pytest.mark.parametrize("name", _FIELDS)
@pytest.mark.parametrize("missing", [False, True])
def test_frozen_profile_revalidation_blocks_builder_and_decoration(
    name: str, missing: bool
) -> None:
    profile = _tamper(_profile(), name, _Text("sentinel"), missing=missing)
    with pytest.raises(ValueError, match="^" + _ERROR + "$"):
        build_auth0_provider_claim_policy(profile)
    assert _decorate(profile=profile) == _UNAVAILABLE
    assert _decorate(profile=profile, result=_UNAVAILABLE) == _UNAVAILABLE


@pytest.mark.parametrize(
    "name", [field.name for field in fields(OidcAuthorizationRequestIntent)]
)
@pytest.mark.parametrize("missing", [False, True])
def test_all_ten_intent_fields_are_revalidated(name: str, missing: bool) -> None:
    intent = _tamper(_intent(), name, _Text("sentinel"), missing=missing)
    assert _decorate(intent=intent, result=_generic(_intent())) == _UNAVAILABLE
    assert _decorate(intent=intent, result=_UNAVAILABLE) == _UNAVAILABLE


@pytest.mark.parametrize(
    "scope",
    [
        ("email", "openid"),
        ("openid", "email", "offline_access"),
        [_Text("openid"), "email"],
        (_Text("openid"), "email"),
        _Tuple(("openid", "email")),
        "openid email",
    ],
)
def test_scope_is_exact_tuple_and_never_normalized(scope: object) -> None:
    intent = _tamper(_intent(), "scope", scope)
    assert _decorate(intent=intent, result=_generic(_intent())) == _UNAVAILABLE


@pytest.mark.parametrize("kind", ["sign_in", "sign_up"])
def test_exact_a1_order_new_result_and_input_immutability(kind: str) -> None:
    intent, profile = _intent(kind), _profile()
    generic = _generic(intent)
    original = copy.deepcopy((intent, profile, generic))
    result = _decorate(profile, generic, intent)
    assert result.outcome is Outcome.AVAILABLE
    assert result is not generic
    assert result.redirect_intent is not generic.redirect_intent
    assert generic.redirect_intent is not None and result.redirect_intent is not None
    prefix: tuple[tuple[str, str], ...] = (
        ("connection", profile.connection_name),
        ("ui_locales", "en"),
    )
    if kind == "sign_up":
        prefix += (("screen_hint", "signup"), ("prompt", "login"))
    assert (
        result.redirect_intent.parameters == prefix + generic.redirect_intent.parameters
    )
    assert result.redirect_intent.parameters[-5] == ("scope", "openid email")
    assert result.redirect_intent.authorization_endpoint == _ISSUER + "/authorize"
    assert not hasattr(result.redirect_intent, "url")
    assert (intent, profile, generic) == original
    assert _decorate(result=result, intent=intent) == _UNAVAILABLE


@pytest.mark.parametrize(
    "name,value",
    [
        ("client_identity", "other-client"),
        ("state", _wire(b"t")),
        ("nonce", _wire(b"m")),
        ("code_challenge", _wire(b"q")),
        ("redirect_uri", "https://app.example/other"),
    ],
)
def test_full_parity_rejects_same_client_cross_attempt_mix(
    name: str, value: str
) -> None:
    other = _tamper(_intent(), name, value)
    other.__post_init__()
    assert _decorate(result=_generic(other), intent=_intent()) == _UNAVAILABLE


@pytest.mark.parametrize("index", range(8))
@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate",
        "value",
        "name_subclass",
        "value_subclass",
        "pair_list",
        "reorder",
    ],
)
def test_each_standard_pair_is_exact_and_complete(index: int, change: str) -> None:
    generic = _generic(_intent())
    assert generic.redirect_intent is not None
    pairs: list[object] = list(generic.redirect_intent.parameters)
    name, value = generic.redirect_intent.parameters[index]
    if change == "missing":
        del pairs[index]
    elif change == "duplicate":
        pairs.insert(index, (name, value))
    elif change == "value":
        pairs[index] = (name, "synthetic-other")
    elif change == "name_subclass":
        pairs[index] = (_Text(name), value)
    elif change == "value_subclass":
        pairs[index] = (name, _Text(value))
    elif change == "pair_list":
        pairs[index] = [name, value]
    else:
        pairs[index], pairs[(index + 1) % 8] = pairs[(index + 1) % 8], pairs[index]
    malformed = _tamper(generic.redirect_intent, "parameters", tuple(pairs))
    assert (
        _decorate(result=_tamper(generic, "redirect_intent", malformed)) == _UNAVAILABLE
    )


@pytest.mark.parametrize(
    "name",
    [
        "login_hint",
        "max_age",
        "acr_values",
        "ui_locales",
        "audience",
        "resource",
        "offline_access",
        "organization",
        "invitation",
        "connection_scope",
        "federated",
        "connection",
        "prompt",
        "screen_hint",
        "arbitrary",
    ],
)
def test_provider_prefix_and_forbidden_parameters_are_rejected(name: str) -> None:
    generic = _generic(_intent())
    assert generic.redirect_intent is not None
    redirect = Redirect(
        _ISSUER + "/authorize",
        ((name, "synthetic"),) + generic.redirect_intent.parameters,
    )
    assert _decorate(result=Result(Outcome.AVAILABLE, redirect)) == _UNAVAILABLE


@pytest.mark.parametrize(
    "endpoint",
    [
        _ISSUER + "/authorize?",
        _ISSUER + "/authorize#",
        _ISSUER + "/authorize?q=1",
        _ISSUER + "/authorize#x",
        "http://issuer.example/authorize",
        "https://user:sentinel@issuer.example/authorize",
        "https://issuer.example/authorize\n",
        "https://issuer.example/au thorize",
        "https://issuer.example/au\x7fthorize",
        "https://issuer.example\\authorize",
        "https://[bad/authorize",
        "https://issuer.example:99999/authorize",
        "https://issuer.example:/authorize",
        "https://issuer.example/<bad>",
        "https://issuer.example/%",
        "https://issuer.example/%GG",
        "https://issuer.example/é",
        "https://bad_host.example/authorize",
    ],
)
def test_endpoint_is_strict_and_not_repaired(endpoint: str) -> None:
    generic = _generic(_intent())
    assert generic.redirect_intent is not None
    redirect = _tamper(generic.redirect_intent, "authorization_endpoint", endpoint)
    assert (
        _decorate(result=_tamper(generic, "redirect_intent", redirect)) == _UNAVAILABLE
    )


@pytest.mark.parametrize("kind", ["sign_in", "sign_up"])
@pytest.mark.parametrize("size", [4095, 4096, 4097])
def test_decorated_url_size_boundary_with_valid_generic_url(
    kind: str, size: int
) -> None:
    intent = _intent(kind)
    first = _decorate(intent=intent)
    assert first.redirect_intent is not None
    redirect = first.redirect_intent
    padding = size - len(
        redirect.authorization_endpoint + "?" + urlencode(redirect.parameters)
    )
    intent = replace(intent, redirect_uri=intent.redirect_uri + "x" * padding)
    generic = _generic(intent)
    assert generic.outcome is Outcome.AVAILABLE
    result = _decorate(result=generic, intent=intent)
    if size > 4096:
        assert result == _UNAVAILABLE
    else:
        assert result.redirect_intent is not None
        wire = (
            result.redirect_intent.authorization_endpoint
            + "?"
            + urlencode(result.redirect_intent.parameters)
        )
        assert wire.isascii() and len(wire) == size


@pytest.mark.parametrize("target", ["profile", "intent", "result", "redirect"])
def test_wrong_exact_record_type_fails_closed(target: str) -> None:
    profile, intent, result = _profile(), _intent(), _generic(_intent())
    if target == "profile":
        profile = cast(Auth0ProviderProfileConfiguration, object())
        with pytest.raises(ValueError):
            build_auth0_provider_claim_policy(profile)
    elif target == "intent":
        intent = cast(OidcAuthorizationRequestIntent, object())
    elif target == "result":
        result = cast(Result, object())
    else:
        result = _tamper(result, "redirect_intent", object())
    assert _decorate(profile, result, intent) == _UNAVAILABLE


@pytest.mark.parametrize(
    "name,value,missing",
    [
        ("outcome", "available", False),
        ("outcome", None, True),
        ("redirect_intent", None, False),
        ("redirect_intent", None, True),
        ("outcome", Outcome.CONFIGURATION_UNAVAILABLE, False),
    ],
)
def test_malformed_result_matrix(name: str, value: object, missing: bool) -> None:
    assert (
        _decorate(result=_tamper(_generic(_intent()), name, value, missing=missing))
        == _UNAVAILABLE
    )


def test_unavailable_and_malformed_redirect_fields() -> None:
    assert _decorate(result=_UNAVAILABLE) == _UNAVAILABLE
    generic = _generic(_intent())
    assert generic.redirect_intent is not None
    for name in ("authorization_endpoint", "parameters"):
        assert (
            _decorate(
                result=_tamper(
                    generic,
                    "redirect_intent",
                    _tamper(generic.redirect_intent, name, None, missing=True),
                )
            )
            == _UNAVAILABLE
        )
    for parameters in (
        list(generic.redirect_intent.parameters),
        _Tuple(generic.redirect_intent.parameters),
    ):
        assert (
            _decorate(
                result=_tamper(
                    generic,
                    "redirect_intent",
                    _tamper(generic.redirect_intent, "parameters", parameters),
                )
            )
            == _UNAVAILABLE
        )


@pytest.mark.parametrize(
    "name,value",
    [
        ("v", True),
        ("v", 1.0),
        ("v", 0),
        ("v", 2),
        ("v", "1"),
        ("v", None),
        ("connection_id", "wrong"),
        ("connection_id", 1),
        ("connection_strategy", "Auth0"),
        ("connection_strategy", "google-oauth2"),
        ("connection_strategy", False),
        ("password_method_present", False),
        ("password_method_present", 1),
        ("password_method_present", "true"),
        ("password_method_present", None),
    ],
)
def test_deeply_frozen_c1_exact_value_matrix(name: str, value: object) -> None:
    child = _child()
    child[name] = value
    assert (
        build_auth0_provider_claim_policy(_profile()).validate(
            _payload(MappingProxyType(child))
        )
        is False
    )


@pytest.mark.parametrize("name", tuple(_child()))
def test_c1_missing_each_key_and_extra_key(name: str) -> None:
    child = _child()
    del child[name]
    policy = build_auth0_provider_claim_policy(_profile())
    assert policy.validate(_payload(MappingProxyType(child))) is False
    assert (
        policy.validate(_payload(MappingProxyType({**_child(), "extra": None})))
        is False
    )


@pytest.mark.parametrize(
    "child", [None, True, 1, 1.0, "claim", (), MappingProxyType({})]
)
def test_missing_or_wrong_child_is_false(child: object) -> None:
    policy = build_auth0_provider_claim_policy(_profile())
    assert policy.validate(_payload(child)) is False
    assert policy.validate(MappingProxyType({"iss": _ISSUER})) is False


def test_policy_captures_validated_literals_and_preserves_generic_boundary() -> None:
    profile = _profile()
    policy = build_auth0_provider_claim_policy(profile)
    assert type(policy) is OidcProviderClaimPolicy
    object.__setattr__(profile, "connection_id", "later-mutation")
    object.__setattr__(profile, "attestation_claim_name", "later-mutation")
    assert policy.validate(_payload(MappingProxyType(_child()))) is True
    for invalid in (
        {_CLAIM: _child()},
        _payload(_child()),
        _payload(
            MappingProxyType({**_child(), "connection_id": _Text("synthetic-id")})
        ),
        _payload(MappingProxyType({**_child(), "extra": []})),
    ):
        with pytest.raises(ValueError, match="^invalid OIDC provider claim policy$"):
            policy.validate(invalid)


@pytest.mark.parametrize("returned", [None, 0, 1, "true", (), MappingProxyType({})])
def test_generic_non_bool_policy_remains_configuration_error(returned: object) -> None:
    validator = cast(Callable[[Mapping[str, object]], bool], lambda _claims: returned)
    with pytest.raises(ValueError, match="^invalid OIDC provider claim policy$"):
        OidcProviderClaimPolicy(validator=validator).validate(_payload(None))


def test_ordinary_exception_and_base_exception_are_distinct() -> None:
    def fail(_claims: Mapping[str, object]) -> bool:
        raise RuntimeError("synthetic-sensitive-sentinel")

    with pytest.raises(ValueError) as caught:
        OidcProviderClaimPolicy(validator=fail).validate(_payload(None))
    assert "synthetic-sensitive-sentinel" not in "".join(
        traceback.format_exception(caught.value)
    )

    def interrupt(_claims: Mapping[str, object]) -> bool:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        OidcProviderClaimPolicy(validator=interrupt).validate(_payload(None))


def test_profile_ordinary_failure_privacy_and_process_interrupt(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    sentinel = "synthetic-sensitive-sentinel"

    def fail(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError(sentinel)

    monkeypatch.setattr(module, "_urlsplit", fail)
    with pytest.raises(ValueError) as caught:
        _profile()
    assert str(caught.value) == _ERROR
    assert sentinel not in "".join(traceback.format_exception(caught.value))
    assert sentinel not in caplog.text

    def interrupt(*_args: object, **_kwargs: object) -> object:
        raise KeyboardInterrupt

    monkeypatch.setattr(module, "_urlsplit", interrupt)
    with pytest.raises(KeyboardInterrupt):
        _profile()


def test_three_entries_do_zero_hidden_work(monkeypatch: pytest.MonkeyPatch) -> None:
    profile, intent = _profile(), _intent()
    result = _generic(intent)
    calls: list[str] = []

    def forbidden(*_args: object, **_kwargs: object) -> object:
        calls.append("forbidden")
        raise AssertionError("hidden work")

    with monkeypatch.context() as patch:
        for owner, name in (
            (builtins, "open"),
            (os, "getenv"),
            (os, "urandom"),
            (type(os.environ), "__getitem__"),
            (socket, "getaddrinfo"),
            (socket, "create_connection"),
            (httpx.Client, "send"),
            (httpx.AsyncClient, "send"),
            (time, "time"),
            (time, "monotonic"),
            (secrets, "token_bytes"),
            (uuid, "uuid4"),
            (sqlalchemy, "create_engine"),
        ):
            patch.setattr(owner, name, forbidden)
        constructed = Auth0ProviderProfileConfiguration(
            profile.client_identity,
            profile.connection_id,
            profile.connection_name,
            profile.attestation_claim_name,
        )
        decorated = adapt_auth0_authorization_request(
            profile=constructed, generic_result=result, initiation_intent=intent
        )
        accepted = build_auth0_provider_claim_policy(constructed).validate(
            _payload(MappingProxyType(_child()))
        )
    assert calls == []
    assert decorated.outcome is Outcome.AVAILABLE and accepted is True
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    forbidden_roots = {
        "httpx",
        "socket",
        "os",
        "datetime",
        "time",
        "secrets",
        "uuid",
        "sqlalchemy",
        "fastapi",
        "auth0",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(
                alias.name.split(".")[0] not in forbidden_roots for alias in node.names
            )
        elif isinstance(node, ast.ImportFrom):
            assert (node.module or "").split(".")[0] not in forbidden_roots
