"""Finite quote exclusions survive unavailable results without retaining quotes."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.sources.itad_prices import ItadSourceError
from game_market_intel.sources.itad_projection import ItadOmission
from tools.verification.itad_fixtures import ITAD_ID, KEY, SENTINEL, ItadFixture

if TYPE_CHECKING:
    from test_itad_prices import acquire
else:
    from tests.unit.test_itad_prices import acquire


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("voucher", "ITAD_ONLY_COUPON", "voucher_condition"),
        ("platforms", [], "windows_unconfirmed"),
        ("timestamp", "2026-09-19T06:06:00Z", "future_timestamp"),
        ("expiry", "2026-09-19T06:00:00Z", "expired"),
        ("expiry", "2026-09-01T00:00:00Z", "expired"),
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
