"""Cost errors and publication remain independent on the real protected HTTP path."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)

if TYPE_CHECKING:
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_api import PATHS, DirectMemory, direct_client
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_history_api import SAME_ORIGIN, signed_in
else:
    from tests.integration.test_bff_direct_research_api import (
        PATHS,
        SAME_ORIGIN,
        DirectMemory,
        ProtocolTransport,
        direct_client,
        signed_in,
    )
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )


@pytest.mark.parametrize(
    "fault,attempts",
    [
        ("reserve", 0),
        ("dispatch", 0),
        ("missing_usage", 1),
        ("extraction_parse", 1),
        ("synthesis_parse", 2),
        ("settle", 1),
    ],
)
def test_cost_failures_are_finite_without_hidden_retry(
    monkeypatch: pytest.MonkeyPatch, fault: str, attempts: int
) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    async def run() -> None:
        memory, sources, model = DirectMemory(), SyntheticSources(), SyntheticModel()
        provider = ProtocolTransport(
            rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
        )
        create = model.create

        def fail_command(*args: object, **kwargs: object) -> None:
            if fault == "reserve":
                raise ResearchCostUnavailable()
            raise ResearchCostUncertain()

        def fail_response(**request: Any) -> dict[str, Any]:
            raw = create(**request)
            if fault == "missing_usage":
                raw["usage"] = None
            elif fault == "extraction_parse" or (
                fault == "synthesis_parse" and len(model.requests) == 2
            ):
                raw["output"][0]["content"][0]["text"] = "{"
            return raw

        if fault in ("reserve", "dispatch", "settle"):
            monkeypatch.setattr(model.costs, fault, fail_command)
        else:
            monkeypatch.setattr(model, "create", fail_response)
        async with direct_client(memory, provider, sources, model) as client:
            _, csrf = await signed_in(client, provider)
            response = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
            assert response.status_code == 503
            assert response.headers["cache-control"] == "no-store"
            data = response.json()
            code = (
                "research_cost_unavailable"
                if fault == "reserve"
                else "research_attempt_uncertain"
            )
            assert data["errors"][0]["code"] == code and data["data"] is None
            assert len(model.requests) == attempts
            assert not memory.saved and not memory.publications
            assert model.costs.spent == (
                880
                if fault == "synthesis_parse"
                else 440
                if fault == "extraction_parse"
                else 0
            )
            if fault in ("missing_usage", "settle"):
                assert model.costs.held == model.costs.policy.reserve("extraction")
            assert memory.direct is not None
            assert memory.direct.admission._active["generation"] == 0

    asyncio.run(run())
