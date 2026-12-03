"""Controlled Render activation retains the original intent and OIDC security."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qsl, urlencode, urlsplit

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import BffApplicationConfiguration
from game_market_intel.api.bff_application_resources import (
    BffApplicationFactories,
    BffApplicationResources,
)
from game_market_intel.api.bff_auth_runtime import BffAuthenticationHttpConfig
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.render_entry import prepare_render_app
from game_market_intel.authentication.auth0_profile import (
    adapt_auth0_authorization_request,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
)

if TYPE_CHECKING:
    import test_auth0_profile as profile_tests
    import test_bff_auth_api as auth
    from test_bff_application_resources import ResourceProbe
    from test_render_entry import render_inputs
    from test_web_bundle import write_bundle
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit import test_auth0_profile as profile_tests
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_render_entry import render_inputs
    from tests.unit.test_web_bundle import write_bundle


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(params=[auth.ORIGIN, "https://gmi.example.test"])
def controlled(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    monkeypatch.setattr(auth, "ORIGIN", request.param)
    monkeypatch.setattr(
        auth, "SAME_ORIGIN", {"Origin": request.param, "Sec-Fetch-Site": "same-origin"}
    )
    original = auth.config
    monkeypatch.setattr(
        auth,
        "config",
        lambda: replace(original(), controlled_account_activation=True),
    )


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("intent_kind", ["sign_in", "sign_up"])
def test_navigation_only_removes_signup_hint(enabled: bool, intent_kind: str) -> None:
    intent = profile_tests._intent(intent_kind)
    generic = profile_tests._generic(intent)
    profile = profile_tests._profile()
    result = adapt_auth0_authorization_request(
        profile=profile,
        generic_result=generic,
        initiation_intent=intent,
        controlled_account_activation=enabled,
    )
    assert result.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
    assert result.redirect_intent is not None and generic.redirect_intent is not None
    prefix = [("connection", profile.connection_name), ("ui_locales", "en")]
    if intent_kind == "sign_up":
        if not enabled:
            prefix.append(("screen_hint", "signup"))
        prefix.append(("prompt", "login"))
    assert result.redirect_intent.parameters == (
        tuple(prefix) + generic.redirect_intent.parameters
    )
    assert intent.intent == intent_kind
    assert profile == profile_tests._profile()
    assert generic == profile_tests._generic(intent)
    mixed = replace(intent, state=profile_tests._wire(b"x"))
    assert (
        adapt_auth0_authorization_request(
            profile=profile,
            generic_result=generic,
            initiation_intent=mixed,
            controlled_account_activation=enabled,
        ).outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )


@pytest.mark.parametrize("invalid", [None, 0, 1, "", "true", [], {}])
def test_non_boolean_policy_fails_closed(invalid: object) -> None:
    with pytest.raises(
        ValueError, match="^BFF authentication configuration is invalid.$"
    ):
        replace(auth.config(), controlled_account_activation=cast(Any, invalid))
    intent = profile_tests._intent("sign_up")
    assert (
        adapt_auth0_authorization_request(
            profile=profile_tests._profile(),
            generic_result=profile_tests._generic(intent),
            initiation_intent=intent,
            controlled_account_activation=cast(Any, invalid),
        ).outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )


def test_disabled_config_cannot_enable_activation() -> None:
    with pytest.raises(ValueError):
        BffAuthenticationHttpConfig(controlled_account_activation=True)


@pytest.mark.parametrize(
    ("render", "custom"), [(False, False), (True, False), (True, True)]
)
def test_only_render_entry_selects_controlled_navigation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, render: bool, custom: bool
) -> None:
    write_bundle(tmp_path)
    probe = ResourceProbe(monkeypatch)
    observed: list[BffApplicationConfiguration] = []

    def capture(
        configuration: BffApplicationConfiguration,
        factories: BffApplicationFactories,
    ) -> BffApplicationResources:
        observed.append(configuration)
        return BffApplicationResources(configuration, factories)

    monkeypatch.setattr(protected_app, "BffApplicationResources", capture)
    # Arbitrary ambient/input fields cannot switch generic entry behavior.
    monkeypatch.setenv("GMI_CONTROLLED_ACCOUNT_ACTIVATION", "true")
    inputs = render_inputs(tmp_path, custom=custom)
    origin = inputs["GMI_BFF_EXPECTED_ORIGIN"]
    inputs["GMI_CONTROLLED_ACCOUNT_ACTIVATION"] = "true"
    create = prepare_render_app if render else create_protected_web_app
    app = create(inputs, factories=probe.factories())
    assert len(observed) == 1
    assert observed[0].http.controlled_account_activation is render
    assert observed[0].http.expected_origin == origin
    provider = observed[0].http.provider_configuration
    profile = observed[0].http.profile
    assert provider is not None and profile is not None
    assert provider.redirect_uri == origin + "/api/v1/auth/callback"
    assert provider.provider_issuer == inputs["GMI_BFF_ISSUER"]
    assert provider.client_identity == inputs["GMI_BFF_CLIENT_ID"]
    assert profile.connection_id == inputs["GMI_BFF_CONNECTION_ID"]
    assert profile.connection_name == inputs["GMI_BFF_CONNECTION_NAME"]
    assert profile.attestation_claim_name == inputs["GMI_BFF_C1_CLAIM"]
    assert not probe.events
    paths = app.openapi()["paths"]
    assert set(paths["/api/v1/quality-study"]) == {"post"}
    assert set(paths["/api/v1/quality-study/valley-quotes"]) == {"post"}
    assert sum(len(methods) for methods in paths.values()) == (29 if render else 49)
    assert set(paths["/api/v1/reports/{report_id}/market-comparison"]) == {"post"}
    assert set(paths["/api/v1/reports/{report_id}/news/review"]) == {"post"}
    assert set(paths["/api/v1/reports/{report_id}/commercial"]) == {"get"}
    assert set(paths["/api/v1/reports/{report_id}/news"]) == {"get"}
    assert set(paths["/api/v1/reports/{report_id}/artwork"]) == {"get", "post"}
    queue_paths = {
        "/api/v1/research-products": {"get"},
        "/api/v1/research-products/{request_id}/cancel": {"post"},
        "/api/v1/research-products/{request_id}/reauthorize": {"post"},
    }
    for path, methods in queue_paths.items():
        if render:
            assert path not in paths
        else:
            assert set(paths[path]) == methods
    if not render:
        assert set(paths["/api/v1/research-products/{request_id}"]) == {"get"}
    assert set(paths["/api/v1/reports/{report_id}/strategy"]) == {"get", "post"}
    assert set(paths["/api/v1/reports/{report_id}/pdf"]) == {"post"}
    assert set(paths["/api/v1/reports/{report_id}/presentation"]) == {"post"}
    if render:
        assert "/api/v1/research-reports/available-sources" not in paths
    else:
        assert set(paths["/api/v1/research-reports/available-sources"]) == {"post"}
    base_url = origin.replace("https:", "http:") if render else origin
    with TestClient(app, base_url=base_url) as client:
        assert client.get("/").status_code == 200
        if render:
            response = client.post("/api/v1/research-reports/igdb-game-profile")
            assert response.status_code == 503
    assert probe.events[-3:] == ["close:db2", "close:db1", "close:db0"]


def test_controlled_activation_binds_once_and_sign_in_reuses_owner(
    key: rsa.RSAPrivateKey, controlled: None
) -> None:
    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            # An unbound sign-in must never become account activation.
            rejected = await auth.login(client, provider, "sign-in")
            assert rejected.status_code == 401
            assert rejected.headers["content-type"].startswith("text/html")
            assert "location" not in rejected.headers
            assert not memory.bindings and not memory.rows
            assert not (await auth.bootstrap(client))["authenticated"]
            started = await client.post(
                "/api/v1/auth/sign-up", headers=auth.SAME_ORIGIN, json={}
            )
            pairs = dict(
                parse_qsl(urlsplit(started.json()["data"]["authorization_url"]).query)
            )
            assert "screen_hint" not in pairs and pairs["prompt"] == "login"
            assert pairs["code_challenge_method"] == "S256"
            assert list(memory.attempts.values())[-1]["intent"] == "sign_up"
            query = provider.authorize(started).decode("ascii")
            returned = await client.get(
                "/api/v1/auth/callback?" + query, headers=auth.NAVIGATION
            )
            assert returned.status_code == 303 and returned.headers["location"] == "/"
            assert len(memory.bindings) == len(memory.rows) == 1
            assert (await auth.bootstrap(client))["authenticated"]
            owner = next(iter(memory.bindings.values()))[0].user_id
            before_tokens = provider.token_count
            await client.get("/api/v1/auth/callback?" + query, headers=auth.NAVIGATION)
            assert provider.token_count == before_tokens and len(memory.rows) == 1
            assert len(memory.bindings) == 1
            client.cookies.clear()
            signed_in = await auth.login(client, provider, "sign-in")
            assert signed_in.status_code == 303
            assert (await auth.bootstrap(client))["authenticated"]
            assert len(memory.bindings) == 1 and len(memory.rows) == 2
            assert all(row.projection.user_id == owner for row in memory.rows.values())

    asyncio.run(run())


@pytest.mark.parametrize(
    "case",
    [
        "issuer",
        "audience",
        "nonce",
        "email_verified",
        "c1",
        "expired",
        "signature",
        "state",
        "cookie",
    ],
)
def test_controlled_navigation_does_not_relax_callback_checks(
    key: rsa.RSAPrivateKey, controlled: None, case: str
) -> None:
    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-up", headers=auth.SAME_ORIGIN, json={}
            )
            query = provider.authorize(started, case=case).decode("ascii")
            if case == "state":
                values = dict(parse_qsl(query))
                values["state"] = auth.b64(b"x" * 32)
                query = urlencode(values)
            if case == "cookie":
                client.cookies.clear()
            response = await client.get(
                "/api/v1/auth/callback?" + query, headers=auth.NAVIGATION
            )
            assert response.status_code == 401
            assert response.headers["content-type"].startswith("text/html")
            assert "location" not in response.headers
            assert not memory.bindings and not memory.rows
            assert auth.COOKIE not in client.cookies
            assert not (await auth.bootstrap(client))["authenticated"]
            assert provider.token_count == int(case not in ("state", "cookie"))

    asyncio.run(run())
