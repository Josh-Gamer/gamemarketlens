"""Offline provider-state correlation survives invalid results and sink failures."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import Response

from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    diagnostic_provider_response,
)
from game_market_intel.research_reports import cost_provider
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_luna import invoke_luna, luna_model
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_luna import invoke_luna, luna_model
    from tests.unit.test_research_cost_provider import OWNER, invoke

PRIVATE = "PRIVATE_REPLY_SOURCE_COOKIE"
REFERENCE = "11111111-1111-4111-8111-111111111111"


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/research-reports/available-sources",
        "/api/v1/reports/report-123456789abc/translation",
    ],
)
def test_failed_result_has_storage_reference_without_content(
    monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    model = SyntheticModel()
    create = model.create

    def invalid(**request: Any) -> dict[str, Any]:
        raw = create(**request)
        raw["store"] = True
        raw["output"][0]["content"][0]["text"] = PRIVATE
        return raw

    monkeypatch.setattr(model, "create", invalid)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    bounded = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=diagnostic_provider_response
    )
    rows: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=rows.append)

    @app.post(path)
    def run() -> Response:
        with pytest.raises(ResearchCostUncertain):
            invoke(bounded)
        return Response(status_code=503)

    with TestClient(app) as client:
        response = client.post(
            path, headers={"X-GML-Request-ID": REFERENCE, "Cookie": PRIVATE}
        )
    assert response.status_code == 503
    assert PRIVATE not in "".join(rows) + response.text
    diagnostic = next(
        json.loads(row) for row in rows if json.loads(row)["event"] == "openai_response"
    )
    assert diagnostic["request_id"] == REFERENCE
    assert diagnostic["response_id"] == "resp_synthetic"
    assert diagnostic["model_stage"] == "extraction"
    assert diagnostic["storage_requested"] is diagnostic["storage_observed"] is True
    assert model.costs.spent == 440 and len(model.requests) == 1


@pytest.mark.parametrize(
    "response_id,stored,expected",
    [(PRIVATE, "true", None), ("resp_" + "a" * 161, 1, None), (None, False, False)],
)
def test_untrusted_metadata_never_stringified(
    monkeypatch: pytest.MonkeyPatch,
    response_id: object,
    stored: object,
    expected: bool | None,
) -> None:
    model = SyntheticModel()
    create = model.create
    rows: list[ProviderResponseMetadata] = []

    def reply(**request: Any) -> dict[str, Any]:
        raw = create(**request)
        raw.update(id=response_id, store=stored, usage=None)
        return raw

    monkeypatch.setattr(model, "create", reply)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=rows.append
    )
    with pytest.raises(ResearchCostUncertain):
        invoke(client)
    assert rows == [ProviderResponseMetadata("extraction", None, None, True, expected)]
    assert len(model.requests) == 1 and model.costs.spent == 0


def test_sink_failure_cannot_lose_settlement_or_replay() -> None:
    model = SyntheticModel()

    def broken(row: ProviderResponseMetadata) -> None:
        raise RuntimeError(PRIVATE)

    operation = model.costs.reserve(OWNER, "synthetic-model")
    bounded = CostBoundOpenAIClient(model, model.costs, operation, on_response=broken)
    assert invoke(bounded) is not None
    assert model.costs.spent == 440 and len(model.requests) == 1


def test_raw_wire_header_correlates_without_constructing_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = luna_model()
    rows: list[ProviderResponseMetadata] = []

    def create(**request: Any) -> SimpleNamespace:
        raw = model.create(**request)
        raw["store"] = True
        return SimpleNamespace(
            http_response=SimpleNamespace(
                headers={"x-request-id": "req_synthetic"},
                json=lambda: raw,
            )
        )

    class Wire:
        max_retries = 0
        base_url = "https://api.openai.com/v1/"
        _client = SimpleNamespace(follow_redirects=False)
        responses = SimpleNamespace(
            create=create, with_raw_response=SimpleNamespace(create=create)
        )

    monkeypatch.setattr(cost_provider, "SyncAPIClient", Wire)
    operation = model.costs.reserve(OWNER, model.costs.policy.model)
    bounded = CostBoundOpenAIClient(
        cast(Any, Wire()), model.costs, operation, on_response=rows.append
    )
    assert invoke_luna(bounded) is not None
    assert rows == [
        ProviderResponseMetadata(
            "extraction", "resp_synthetic", "req_synthetic", True, True
        )
    ]
    assert model.costs.spent == 19_850 and len(model.requests) == 1
