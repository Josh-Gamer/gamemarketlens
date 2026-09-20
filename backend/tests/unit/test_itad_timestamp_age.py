"""Old supplier timestamps are disclosed, not mistaken for an expiry."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.igdb_itad_price_report import (
    itad_run_data,
    itad_save_request,
)
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.sources.itad_prices import ItadSourceError
from tools.verification.itad_fixtures import ItadFixture

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_itad_prices import acquire
    from test_itad_report import selected, service
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_itad_prices import acquire
    from tests.unit.test_itad_report import selected, service


@pytest.mark.parametrize("age_days", [7, 8, 365])
def test_supplier_age_preserves_quotes_and_canonical_publication(age_days: int) -> None:
    from datetime import timedelta

    from tools.verification.itad_fixtures import NOW

    fixture, model = ItadFixture(), SyntheticModel()
    timestamp = (NOW - timedelta(days=age_days)).isoformat()
    for deal in fixture.prices[0]["deals"]:
        deal["timestamp"] = timestamp
    receipts: list[str] = []
    snapshot = acquire(
        fixture, on_projection=BffResearchObservation(receipts.append).itad_projection
    )
    assert len(snapshot.offers) == 2 and not snapshot.omissions
    assert json.loads(receipts[0])["offer_count"] == 2
    result = asyncio.run(service(fixture, model).run(selected()))
    data, descriptor = itad_run_data(selected(), result)
    saved = prepare_automatic_report_publication(
        itad_save_request(data, descriptor, AutomaticReportHistoryLineageRequest())
    )
    assert model.calls == ["extraction", "selection"]
    assert timestamp.encode() in saved.report_markdown_bytes
    assert b"89.123456789012" in saved.report_json_bytes
    assert saved.report_markdown_bytes.count(
        b"quote freshness is not independently verified"
    ) == (2 if age_days > 7 else 0)


def test_old_timestamp_does_not_override_actual_expiry() -> None:
    fixture = ItadFixture()
    for deal in fixture.prices[0]["deals"]:
        deal["timestamp"] = "2026-09-01T00:00:00Z"
        deal["expiry"] = "2026-09-18T00:00:00Z"
    receipts: list[str] = []
    with pytest.raises(ItadSourceError, match="itad_unavailable"):
        acquire(
            fixture,
            on_projection=BffResearchObservation(receipts.append).itad_projection,
        )
    assert json.loads(receipts[0])["omissions"] == [
        {"shop_id": shop, "reason": "expired"} for shop in (61, 35)
    ]
