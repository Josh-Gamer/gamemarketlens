"""Single-entry dispatch retains authentication, capacity, cost and identity gates."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchExecution,
)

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
