"""Optional ITAD failures retain one canonical IGDB report, never a retry."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.api.igdb_game_profile_report import (
    selected_igdb_research_report_run_data,
)
from game_market_intel.api.report_history import automatic_report_history_save_request
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.available_itad_report import run_available_itad
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
)
from game_market_intel.services.selected_igdb_itad_report import SelectedIgdbItadResult
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportResult,
)
from game_market_intel.sources.itad_prices import ItadSourceError
from tools.verification.itad_fixtures import ItadFixture

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_itad_report import selected, service
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_itad_report import selected, service


@pytest.mark.parametrize("failure", ["empty", "expired", "timeout", "rate", "upstream"])
def test_optional_prices_publish_one_persistently_disclosed_report(
    failure: str,
) -> None:
    fixture, model = ItadFixture(), SyntheticModel()
    if failure == "empty":
        fixture.prices[0]["deals"] = []
    elif failure == "expired":
        for deal in fixture.prices[0]["deals"]:
            deal["expiry"] = "2026-09-01T00:00:00Z"
    handle = fixture.handle

    def response(request: httpx.Request) -> httpx.Response:
        result = handle(request)
        if request.url.path == "/games/prices/v3":
            if failure == "timeout":
                raise httpx.ReadTimeout("synthetic")
            if failure in ("rate", "upstream"):
                return httpx.Response(429 if failure == "rate" else 503)
        return result

    fixture.handle = response  # type: ignore[method-assign]
    requests: list[dict[str, Any]] = []
    parse = model.parse

    def model_request(**kwargs: Any) -> Any:
        requests.append(kwargs)
        return parse(**kwargs)

    model.parse = model_request  # type: ignore[method-assign]
    result, message = asyncio.run(
        run_available_itad(service(fixture, model), selected())
    )
    assert isinstance(result, SelectedIgdbResearchReportResult)
    assert message is not None and message.startswith("Partial report:")
    assert len(fixture.queries) == 1 and len(fixture.requests) == 3
    assert model.calls == ["extraction", "selection"]
    assert all(message not in r["input"] + r["instructions"] for r in requests)
    data = selected_igdb_research_report_run_data(selected(), result)
    prepared = prepare_automatic_report_publication(
        automatic_report_history_save_request(
            data, build_igdb_game_profile_descriptor(selected())
        )
    )
    assert message.encode() in prepared.report_json_bytes
    assert message.encode() in prepared.report_markdown_bytes
    assert len(result.report_result.report.source_records) == 1
    assert b"price_evidence" not in prepared.report_json_bytes


def test_available_complete_prices_keep_strict_itad_family() -> None:
    fixture, model = ItadFixture(), SyntheticModel()
    result, message = asyncio.run(
        run_available_itad(service(fixture, model), selected())
    )
    assert isinstance(result, SelectedIgdbItadResult) and message is None
    assert len(result.snapshot.offers) == 2
    assert len(fixture.queries) == 1 and len(fixture.requests) == 3
    assert model.calls == ["extraction", "selection"]


@pytest.mark.parametrize("failure", ["identity", "invalid", "permission"])
def test_integrity_or_permission_failure_is_not_partial(failure: str) -> None:
    fixture, model = ItadFixture(), SyntheticModel()
    if failure == "identity":
        fixture.info["appid"] = None
    elif failure == "invalid":
        del fixture.prices[0]["deals"][0]["price"]["amountInt"]
    handle = fixture.handle

    def response(request: httpx.Request) -> httpx.Response:
        result = handle(request)
        if failure == "permission" and request.url.path == "/games/prices/v3":
            return httpx.Response(403)
        return result

    fixture.handle = response  # type: ignore[method-assign]
    with pytest.raises(ItadSourceError):
        asyncio.run(run_available_itad(service(fixture, model), selected()))
    assert not model.calls and len(fixture.queries) == 1
