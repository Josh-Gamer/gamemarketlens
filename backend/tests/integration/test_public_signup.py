"""R5 public navigation through the real composition and synthetic OIDC."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api import protected_app
from game_market_intel.api.bff_application_config import (
    BffApplicationConfiguration,
    BffApplicationConfigurationError,
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.api.bff_auth_app import create_authentication_bff_app
from game_market_intel.api.protected_web_app import create_protected_web_app
from game_market_intel.api.render_entry import (
    RenderPreparationError,
    prepare_render_app,
)

if TYPE_CHECKING:
    import test_bff_auth_api as auth
    from test_bff_application_config import synthetic_configuration
    from test_bff_auth_http import BASE, raw_request
    from test_render_entry import render_inputs
    from test_web_bundle import write_bundle
else:
    from tests.integration import test_bff_auth_api as auth
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_auth_http import BASE, raw_request
    from tests.unit.test_render_entry import render_inputs
    from tests.unit.test_web_bundle import write_bundle

FLAG = "GMI_BFF_PUBLIC_SIGNUP_ENABLED"
PATH = "/api/v1/auth/capabilities"


@pytest.mark.parametrize("value", [None, "false", "true"])
def test_render_snapshot_selects_navigation_and_capability(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    write_bundle(tmp_path)
    inputs = render_inputs(tmp_path)
    if value is not None:
        inputs[FLAG] = value
    captured: list[BffApplicationConfiguration] = []
    original = BffApplicationResources

    def capture(configuration: BffApplicationConfiguration, *args: Any) -> Any:
        captured.append(configuration)
        return original(configuration, *args)

    monkeypatch.setattr(protected_app, "BffApplicationResources", capture)
    app = prepare_render_app(inputs)
    enabled = value == "true"
    assert captured[0].http.controlled_account_activation is not enabled
    assert captured[0].http.public_sign_up_enabled is enabled
    # The immutable snapshot survives caller mutation without acquiring resources.
    inputs[FLAG] = "false" if enabled else "true"

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app),
            base_url=inputs["GMI_BFF_EXPECTED_ORIGIN"].replace("https:", "http:"),
        ) as client:
            response = await client.get(
                PATH,
                headers={
                    "Origin": inputs["GMI_BFF_EXPECTED_ORIGIN"],
                    "Sec-Fetch-Site": "same-origin",
                },
            )
            assert response.status_code == 200
            assert response.json() == {
                "data": {"public_sign_up_enabled": enabled},
                "warnings": [],
                "errors": [],
            }
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"

    asyncio.run(run())


@pytest.mark.parametrize(
    "value", ["", "TRUE", "False", " true", "false ", "1", 1, True, None]
)
def test_invalid_flag_fails_closed(tmp_path: Path, value: Any) -> None:
    inputs = synthetic_configuration()
    inputs[FLAG] = value
    with pytest.raises(BffApplicationConfigurationError, match=FLAG):
        load_bff_application_configuration(inputs)
    render = render_inputs(tmp_path)
    render[FLAG] = value
    with pytest.raises(RenderPreparationError):
        prepare_render_app(render)


@pytest.mark.parametrize("controlled", [False, True])
def test_generic_defaults_and_explicit_conflicts(controlled: bool) -> None:
    inputs = synthetic_configuration()
    config = load_bff_application_configuration(
        inputs, controlled_account_activation=controlled
    )
    assert config is not None
    assert config.http.controlled_account_activation is controlled
    assert config.http.public_sign_up_enabled is False
    inputs[FLAG] = "false" if controlled else "true"
    config = load_bff_application_configuration(
        inputs, controlled_account_activation=controlled
    )
    assert config is not None
    assert config.http.public_sign_up_enabled is not controlled
    inputs[FLAG] = "true" if controlled else "false"
    for factory in (protected_app.create_protected_app, create_protected_web_app):
        with pytest.raises(BffApplicationConfigurationError, match=FLAG):
            factory(inputs, controlled_account_activation=controlled)
    assert not protected_app.create_protected_app(
        {"GMI_BFF_MODE": "disabled", FLAG: "true"}
    ).routes


@pytest.mark.parametrize(
    "case",
    [
        "valid",
        "query",
        "encoded_path",
        "trailing_slash",
        "post",
        "head",
        "cross_origin",
        "oversize",
        "body",
        "transfer",
        "duplicate",
        "header_size",
    ],
)
def test_capability_has_no_runtime_body_read_or_broad_namespace(case: str) -> None:
    app = create_authentication_bff_app(
        replace(auth.config(), public_sign_up_enabled=True)
    )
    headers = list(BASE[:3])
    options: dict[str, Any] = {"method": "GET", "path": PATH, "body": b""}
    if case == "query":
        options["query"] = b"returnTo=https%3A%2F%2Fother.invalid"
    elif case == "encoded_path":
        options["raw_path"] = b"/api/v1/auth/%63apabilities"
    elif case == "trailing_slash":
        options["path"] += "/"
    elif case in ("post", "head"):
        options["method"] = case.upper()
    elif case == "cross_origin":
        headers[1] = (b"origin", b"https://other.invalid")
    elif case == "oversize":
        headers.append((b"content-length", b"1025"))
    elif case == "body":
        headers.append((b"content-length", b"1"))
    elif case == "transfer":
        headers.append((b"transfer-encoding", b"chunked"))
    elif case == "duplicate":
        headers.append(headers[1])
    elif case == "header_size":
        headers.append((b"x-large", b"x" * 32768))
    status, returned, body, reads = asyncio.run(raw_request(app, headers, **options))
    assert reads == 0 and b"set-cookie" not in dict(returned)
    response_headers = dict(returned)
    assert response_headers[b"cache-control"] == b"no-store"
    assert response_headers[b"x-content-type-options"] == b"nosniff"
    assert len(body) < 1024
    if case == "valid":
        assert status == 200
        assert json.loads(body)["data"] == {"public_sign_up_enabled": True}
    else:
        assert status in (400, 403, 404, 405, 413)


@pytest.fixture(scope="module")
def key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.mark.parametrize("verified", [False, None, "true", 1])
def test_signed_unverified_claims_never_activate(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, verified: object
) -> None:
    selected = replace(auth.config(), public_sign_up_enabled=True)
    monkeypatch.setattr(auth, "config", lambda: selected)

    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-up", headers=auth.SAME_ORIGIN, json={}
            )
            query = provider.authorize(started).decode("ascii")
            claims = next(iter(provider.codes.values()))["claims"]
            if verified is None:
                del claims["email_verified"]
            else:
                claims["email_verified"] = verified
            response = await client.get(
                "/api/v1/auth/callback?" + query, headers=auth.NAVIGATION
            )
            assert response.status_code == 401
            assert response.headers["content-type"].startswith("text/html")
            assert "location" not in response.headers
            assert auth.COOKIE not in client.cookies
            assert not memory.bindings and not memory.rows
            assert not (await auth.bootstrap(client))["authenticated"]
            # Rejection does not imply zero audit/attempt writes.
            assert memory.attempts

    asyncio.run(run())


def test_expired_verified_flow_requires_fresh_signup(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    selected = replace(auth.config(), public_sign_up_enabled=True)
    monkeypatch.setattr(auth, "config", lambda: selected)

    async def run() -> None:
        memory = auth.AuthMemory()
        provider = auth.ProtocolTransport(key, memory)
        async with auth.client_for(memory, provider) as client:
            started = await client.post(
                "/api/v1/auth/sign-up", headers=auth.SAME_ORIGIN, json={}
            )
            query = provider.authorize(started).decode("ascii")
            memory.now += timedelta(minutes=9)
            await client.get("/api/v1/auth/callback?" + query, headers=auth.NAVIGATION)
            assert not memory.bindings and not memory.rows
            assert provider.token_count == 0
            # A provider-side signup reached from sign-in still cannot bind.
            await auth.login(client, provider, "sign-in")
            assert not memory.bindings and not memory.rows
            await auth.login(client, provider, "sign-up")
            assert len(memory.bindings) == len(memory.rows) == 1
            assert (await auth.bootstrap(client))["authenticated"]

    asyncio.run(run())
