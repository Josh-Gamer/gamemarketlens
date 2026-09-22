"""Synthetic publication, closed resource graphs and fresh saved-parent requests."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr

from game_market_intel.api.bff_itad_config import itad_configuration
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import LUNA_MODEL
from game_market_intel.services import research_reports
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    IgdbItadGameProfileAdapter,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from tools.verification.itad_fixtures import KEY, NOW, ItadFixture
from tools.verification.offline_isolation import installed_offline_cli_guards

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_auth_api import ORIGIN as ORIGIN
    from test_bff_auth_api import bootstrap as bootstrap
    from test_bff_auth_api import login as login
    from test_controlled_research import CommandProbe
    from test_itad_report import profile_inputs
    from test_itad_report import selected as selected
    from test_research_cost_luna import luna_model
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_auth_api import ORIGIN, bootstrap, login
    from tests.unit import test_bff_direct_research_runtime as fixtures
    from tests.unit.test_controlled_research import CommandProbe
    from tests.unit.test_itad_report import profile_inputs, selected
    from tests.unit.test_research_cost_luna import luna_model

__all__ = ["DIRECT", "ORIGIN", "base", "boot", "bootstrap", "login", "selected"]
DIRECT = "/api/v1/research-reports/available-sources"


@asynccontextmanager
async def boot(
    memory: base.ContinuationMemory,
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    saved_parent: dict[str, str] | None = None,
) -> AsyncIterator[tuple[Any, ...]]:
    fixture, model, probe = ItadFixture(), luna_model(), CommandProbe()
    model.costs.policy = current_cost_policy()
    provider = base.ProtocolTransport(key, memory)
    monkeypatch.setattr(
        research_reports, "datetime", SimpleNamespace(now=lambda tz: memory.now)
    )
    app = memory.continuation_app(provider, fixtures.SyntheticSources(), model)
    async with AsyncExitStack() as stack:
        stack.enter_context(installed_offline_cli_guards())
        await stack.enter_async_context(app.router.lifespan_context(app))
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url=ORIGIN
        ) as auth:
            if memory.bindings:
                response = await login(
                    auth,
                    provider,
                    path="sign-in",
                    subject="synthetic-a",
                    email="synthetic-a@example.test",
                )
                assert response.status_code == 303
                session = await bootstrap(auth)
                csrf = session["csrf_token"]
                owner = next(iter(memory.bindings.values()))[0].user_id
            else:
                owner, csrf = await base.signed_in(auth, provider)
            cookies = "; ".join(f"{k}={v}" for k, v in auth.cookies.items())
        values = profile_inputs()
        profile = json.loads(values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"])
        profile.update(
            owner=str(owner),
            start=(memory.now - timedelta(seconds=1))
            .isoformat()
            .replace("+00:00", "Z"),
            end=(memory.now + timedelta(minutes=59)).isoformat().replace("+00:00", "Z"),
        )
        if saved_parent is not None:
            profile["saved_parent"] = saved_parent
        values["GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT"] = json.dumps(profile)
        gate = ControlledResearchAdmission(
            itad_configuration(values), lambda: memory.now
        )
        direct = memory.direct
        assert direct is not None
        object.__setattr__(direct, "controlled_research", gate)
        object.__setattr__(
            direct,
            "_cost_admission",
            ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate),
        )
        object.__setattr__(
            direct,
            "_settings",
            direct._settings.model_copy(
                update={"research_report_openai_model": LUNA_MODEL}
            ),
        )
        object.__setattr__(
            direct,
            "_itad_igdb",
            IgdbGameProfileSourceService(
                fixture,
                IdentityCredentials("synthetic-client", "synthetic-secret"),
                adapter=IgdbItadGameProfileAdapter(),
                utc_clock=lambda: memory.now,
            ),
        )
        itad = ItadPriceSource(
            SecretStr(KEY),
            transport=httpx.MockTransport(fixture.handle),
            utc_clock=lambda: memory.now,
        )
        object.__setattr__(direct, "_itad", itad)
        wrapped = RenderFreeIngress(
            app,
            host=ORIGIN.removeprefix("https://"),
            research_mode="itad_price_selected",
            research_families=("igdb_itad_price_snapshot",),
        )
        headers = {**base.SAME_ORIGIN, "X-GMI-CSRF": csrf, "Cookie": cookies}
        model.on_call = lambda: base.assert_closed(memory)
        assert not gate._parents and not fixture.requests and not model.requests
        failure: Exception | None = None
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(wrapped),
            base_url=ORIGIN.replace("https:", "http:"),
            headers=headers,
        ) as client:
            try:
                yield client, owner, gate, fixture, model, probe, app, provider
            except Exception as error:
                failure = error
    if failure is not None:
        raise failure


def test_old_window_root_reopens_but_new_boot_has_no_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        memory = base.ContinuationMemory()
        memory.now = NOW
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        async with boot(memory, key, monkeypatch) as values:
            client, owner, gate, fixture, model, probe = values[:6]
            response = await client.post(
                DIRECT, json={"selection": selected().model_dump()}
            )
            assert response.status_code == 200, response.text
            capture = response.json()["data"]["history_capture"]
            assert capture["status"] == "saved", capture
            parent_id = capture["report_id"]
            original = memory.saved[(owner, parent_id)]
            assert len(gate._parents) == 1
            assert len(fixture.requests) == 3 and len(model.requests) == 2
            old_intent = await client.post(
                base.CREATE.replace("{report_id}", parent_id), json={}
            )
            assert old_intent.status_code == 200, old_intent.text
        assert memory.continuation is not None and memory.continuation._closed
        memory.now += timedelta(hours=2)
        memory.monotonic += 7200
        async with boot(memory, key, monkeypatch) as values:
            client, owner, gate, fixture, model, probe = values[:6]
            detail = await client.get("/api/v1/reports/" + parent_id)
            assert detail.status_code == 200, detail.text
            denied = await client.post(
                base.CREATE.replace("{report_id}", parent_id), json={}
            )
            assert denied.status_code == 409, denied.text
            replay = await client.post(
                base.RUN,
                json={
                    "regeneration_intent_id": old_intent.json()["data"][
                        "regeneration_intent_id"
                    ]
                },
            )
            assert replay.status_code == 409, replay.text
            assert memory.saved[(owner, parent_id)] == original
            assert not gate._parents and not fixture.requests and not model.requests
            assert not probe.calls

    asyncio.run(run())
