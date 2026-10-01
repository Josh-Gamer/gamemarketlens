"""Custom identity issuer never changes the pinned Management token/API origin."""

import asyncio
import json
from collections.abc import Iterator, Mapping
from dataclasses import replace
from time import monotonic

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_revalidation_config import (
    REVALIDATION_TENANT_KEY,
    revalidation_configuration,
)
from game_market_intel.authentication.auth0_domains import auth0_origin
from game_market_intel.authentication.password_revalidation import (
    AbsentPasswordObservation,
    ManagementConfiguration,
    ManagementPasswordClient,
)
from game_market_intel.storage.postgresql.issuer_cutover import (
    IssuerCutoverPlan,
    IssuerInventory,
)

OLD = "https://synthetic-r5.us.auth0.com/"
NEW = "https://login.synthetic-gmi.example.invalid/"


@pytest.mark.parametrize(
    "bad",
    [
        "http://login.example.invalid/",
        "https://login.example.invalid",
        "https://Login.example.invalid/",
        "https://login.example.invalid:443/",
        "https://name:pass@login.example.invalid/",
        "https://login.example.invalid/path",
        "https://login.example.invalid/?",
        "https://login.example.invalid/#",
        "https://login.example.invalid/\n",
        "https://127.0.0.1/",
        "https://[::1]/",
        "https://-login.example.invalid/",
        "https://login_.example.invalid/",
        "https://login.example.invalid./",
    ],
)
def test_identity_origin_is_exact_and_canonical(bad: str) -> None:
    with pytest.raises(ValueError, match="configuration invalid"):
        auth0_origin(bad)


def test_custom_issuer_requires_explicit_tenant_transport() -> None:
    with pytest.raises(ValueError):
        ManagementConfiguration(NEW, "Database", "client", SecretStr("s" * 32))
    for bad in (NEW, OLD.replace(".auth0.com/", ".auth0.com.evil.invalid/")):
        with pytest.raises(ValueError):
            ManagementConfiguration(
                NEW, "Database", "client", SecretStr("s" * 32), tenant_issuer=bad
            )
    configured = ManagementConfiguration(
        NEW, "Database", "client", SecretStr("s" * 32), tenant_issuer=OLD
    )
    assert configured.issuer == NEW
    assert configured.management_origin == OLD
    assert configured.audience == OLD + "api/v2/"
    assert "s" * 32 not in repr(configured)


def test_custom_domain_password_reads_keep_token_and_api_on_same_tenant() -> None:
    calls: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "synthetic-r5.us.auth0.com"
        assert "cookie" not in request.headers
        calls.append(request.method)
        if request.method == "POST":
            assert str(request.url) == OLD + "oauth/token"
            assert json.loads(request.content)["audience"] == OLD + "api/v2/"
            return httpx.Response(
                200,
                json=dict(
                    access_token="synthetic-access-token",
                    expires_in=600,
                    scope="read:users",
                    token_type="Bearer",
                ),
            )
        assert request.url.path == "/api/v2/users/auth0|same"
        return httpx.Response(
            200,
            json=dict(
                user_id="auth0|same",
                identities=[
                    dict(
                        connection="Database",
                        provider="auth0",
                        user_id="same",
                        isSocial=False,
                    )
                ],
            ),
        )

    client = ManagementPasswordClient(
        ManagementConfiguration(
            NEW, "Database", "client", SecretStr("s" * 32), tenant_issuer=OLD
        ),
        transport=httpx.MockTransport(respond),
    )

    async def permit(kind: str) -> None:
        assert kind in {"token", "user"}

    async def run() -> None:
        result = await client.observe(
            "auth0|same", deadline=monotonic() + 10, permit=permit
        )
        assert isinstance(result, AbsentPasswordObservation)

    try:
        asyncio.run(run())
    finally:
        client.close()
    assert calls == ["POST", "GET"]


def test_disabled_revalidation_does_not_read_optional_tenant() -> None:
    class Disabled(Mapping[str, str]):
        def __getitem__(self, key: str) -> str:
            assert key != REVALIDATION_TENANT_KEY
            raise KeyError(key)

        def __iter__(self) -> Iterator[str]:
            return iter(())

        def __len__(self) -> int:
            return 0

    assert revalidation_configuration(Disabled(), {}) is None


def test_plan_requires_exact_inventory_and_explicit_quiescence() -> None:
    plan = IssuerCutoverPlan(
        OLD,
        NEW,
        "synthetic-r5",
        "synthetic-connection",
        "https://synthetic-gmi.example.invalid",
        IssuerInventory(2, "a" * 64),
        True,
    )
    for changed in (
        dict(service_quiesced=False),
        dict(new_issuer=OLD),
        dict(inventory=IssuerInventory(0, "a" * 64)),
        dict(inventory=IssuerInventory(True, "a" * 64)),
        dict(inventory=IssuerInventory(1001, "a" * 64)),
        dict(inventory=IssuerInventory(2, "BAD")),
    ):
        with pytest.raises(ValueError):
            replace(plan, **changed)
