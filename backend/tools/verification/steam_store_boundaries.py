"""Store-only task-PG permit and immutable parent checks using existing adapters."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUncertain,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)


async def store_boundaries(
    client: Any,
    headers: Any,
    direct: Any,
    owner: UUID,
    fixture: Any,
    model: Any,
    ledger: Any,
    post: Any,
    saved: Any,
    parent: str,
    evidence: Any,
    *,
    feedback: bool = False,
) -> None:
    import json

    family = "feedback" if feedback else "steam"
    gate, costs = direct.controlled_research, direct._cost_admission
    assert gate is not None and costs is not None
    request = validate_json_body(json.dumps(fixture.selected_store()).encode(), family)
    browser = SteamBrowserResearchComposite(**fixture.selected_store())
    a = costs.for_execution(gate.select(owner, family, request))
    b = costs.for_execution(gate.select(owner, family + "_browser", browser))
    operation = a.reserve(owner, LUNA_MODEL)
    before = ledger()
    for bound, op in ((b, operation), (a, replace(operation, owner=UUID(int=991)))):
        try:
            bound.dispatch(op, "extraction")
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Wrong Store permit admitted")
        assert ledger() == before
    a.close(operation)
    evidence["business"]["permit_probe_reserves"] = 1
    baseline = ledger(), len(model.requests), fixture.arrivals
    variants = (
        ControlledResearchConfiguration(),
        replace(gate.config, owner=UUID(int=992)),
        replace(gate.config, steam_app_id=fixture.app_id + 1),
        replace(gate.config, families=(family,)),
        replace(gate.config),
    )
    try:
        for config in variants:
            object.__setattr__(
                direct,
                "controlled_research",
                ControlledResearchAdmission(config, gate._clock),
            )
            response = await post(f"/api/v1/reports/{parent}/regeneration-intents", {})
            assert response.status_code != 200
            assert baseline == (ledger(), len(model.requests), fixture.arrivals)
    finally:
        object.__setattr__(direct, "controlled_research", gate)
    # Original receipts never authorize a child from another root or scope.
    fixture.case = "ok"
    reports = []
    for _ in range(3):
        reports.append(
            await saved(
                await post(
                    "/api/v1/research-reports/igdb-steam-store-player-feedback"
                    if feedback
                    else "/api/v1/research-reports/igdb-steam-store-profile",
                    fixture.selected_store(),
                )
            )
        )
    assert len(gate._parents) == 5
    latest = await client.get("/api/v1/reports", headers=headers)
    assert latest.status_code == 200 and len(latest.json()["data"]["reports"]) == 5
    assert (
        await post(f"/api/v1/reports/{parent}/regeneration-intents", {})
    ).status_code != 200
    # Capacity cannot relabel a committed publication as failed; newest has no receipt.
    assert (
        await post(f"/api/v1/reports/{reports[-1]}/regeneration-intents", {})
    ).status_code != 200
    admitted = await post(f"/api/v1/reports/{reports[0]}/regeneration-intents", {})
    assert admitted.status_code == 200, admitted.text
    intent = {
        "regeneration_intent_id": admitted.json()["data"]["regeneration_intent_id"]
    }
    deleted = await client.request(
        "DELETE", f"/api/v1/reports/{reports[0]}", headers=headers, json={}
    )
    assert deleted.status_code == 200
    before = ledger(), len(model.requests), fixture.arrivals
    assert (
        await post("/api/v1/research-reports/regeneration-intents/run", intent)
    ).status_code != 200
    assert before == (ledger(), len(model.requests), fixture.arrivals)
    evidence["business"]["deletions"] = 1
