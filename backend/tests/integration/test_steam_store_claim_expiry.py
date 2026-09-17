"""A claimed server submission survives pairing expiry while reserve commits."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.services.steam_browser_handoff import PAIRING_TTL_SECONDS

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_steam_store_controlled_api import store_client
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_steam_store_controlled_api import store_client
    from tests.unit import test_bff_direct_research_runtime as fixtures


def test_claimed_submission_survives_pairing_expiry_during_reserve(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        async with store_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, _, _, probe, state = values
            state["case"] = "age"
            request = fixtures.selected_request("steam")
            assert (
                await client.post(base.PATHS["steam"], headers=headers, json=request)
            ).status_code == 409
            issued = await client.post(
                base.STORE, headers=headers, json=dict(request, handoff_stage="begin")
            )
            assert issued.status_code == 200
            original = probe.commit

            def committed() -> None:
                original()
                if probe.calls[-2:] == ["reserve", "commit"]:
                    memory.monotonic += PAIRING_TTL_SECONDS + 1

            monkeypatch.setattr(probe, "commit", committed)
            body = base.submit_body(issued.json()["data"], sources)
            response = await client.post(base.STORE, headers=headers, json=body)
            assert response.status_code == 200, response.text
            assert response.json()["data"]["history_capture"]["status"] == "saved"
            assert model.calls == ["extraction", "selection"]
            assert (
                await client.post(base.STORE, headers=headers, json=body)
            ).status_code == 409

    asyncio.run(run())
