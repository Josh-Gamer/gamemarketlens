"""Single-entry dispatch retains authentication, capacity, cost and identity gates."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.api.bff_itad_config import itad_configuration
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    ControlledResearchExecution,
)
from tools.verification.itad_fixtures import NOW, ItadFixture

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import DirectMemory, direct_client
    from test_bff_direct_research_api import key as key
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import SAME_ORIGIN, secure, signed_in
    from test_itad_report import profile_inputs, service
    from test_research_cost_support import SyntheticCostAdmission
else:
    from tests.integration.test_bff_direct_research_api import (
        SAME_ORIGIN,
        DirectMemory,
        ProtocolTransport,
        SyntheticModel,
        SyntheticSources,
        direct_client,
        secure,
        selected_request,
        signed_in,
    )
    from tests.integration.test_bff_direct_research_api import key as key
    from tests.unit.test_itad_report import profile_inputs, service
    from tests.unit.test_research_cost_support import SyntheticCostAdmission

PATH = "/api/v1/research-reports/available-sources"


@pytest.mark.parametrize("family", ["igdb", "wikidata", "combined"])
def test_report_language_cannot_activate_other_report_families(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            response = await client.post(
                PATH,
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json={
                    "selection": selected_request(family),
                    "report_language": "zh-CN",
                },
            )
            secure(response)
            assert response.status_code == 400
            assert not sources.calls and not model.calls
            assert not memory.publications and not model.costs.operations

    asyncio.run(run())


class ConfiguredCosts(SyntheticCostAdmission):
    def for_execution(self, context: ControlledResearchExecution) -> ConfiguredCosts:
        assert context.family == "igdb_itad_price_snapshot"
        return self


@pytest.mark.parametrize("family", ["igdb", "wikidata", "combined"])
@pytest.mark.parametrize("missing_wikidata", [False, True])
def test_one_entry_keeps_existing_metadata_and_partial_contracts(
    key: rsa.RSAPrivateKey, family: DirectFamily, missing_wikidata: bool
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        sources.wikidata_unavailable = missing_wikidata
        provider = ProtocolTransport(key, memory)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            response = await client.post(
                PATH,
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json={"selection": selected_request(family)},
            )
            secure(response)
            if missing_wikidata and family == "wikidata":
                assert response.status_code == 503
                assert not model.calls and not memory.publications
                return
            assert response.status_code == 200, response.text
            assert len(memory.publications) == 1
            assert len(model.costs.operations) == 1 and model.costs.held == 0
            assert model.calls == ["extraction", "selection"]
            if missing_wikidata and family == "combined":
                assert "igdb_partial" in response.text

    asyncio.run(run())


@pytest.mark.parametrize(
    "scenario",
    ["complete", "empty", "missing_key", "identity", "closed", "budget", "csrf"],
)
def test_one_entry_itad_partial_or_denial_uses_one_bounded_operation(
    key: rsa.RSAPrivateKey, scenario: str
) -> None:
    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        model.costs = ConfiguredCosts()
        provider, fixture = ProtocolTransport(key, memory), ItadFixture()
        if scenario == "empty":
            fixture.prices[0]["deals"] = []
        strict = service(fixture, model)
        async with direct_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            assert memory.direct is not None
            configuration = replace(itad_configuration(profile_inputs()), owner=owner)
            if scenario == "closed":
                configuration = ControlledResearchConfiguration(mode="closed")
            object.__setattr__(
                memory.direct,
                "controlled_research",
                ControlledResearchAdmission(configuration, lambda: NOW),
            )
            if scenario != "missing_key":
                object.__setattr__(memory.direct, "_itad", strict._itad)
                object.__setattr__(memory.direct, "_itad_igdb", strict._igdb)
            if scenario == "budget":
                model.costs.enabled = False
            selection = selected_request("combined")
            if scenario == "identity":
                selection["selected_match_id"] = "gim-000000000000"
            response = await client.post(
                PATH,
                headers=dict(
                    SAME_ORIGIN,
                    **{"X-GMI-CSRF": "invalid" if scenario == "csrf" else csrf},
                ),
                json={"selection": selection},
            )
            secure(response)
            if scenario in ("identity", "closed", "budget", "csrf"):
                assert response.status_code in (403, 409, 503), response.text
                assert not model.calls and not memory.publications
                assert not sources.calls and not fixture.queries
                assert not fixture.requests and not model.costs.operations
                return
            assert response.status_code == 200, response.text
            assert len(memory.publications) == 1 and len(memory.saved) == 1
            assert model.calls == ["extraction", "selection"]
            assert len(model.costs.operations) == 1 and model.costs.held == 0
            prepared = memory.publications[0]
            if scenario == "complete":
                assert b"price_evidence" in prepared.report_json_bytes
                assert "partial_price_source" not in response.text
            else:
                assert "partial_price_source" in response.text
                assert b"Partial report:" in prepared.report_json_bytes
                assert b"Partial report:" in prepared.report_markdown_bytes
                assert b"price_evidence" not in prepared.report_json_bytes
            assert len(fixture.queries) == (0 if scenario == "missing_key" else 1)
            assert len(fixture.requests) == (0 if scenario == "missing_key" else 3)
            assert sources.calls == (["igdb"] if scenario == "missing_key" else [])
            data = response.json()["data"]
            detail = await client.get(
                data["history_capture"]["detail_path"], headers=SAME_ORIGIN
            )
            assert detail.status_code == 200
            if scenario != "complete":
                assert "Partial report:" in detail.text

    asyncio.run(run())
