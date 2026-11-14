"""Offline provider-state correlation survives invalid results and sink failures."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openai import APIStatusError, APITimeoutError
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


def assert_direct_transport_timing(row: ProviderResponseMetadata) -> None:
    """Locally generated boundaries, independent of untrusted response fields."""
    assert row.invoked_at is not None
    assert row.transport_started_at == row.invoked_at
    assert row.transport_finished_at is not None
    assert row.response_received_at == row.transport_finished_at
    assert datetime.fromisoformat(row.invoked_at).tzinfo == UTC
    assert datetime.fromisoformat(row.transport_finished_at).tzinfo == UTC
    assert datetime.fromisoformat(row.transport_finished_at) >= datetime.fromisoformat(
        row.invoked_at
    )
    assert row.transport_elapsed_ms is not None
    assert row.transport_total_ms == row.transport_elapsed_ms
    assert row.response_received_elapsed_ms == row.transport_elapsed_ms
    assert row.elapsed_ms is not None
    assert 0 <= row.transport_elapsed_ms <= row.elapsed_ms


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
    assert diagnostic["cost_operation_id"] == str(operation.operation_id)
    assert diagnostic["model"] == operation.policy.model
    assert diagnostic["policy_version"] == operation.policy.version
    assert datetime.fromisoformat(diagnostic["started_at"]).tzinfo == UTC
    assert 0 <= diagnostic["provider_elapsed_ms"] <= diagnostic["elapsed_ms"]
    assert diagnostic["transport_outcome"] == "response"
    assert diagnostic["provider_http_status"] is None
    assert model.costs.spent == 440 and len(model.requests) == 1


@pytest.mark.parametrize(
    "response_id,stored,expected",
    [(PRIVATE, "true", None), ("resp_" + "a" * 161, 1, None), (None, False, False)],
)
@pytest.mark.parametrize("remote_status", ["completed", PRIVATE, None, {}, []])
def test_untrusted_metadata_never_stringified(
    monkeypatch: pytest.MonkeyPatch,
    response_id: object,
    stored: object,
    expected: bool | None,
    remote_status: object,
) -> None:
    model = SyntheticModel()
    create = model.create
    rows: list[ProviderResponseMetadata] = []

    def reply(**request: Any) -> dict[str, Any]:
        raw = create(**request)
        raw.update(id=response_id, store=stored, usage=None, status=remote_status)
        return raw

    monkeypatch.setattr(model, "create", reply)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    client = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=rows.append
    )
    with pytest.raises(ResearchCostUncertain):
        invoke(client)
    assert len(rows) == 1
    assert rows[0].started_at is not None and rows[0].elapsed_ms is not None
    assert datetime.fromisoformat(rows[0].started_at).tzinfo == UTC
    assert rows[0].elapsed_ms >= 0
    assert_direct_transport_timing(rows[0])
    assert rows[0] == replace(
        ProviderResponseMetadata("extraction", None, None, True, expected),
        remote_status="completed" if remote_status == "completed" else None,
        transport_outcome=(
            "unknown" if isinstance(remote_status, (dict, list)) else "response"
        ),
        client_request_id=f"gml.{operation.operation_id}.extraction",
        request_sha256=model.requests[0]["metadata"]["gml_request_sha256"],
        cost_operation_id=str(operation.operation_id),
        model=operation.policy.model,
        policy_version=operation.policy.version,
        started_at=rows[0].started_at,
        elapsed_ms=rows[0].elapsed_ms,
        invoked_at=rows[0].invoked_at,
        transport_started_at=rows[0].transport_started_at,
        transport_finished_at=rows[0].transport_finished_at,
        transport_elapsed_ms=rows[0].transport_elapsed_ms,
        transport_total_ms=rows[0].transport_total_ms,
        response_received_at=rows[0].response_received_at,
        response_received_elapsed_ms=rows[0].response_received_elapsed_ms,
    )
    assert len(model.requests) == 1 and model.costs.spent == 0
    assert (
        model.costs.operations[operation.operation_id][1]["extraction"] == "dispatched"
    )
    assert PRIVATE not in repr(rows)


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
                status_code=200,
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
    assert len(rows) == 1
    assert_direct_transport_timing(rows[0])
    assert rows[0] == replace(
        ProviderResponseMetadata(
            "extraction", "resp_synthetic", "req_synthetic", True, True
        ),
        http_status=200,
        remote_status="completed",
        client_request_id=f"gml.{operation.operation_id}.extraction",
        request_sha256=model.requests[0]["metadata"]["gml_request_sha256"],
        cost_operation_id=str(operation.operation_id),
        model=operation.policy.model,
        policy_version=operation.policy.version,
        started_at=rows[0].started_at,
        elapsed_ms=rows[0].elapsed_ms,
        invoked_at=rows[0].invoked_at,
        transport_started_at=rows[0].transport_started_at,
        transport_finished_at=rows[0].transport_finished_at,
        transport_elapsed_ms=rows[0].transport_elapsed_ms,
        transport_total_ms=rows[0].transport_total_ms,
        response_received_at=rows[0].response_received_at,
        response_received_elapsed_ms=rows[0].response_received_elapsed_ms,
    )
    assert model.costs.spent == 19_850 and len(model.requests) == 1


@pytest.mark.parametrize(
    "fault", ["timeout", "http_error", "bad_request_id", "unknown"]
)
@pytest.mark.parametrize("sink_fails", [False, True])
def test_transport_failure_keeps_unknown_cost_without_replay(
    monkeypatch: pytest.MonkeyPatch, fault: str, sink_fails: bool
) -> None:
    model = SyntheticModel()
    rows: list[ProviderResponseMetadata] = []
    attempts = 0
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")

    def fail(**kwargs: Any) -> None:
        nonlocal attempts
        attempts += 1
        assert kwargs["store"] is True
        if fault == "timeout":
            raise APITimeoutError(request)
        if fault in {"http_error", "bad_request_id"}:
            raise APIStatusError(
                PRIVATE,
                response=httpx.Response(
                    503,
                    request=request,
                    headers={
                        "x-request-id": PRIVATE
                        if fault == "bad_request_id"
                        else "req_synthetic"
                    },
                ),
                body={"error": PRIVATE},
            )
        raise RuntimeError(PRIVATE)

    def sink(metadata: ProviderResponseMetadata) -> None:
        rows.append(metadata)
        if sink_fails:
            raise RuntimeError(PRIVATE)

    monkeypatch.setattr(model, "create", fail)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    held = model.costs.held
    bounded = CostBoundOpenAIClient(model, model.costs, operation, on_response=sink)
    with pytest.raises(ResearchCostUncertain):
        invoke(bounded)
    assert attempts == 1 and isinstance(bounded.failure, ResearchCostUncertain)
    assert len(rows) == 1 and PRIVATE not in repr(rows)
    row = rows[0]
    assert row.cost_operation_id == str(operation.operation_id)
    assert row.transport_outcome == (
        "http_error" if fault == "bad_request_id" else fault
    )
    assert row.response_id is None and row.storage_observed is None
    assert row.storage_requested is True
    assert row.provider_request_id == (
        "req_synthetic" if fault == "http_error" else None
    )
    assert row.http_status == (
        503 if fault in {"http_error", "bad_request_id"} else None
    )
    assert row.model == operation.policy.model
    assert row.policy_version == operation.policy.version
    assert (
        row.started_at is not None
        and datetime.fromisoformat(row.started_at).tzinfo == UTC
    )
    assert row.elapsed_ms is not None and row.elapsed_ms >= 0
    assert (
        model.costs.operations[operation.operation_id][1]["extraction"] == "dispatched"
    )
    assert model.costs.held == held and model.costs.spent == 0
