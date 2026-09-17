"""Synthetic-PG security probes over the actual metadata BFF dependencies."""

from __future__ import annotations

from dataclasses import replace
from typing import Any
from uuid import UUID

from sqlalchemy import text

from game_market_intel.api.bff_direct_research_http import validate_json_body
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUncertain,
)


async def boundaries(
    client: Any,
    headers: Any,
    direct: Any,
    owner: UUID,
    transport: Any,
    model: Any,
    ledger: Any,
    admin: Any,
    evidence: Any,
    parent: str,
) -> None:
    import json

    gate, costs = direct.controlled_research, direct._cost_admission
    assert gate is not None and costs is not None
    first = gate.select(
        owner,
        "igdb",
        validate_json_body(json.dumps(transport.selected("igdb")).encode(), "igdb"),
    )
    other = gate.select(
        owner,
        "wikidata",
        validate_json_body(
            json.dumps(transport.selected("wikidata")).encode(), "wikidata"
        ),
    )
    a, b = costs.for_execution(first), costs.for_execution(other)
    operation = a.reserve(owner, LUNA_MODEL)
    evidence["business"]["permit_probe_reserves"] = 1
    before = ledger()
    for bound, op in ((b, operation), (a, replace(operation, owner=UUID(int=991)))):
        try:
            bound.dispatch(op, "extraction")
        except ResearchCostUncertain:
            pass
        else:
            raise AssertionError("Cross-scope operation was accepted")
        assert ledger() == before
    a.close(operation)
    baseline = (len(transport.sources.calls), len(model.requests), ledger())
    # Each replacement is an independent server profile and must lose old receipts.
    variants = (
        ControlledResearchConfiguration(),
        replace(gate.config, owner=UUID(int=992)),
        replace(gate.config, igdb_id=987654),
        replace(gate.config),
    )
    try:
        for config in variants:
            object.__setattr__(
                direct,
                "controlled_research",
                ControlledResearchAdmission(config, gate._clock),
            )
            response = await client.post(
                f"/api/v1/reports/{parent}/regeneration-intents",
                headers=headers,
                json={},
            )
            assert response.status_code != 200
            if config.mode == "closed" or config.owner != owner:
                response = await client.post(
                    "/api/v1/research-reports/wikidata-game-profile",
                    headers=headers,
                    json=transport.selected("wikidata"),
                )
                assert response.status_code == 503
            assert (
                len(transport.sources.calls),
                len(model.requests),
                ledger(),
            ) == baseline
    finally:
        object.__setattr__(direct, "controlled_research", gate)
    # Fixture status mutation tests active-user enforcement with a matching owner.
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:owner"),
            {"owner": owner},
        )
    evidence["fixture_writes"]["disabled_owner_status"] = 1
    try:
        response = await client.post(
            "/api/v1/research-reports/wikidata-game-profile",
            headers=headers,
            json=transport.selected("wikidata"),
        )
        assert response.status_code == 401
        assert (len(transport.sources.calls), len(model.requests), ledger()) == baseline
    finally:
        with admin.begin() as c:
            c.execute(
                text("UPDATE gmi.users SET status='active' WHERE user_id=:owner"),
                {"owner": owner},
            )
        evidence["fixture_writes"]["disabled_owner_fixture_restore"] = 1
