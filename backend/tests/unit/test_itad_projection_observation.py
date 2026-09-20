"""Finite quote exclusions survive unavailable results without retaining quotes."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from sqlalchemy.engine import Engine

from game_market_intel.api import bff_application_resources as resources_module
from game_market_intel.api.bff_application_config import (
    load_bff_application_configuration,
)
from game_market_intel.api.bff_application_resources import BffApplicationResources
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.itad_prices import ItadSourceError
from game_market_intel.sources.itad_projection import ItadOmission
from tools.verification.itad_fixtures import ITAD_ID, KEY, NOW, SENTINEL, ItadFixture

if TYPE_CHECKING:
    from test_bff_application_config import synthetic_configuration
    from test_bff_application_resources import ResourceProbe
    from test_itad_prices import acquire
    from test_itad_report import profile_inputs
else:
    from tests.unit.test_bff_application_config import synthetic_configuration
    from tests.unit.test_bff_application_resources import ResourceProbe
    from tests.unit.test_itad_prices import acquire
    from tests.unit.test_itad_report import profile_inputs


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("voucher", "ITAD_ONLY_COUPON", "voucher_condition"),
        ("platforms", [], "windows_unconfirmed"),
        ("timestamp", "2026-09-19T06:06:00Z", "future_timestamp"),
        ("timestamp", "2026-09-01T00:00:00Z", "stale_timestamp"),
        ("expiry", "2026-09-19T06:00:00Z", "expired"),
    ],
)
@pytest.mark.parametrize("excluded", [1, 2])
def test_partial_and_unavailable_keep_only_finite_reasons(
    field: str, value: Any, reason: str, excluded: int
) -> None:
    fixture = ItadFixture()
    for deal in fixture.prices[0]["deals"][:excluded]:
        deal[field] = value
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    if excluded == 2:
        with pytest.raises(ItadSourceError, match="itad_unavailable"):
            acquire(fixture, on_projection=observer.itad_projection)
    else:
        result = acquire(fixture, on_projection=observer.itad_projection)
        assert result.coverage == "partial" and result.offers[0].shop.id == 35
    assert len(fixture.requests) == 3 and len(receipts) == 1
    row = json.loads(receipts[0])
    assert set(row) == {
        "receipt",
        "boot",
        "sequence",
        "utc",
        "event",
        "category",
        "offer_count",
        "omissions",
    }
    assert row["event"] == "itad_projection" and row["category"] == "itad.prices"
    assert row["offer_count"] == 2 - excluded
    assert row["omissions"] == [
        {"shop_id": shop, "reason": reason} for shop in (61, 35)[:excluded]
    ]
    assert not any(
        secret in receipts[0]
        for secret in (
            KEY,
            SENTINEL,
            ITAD_ID,
            "Synthetic",
            "https:",
            "ITAD_ONLY_COUPON",
        )
    )


@pytest.mark.parametrize("case", ["complete", "empty", "excluded"])
def test_default_composition_wires_projection_before_unavailable(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    fixture = ItadFixture()
    if case == "empty":
        fixture.prices[0]["deals"] = []
    elif case == "excluded":
        for deal in fixture.prices[0]["deals"]:
            deal["platforms"] = []
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    monkeypatch.setattr(resources_module, "BffResearchObservation", lambda: observer)
    probe = ResourceProbe(monkeypatch)

    def admit(engine: Engine, category: str) -> str:
        probe.admit(engine, category)
        return "r4it0016"

    monkeypatch.setattr(resources_module, "admit_application_database", admit)
    config = load_bff_application_configuration(
        synthetic_configuration() | profile_inputs()
    )
    assert config is not None
    factories = replace(
        probe.factories(),
        itad_transport=lambda: httpx.MockTransport(fixture.handle),
        utc_clock=lambda: NOW,
    )
    resources = BffApplicationResources(config, factories)

    async def run() -> None:
        async with (
            resources.history() as history,
            resources.research(history) as direct,
        ):
            assert direct._itad is not None and direct._observation is observer
            request = direct._itad.acquire(
                igdb_id=1942,
                steam_app_id=fixture.app_id,
                title=fixture.title,
                revision=1,
            )
            if case == "complete":
                result = await request
                assert result.coverage == "complete"
            else:
                with pytest.raises(ItadSourceError, match="itad_unavailable"):
                    await request

    asyncio.run(run())
    rows = [json.loads(line) for line in receipts]
    assert [row["sequence"] for row in rows] == list(range(1, 9))
    assert rows[0]["event"] == "startup"
    assert rows[-1]["event"] == "itad_projection"
    assert rows[-1]["offer_count"] == (2 if case == "complete" else 0)
    assert rows[-1]["omissions"] == (
        [{"shop_id": shop, "reason": "windows_unconfirmed"} for shop in (61, 35)]
        if case == "excluded"
        else []
    )
    assert len(fixture.requests) == 3
    assert not any(row.get("category") == "openai.responses" for row in rows)
    assert probe.events.count("close:model") == 1
    assert resources._direct is None and resources._history is None


@pytest.mark.parametrize(
    "count,omissions",
    [
        (-1, ()),
        (3, ()),
        (True, ()),
        (0, []),
        (2, (ItadOmission(shop_id=61, reason="expired"),)),
        (0, (ItadOmission.model_construct(shop_id=61, reason=SENTINEL),)),
        (0, (ItadOmission.model_construct(shop_id=99, reason="expired"),)),
        (0, (object(),)),
    ],
)
def test_projection_receipt_refuses_unbounded_or_untrusted_fields(
    count: Any, omissions: Any
) -> None:
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    with pytest.raises(ValueError, match="Invalid ITAD projection observation"):
        observer.itad_projection(count, cast(tuple[ItadOmission, ...], omissions))
    assert not receipts
