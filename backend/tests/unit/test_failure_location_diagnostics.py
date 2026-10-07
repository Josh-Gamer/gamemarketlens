"""Failure locations stay useful without exposing provider or database content."""

from __future__ import annotations

import json
import time
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openai import APIStatusError
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError, TimeoutError

from game_market_intel.api.request_diagnostics import (
    RequestDiagnostics,
    diagnostic_capacity_read,
    diagnostic_provider_response,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.sources.database_failure_diagnostics import (
    database_failure_label,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_provider import OWNER, invoke
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_provider import OWNER, invoke

PRIVATE = "PRIVATE_ERROR_BODY_SQL_COOKIE"


@pytest.mark.parametrize("location", ["create", "retrieve"])
@pytest.mark.parametrize("code", ["server_error", PRIVATE, {"secret": PRIVATE}, None])
def test_provider_http_failure_identifies_location_without_replay_or_disclosure(
    monkeypatch: pytest.MonkeyPatch, location: str, code: object
) -> None:
    model = SyntheticModel()
    create = model.create
    calls: list[str] = []
    receipts: list[str] = []

    def failure() -> None:
        raise APIStatusError(
            PRIVATE,
            response=httpx.Response(
                500,
                request=httpx.Request(
                    "POST" if location == "create" else "GET",
                    "https://api.openai.com/v1/responses",
                ),
                headers={"x-request-id": "req_synthetic"},
            ),
            body={"code": code, "type": "server_error", "message": PRIVATE},
        )

    def start(**request: Any) -> dict[str, Any]:
        calls.append("create")
        if location == "create":
            failure()
        raw = create(**request)
        raw.update(status="queued", usage=None, store=True)
        return raw

    def retrieve(response_id: str) -> None:
        assert response_id == "resp_synthetic"
        calls.append("retrieve")
        failure()

    monkeypatch.setattr(model, "create", start)
    monkeypatch.setattr(model, "retrieve", retrieve, raising=False)
    monkeypatch.setattr(time, "sleep", lambda _: None)
    operation = model.costs.reserve(OWNER, "synthetic-model")
    bounded = CostBoundOpenAIClient(
        model, model.costs, operation, on_response=diagnostic_provider_response
    )
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)

    @app.post("/api/v1/research-reports/synthetic")
    def run() -> dict[str, bool]:
        with pytest.raises(ResearchCostUncertain):
            invoke(bounded)
        return {"failed": True}

    with TestClient(app) as client:
        assert client.post("/api/v1/research-reports/synthetic").json() == {
            "failed": True
        }
    rows = [
        json.loads(line)
        for line in receipts
        if json.loads(line)["event"] == "openai_response"
    ]
    row = rows[-1]
    assert row["provider_operation"] == location
    assert row["provider_poll_count"] == (1 if location == "retrieve" else 0)
    assert row["provider_http_status"] == 500
    assert row["provider_error_code"] == (
        code if code is None or code == "server_error" else "unclassified"
    )
    assert row["provider_error_type"] == "server_error"
    assert row["response_id"] == ("resp_synthetic" if location == "retrieve" else None)
    assert calls == (["create", "retrieve"] if location == "retrieve" else ["create"])
    model.costs.close(operation)
    assert model.costs.spent == 0
    assert model.costs.held == operation.policy.reserve("extraction")
    assert PRIVATE not in "\n".join(receipts)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (TimeoutError(PRIVATE), "connection_pool_timeout"),
        (
            OperationalError(PRIVATE, None, Exception(PRIVATE)),
            "operational_unclassified",
        ),
        (InterfaceError(PRIVATE, None, Exception(PRIVATE)), "driver_interface"),
        (
            DBAPIError(PRIVATE, None, Exception(PRIVATE), connection_invalidated=True),
            "connection_invalidated",
        ),
    ],
)
def test_connection_failure_classification_without_sqlstate(
    error: Exception, expected: str
) -> None:
    wrapper = RuntimeError(PRIVATE)
    wrapper.__cause__ = error
    assert database_failure_label(wrapper) == expected


@pytest.mark.parametrize("fail", [False, True])
@pytest.mark.parametrize("sink_fails", [False, True])
def test_capacity_read_preserves_result_and_exception_when_diagnostics_fail(
    fail: bool, sink_fails: bool
) -> None:
    receipts: list[str] = []
    error = TimeoutError(PRIVATE)

    def sink(line: str) -> None:
        receipts.append(line)
        if sink_fails:
            raise RuntimeError(PRIVATE)

    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=sink)

    @app.get("/api/v1/research-reports/synthetic")
    def read() -> dict[str, bool]:
        try:
            with diagnostic_capacity_read():
                if fail:
                    raise error
        except TimeoutError as caught:
            assert caught is error
            return {"available": False}
        return {"available": True}

    with TestClient(app) as client:
        assert client.get("/api/v1/research-reports/synthetic").json() == {
            "available": not fail
        }
    rows = [
        json.loads(line)
        for line in receipts
        if json.loads(line)["event"] == "report_capacity_read"
    ]
    assert [row["outcome"] for row in rows] == [
        "started",
        "failed" if fail else "available",
    ]
    assert rows[-1]["reason"] == ("connection_pool_timeout" if fail else None)
    assert rows[-1]["capacity_elapsed_ms"] >= 0
    assert PRIVATE not in "\n".join(receipts)
