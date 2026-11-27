"""Fictional complete-worker web input; transport simulation, never live IO."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.official_web_allowance import (
    ContinuingWebAllowancePolicy,
    WebAllowancePolicy,
)
from game_market_intel.research_reports.official_web_quote import WebSupplierQuote
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.commercial_product_pipeline_fixture import (
    CommercialSources,
    activate_commercial,
)
from tools.verification.daily_product_pipeline_setup import configure_local_cost
from tools.verification.source_interactive_fixtures import GameWikidata


class OfficialWikidata(GameWikidata):
    def wikidata_payload(self):
        value = super().wikidata_payload()
        value["entities"]["Q42"]["claims"]["P856"] = [
            dict(
                type="statement",
                rank="normal",
                mainsnak=dict(
                    snaktype="value",
                    property="P856",
                    datatype="url",
                    datavalue=dict(
                        type="string", value="https://studio.example.com/game"
                    ),
                ),
            )
        ]
        return value


class EventSources(CommercialSources):
    extract_urls = ("https://studio.example.com/news/update",)

    def __init__(self):
        super().__init__()
        self.wikidata = OfficialWikidata()
        self.web_calls = []

    def transport(self, stream):
        if stream == "wikidata":
            return httpx.MockTransport(
                lambda _request: httpx.Response(
                    200, json=self.wikidata.wikidata_payload()
                )
            )
        if stream == "official_web":

            def web(request):
                assert request.url.host == "api.tavily.com"
                assert request.headers["authorization"] == "Bearer synthetic-web-key"
                call = json.loads(request.content)
                action = request.url.path.strip("/")
                self.web_calls.append((self.mode, action))
                if action == "search":
                    assert call["include_domains"] == ["studio.example.com"]
                    body = dict(
                        query=call["query"],
                        results=[
                            dict(
                                url="https://studio.example.com/news/update",
                                title="Clockwork Orchard update",
                            )
                        ],
                        usage={"credits": 1},
                    )
                else:
                    assert action == "extract"
                    assert call["urls"] == list(self.extract_urls)
                    body = dict(
                        results=[
                            dict(
                                url=call["urls"][0],
                                raw_content=(
                                    "Clockwork Orchard adds a fictional practice area."
                                ),
                            )
                        ],
                        failed_results=[],
                        usage={"credits": 1},
                    )
                return httpx.Response(200, json=body)

            return httpx.MockTransport(web)
        original = super().transport(stream)

        async def wire(request):
            response = await original.handle_async_request(request)
            if stream == "igdb" and request.url.host == "api.igdb.com":
                rows = response.json()
                for row in rows:
                    if row["id"] == 1950 and "external_games" in row:
                        row["external_games"].append(
                            dict(
                                uid="Q42",
                                external_game_source={"name": "Wikidata"},
                                **(
                                    {"id": row["id"] + 20000, "game": row["id"]}
                                    if b"external_games.game" in request.content
                                    else {}
                                ),
                            )
                        )
                return httpx.Response(200, json=rows)
            return response

        return httpx.MockTransport(wire)


def activate_events(
    resources,
    *,
    assessed_budget=False,
    expanded_input=False,
    full_scope=False,
    continuing_web=False,
    accounting_wait=False,
    accounting_policy="official-web-accounting-wait-v1",
    funded_events=False,
    strategic_wait=False,
    root_wait=False,
):
    assert not accounting_wait or (assessed_budget and continuing_web)
    assert not full_scope or (expanded_input and assessed_budget)
    assert not strategic_wait or expanded_input
    assert type(root_wait) is bool and (not root_wait or strategic_wait)
    prior = activate_commercial(resources)
    now = datetime.now(UTC)
    allowance = WebAllowancePolicy(
        revision=1,
        enabled=True,
        account_sha256="4" * 64,
        authority_sha256="e" * 64,
        period_starts_at=now - timedelta(hours=1),
        period_ends_at=now + timedelta(hours=1),
        verified_at=now,
        allocated_credits=Decimal(8),
        request_limit=8,
    )
    if continuing_web:
        allowance = ContinuingWebAllowancePolicy(
            revision=1,
            enabled=True,
            account_sha256=allowance.account_sha256,
            authority_sha256=allowance.authority_sha256,
            starts_at=now,
            verified_at=now,
            allocated_credits=allowance.allocated_credits,
            request_limit=allowance.request_limit,
        )
    data = prior.model_dump(mode="json")
    quote = WebSupplierQuote(
        account_sha256=allowance.account_sha256,
        allowance_sha256=allowance.sha256,
        pricing_evidence_sha256="6" * 64,
        reserve_usd_nano=8_000_000 if assessed_budget else 0,
        charge_basis=(
            "bounded-incremental-charge"
            if assessed_budget
            else "verified-included-charge"
        ),
        budget_accounting=(
            "matched-log-full-reservation-v1" if assessed_budget else None
        ),
        synthetic=data["profile_permission"]["synthetic"],
    )
    data.update(
        version="uniform-research-policy-v9",
        revision=prior.revision + 1,
        official_web=dict(
            provider_permission={
                **data["profile_permission"],
                "authorization_reference": "fictional-provider-access-only",
                "model_text": False,
                "model_metrics": False,
                "display": False,
                "export": False,
            },
            page_permission={
                **data["profile_permission"],
                "authorization_reference": "fictional-page-content-grant",
            },
            search_quote=quote.model_dump(mode="json"),
            extract_quote={
                **quote.model_dump(mode="json"),
                "pricing_evidence_sha256": "7" * 64,
            },
        ),
    )
    if accounting_wait:
        data["official_web"]["accounting_wait"] = accounting_policy
    if funded_events:
        assert accounting_wait and assessed_budget
        data["official_web"]["event_model_funding"] = "full-source-reservation-v1"
    if expanded_input:
        from game_market_intel.research_reports.strategy_capacity import (
            C_COST_VERSION,
            C_WIRE_BYTES,
        )

        for cost in (data["strategy_cost"], data["news"]["cost"]):
            cost.update(version=C_COST_VERSION, request_bytes=C_WIRE_BYTES)
        data["news"]["maximum_items"] = 20
    if strategic_wait:
        data["strategic_wait"] = "strategic-role-wait-v1"
    if root_wait:
        data["root_wait"] = "root-role-wait-v1"
    if full_scope:
        data["news"]["maximum_subjects"] = 4
        data["gamalytic"].update(
            maximum_comparison_details=3, detail_contract="gamalytic-detail-v2"
        )
        data["language_profile"] = "igdb-language-profile-request-v2"
    policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    _admin, runtime, *_rest, owners = resources
    # Use the same restricted operator entry required by real configuration.
    # The private helper and its tables remain unavailable to this login.
    with runtime.operator_engine.begin() as connection:
        connection.execute(
            text("SELECT set_config('app.operator_user_id',:owner,true)"),
            dict(owner=str(owners[0])),
        )
        assert (
            connection.scalar(
                text("SELECT gmi.configure_official_web_allowance(0,:p)"),
                dict(p=canonical(allowance)),
            )
            == allowance.sha256
        )
    with Session(runtime.operator_engine) as session:
        for enabled in (False, True):
            configure_local_cost(
                session,
                calibrated_cost_policy(),
                limit=10_000_000_000,
                concurrent=2,
                enabled=enabled,
            )
            if not enabled:
                assert session.scalar(
                    text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
                    dict(p=canonical(policy)),
                )
        session.commit()
    return policy
