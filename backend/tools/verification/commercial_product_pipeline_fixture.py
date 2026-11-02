"""Fictional Gamalytic and news seams for the actual commercial worker."""

from __future__ import annotations

import asyncio
import json

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowancePolicy,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.c_product_pipeline_fixture import NewsSources, activate_news
from tools.verification.daily_product_pipeline_setup import configure_local_cost


class CommercialSources(NewsSources):
    def __init__(self):
        super().__init__()
        self.mode = "normal"
        self.commercial_calls = []
        self.commercial_timeouts = []
        self.country_data = False

    def transport(self, stream):
        if stream != "gamalytic":
            original = super().transport(stream)

            async def qualified_identity(request):
                response = await original.handle_async_request(request)
                if (
                    stream == "igdb"
                    and request.url.host == "api.igdb.com"
                    and b"game_type.type" in request.content
                ):
                    rows = response.json()
                    for row in rows:
                        assert row["id"] in {1950, 1951}
                        row["game_type"] = {"type": "Main Game"}
                    return httpx.Response(200, json=rows)
                return response

            return httpx.MockTransport(qualified_identity)

        async def detail(request):
            assert request.method == "GET"
            assert request.headers["api-key"] == "synthetic-commercial-key"
            app = int(request.url.path.removeprefix("/game/"))
            assert app in {self.itad.app_id, self.itad.app_id + 1}
            self.commercial_calls.append((self.mode, app))
            if self.mode == "comparison-timeout" and app == self.itad.app_id + 1:
                try:
                    await asyncio.Event().wait()
                finally:
                    self.commercial_timeouts.append(app)
                raise AssertionError("Blocked source unexpectedly returned.")
            if self.mode == "all-failed":
                return httpx.Response(503)
            return httpx.Response(
                200,
                json=dict(
                    steamId=str(app),
                    itemType="game",
                    name="Clockwork Orchard" if app == self.itad.app_id else "Peer",
                    description="A fictional short product description.",
                    copiesSold=120,
                    players=180,
                    owners=240,
                    avgPlaytime=18.925,
                    revenue=1200,
                    totalRevenue=1500.25,
                    **(
                        {
                            "countryData": {"US": 25.125, "CN": 0}
                            if app == self.itad.app_id
                            else {"US": 60, "CN": 50}
                        }
                        if self.country_data
                        else {}
                    ),
                ),
            )

        return httpx.MockTransport(detail)


def activate_commercial(resources, *, countries=False, expanded=False, play=False):
    assert not play or expanded
    news = activate_news(resources)
    allowance = GamalyticAllowancePolicy(
        revision=1,
        enabled=True,
        request_limit=20,
        authorization_reference="fictional-whole-worker-no-supplier-authority",
    )
    data = news.model_dump(mode="json")
    data.update(version="uniform-research-policy-v8", revision=news.revision + 1)
    data["gamalytic"] = dict(
        permission={
            **data["profile_permission"],
            "authorization_reference": "fictional-commercial-product",
        },
        supplier_allowance_sha256=allowance.sha256,
        source_charge="explicitly-included-no-incremental-charge",
        maximum_comparison_details=1,
    )
    if countries:
        data["gamalytic"]["detail_contract"] = "gamalytic-detail-v2"
    if expanded:
        from game_market_intel.research_reports.strategy_capacity import (
            C_COST_VERSION,
            C_WIRE_BYTES,
        )

        data["strategy_cost"] = {
            **data["strategy_cost"],
            "version": C_COST_VERSION,
            "request_bytes": C_WIRE_BYTES,
        }
        data["language_profile"] = (
            "igdb-language-profile-request-v2"
            if play
            else "igdb-language-profile-request-v1"
        )
    # Play selection changes the profile contract; the uniform policy stays v8.
    policy_json = json.dumps(data)
    policy = UniformResearchPolicy.model_validate_json(policy_json)
    _admin, runtime, *_ = resources
    with Session(runtime.operator_engine) as session:
        configure_local_cost(
            session,
            calibrated_cost_policy(),
            limit=10_000_000_000,
            concurrent=2,
            enabled=False,
        )
        value = session.scalar(
            text("SELECT gmi.configure_gamalytic_allowance(0,:content)"),
            dict(content=canonical(allowance)),
        )
        assert value == allowance.sha256
        assert session.scalar(
            text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
            dict(p=canonical(policy)),
        )
        configure_local_cost(
            session,
            calibrated_cost_policy(),
            limit=10_000_000_000,
            concurrent=2,
            enabled=True,
        )
        session.commit()
    return policy
