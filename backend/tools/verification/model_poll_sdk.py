"""Installed SDK polling with production observations; exclusive mock, no sockets."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import patch

import httpx
from openai import OpenAI

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import (
    CostBoundOpenAIClient,
    ProviderResponseMetadata,
)
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
    build_offline_child_environment,
)

if TYPE_CHECKING:
    from test_model_execution_transport import Recorder
    from test_research_cost_luna import OWNER, invoke_luna, luna_model
else:
    from tests.unit.test_model_execution_transport import Recorder
    from tests.unit.test_research_cost_luna import OWNER, invoke_luna, luna_model


def verify_case(fault: str) -> None:
    model = luna_model()
    recorder = Recorder("none")
    operation = replace(model.costs.reserve(OWNER, LUNA_MODEL), execution=recorder)
    _, stages = model.costs.operations[operation.operation_id]
    model.costs.operations[operation.operation_id] = operation, stages
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    methods: list[str] = []
    completed: dict[str, Any] = {}
    polls = 0
    observations: list[ProviderResponseMetadata] = []

    def transport(request: httpx.Request) -> httpx.Response:
        nonlocal completed, polls
        methods.append(request.method)
        assert request.url.host == "api.openai.com"
        if request.method == "POST":
            assert request.url.path == "/v1/responses"
            body = json.loads(request.content)
            assert body["background"] is True
            assert len(recorder.bindings) == 1
            completed = model.create(**body)
            completed["metadata"] = body["metadata"]
            return httpx.Response(
                200,
                headers={"x-request-id": "req_mock_create"},
                json=completed | {"status": "queued", "output": [], "usage": None},
            )
        assert request.method == "GET"
        assert request.url.path == "/v1/responses/" + completed["id"]
        assert request.content == b""
        polls += 1
        if fault == "poll_timeout" or (fault == "late_poll_timeout" and polls == 2):
            raise httpx.ReadTimeout("synthetic only", request=request)
        if fault == "poll_http_error":
            return httpx.Response(
                503,
                headers={"x-request-id": "req_mock_failure"},
                json={"error": {"message": "synthetic only"}},
            )
        return httpx.Response(
            200,
            headers={"x-request-id": f"req_mock_poll_{polls}"},
            json=completed
            if polls == 2
            else completed | {"status": "in_progress", "output": [], "usage": None},
        )

    with OpenAI(
        api_key="CANARY-synthetic-only",
        admin_api_key="",
        organization="",
        project="",
        webhook_secret="",
        base_url="https://api.openai.com/v1",
        max_retries=0,
        timeout=1,
        http_client=httpx.Client(
            transport=httpx.MockTransport(transport),
            follow_redirects=False,
            trust_env=False,
            event_hooks={"request": [observer.model_request]},
        ),
    ) as sdk:
        client = CostBoundOpenAIClient(
            cast(Any, sdk), model.costs, operation, on_response=observations.append
        )
        if fault == "none":
            assert invoke_luna(client) is not None
        else:
            try:
                invoke_luna(client)
            except ResearchCostUncertain:
                pass
            else:
                raise AssertionError("Failed poll was silently accepted")
    model.costs.close(operation)
    two_polls = fault in {"none", "late_poll_timeout"}
    assert methods == (["POST", "GET", "GET"] if two_polls else ["POST", "GET"])
    assert len(model.requests) == 1
    assert model.costs.spent == (19_850 if fault == "none" else 0)
    assert model.costs.held == (
        0 if fault == "none" else operation.policy.reserve("extraction")
    )
    assert [item.status for item in recorder.observations] == (
        ["queued", "in_progress", "completed"]
        if fault == "none"
        else ["queued", "in_progress"]
        if two_polls
        else ["queued"]
    )
    assert observations[0].provider_request_id == "req_mock_create"
    assert observations[0].http_status == 200
    final = observations[-1]
    assert final.transport_operation == "retrieve"
    if fault == "none":
        assert [item.provider_request_id for item in observations] == [
            "req_mock_create",
            "req_mock_poll_1",
            "req_mock_poll_2",
        ]
        assert all(item.http_status == 200 for item in observations)
    elif fault == "poll_http_error":
        assert final.provider_request_id == "req_mock_failure"
        assert final.http_status == 503 and final.transport_outcome == "http_error"
    else:
        assert final.provider_request_id is None and final.http_status is None
        assert final.transport_outcome == "timeout"
        if two_polls:
            assert observations[-2].provider_request_id == "req_mock_poll_1"
    rows = [json.loads(item) for item in receipts]
    assert [row["event"] for row in rows] == (
        ["http_attempt", "http_poll", "http_poll"]
        if two_polls
        else ["http_attempt", "http_poll"]
    )
    assert all(row["category"] == "openai.responses" for row in rows)
    assert "CANARY" not in "\n".join(receipts)
    assert str(operation.operation_id) not in "\n".join(receipts)
    assert completed["id"] not in "\n".join(receipts)


def verify() -> dict[str, object]:
    assert_canonical_offline_child_environment(
        os.environ, Path(__file__).resolve().parents[2]
    )
    with ExitStack() as stack:
        for target in (
            "socket.socket.connect",
            "socket.socket.connect_ex",
            "socket.socket.sendto",
            "socket.create_connection",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyname_ex",
            "socket.getnameinfo",
        ):
            stack.enter_context(patch(target, side_effect=AssertionError("No sockets")))
        try:
            socket.getaddrinfo("synthetic.invalid", 443)
        except AssertionError:
            pass
        else:
            raise AssertionError("Socket guard absent")
        stack.enter_context(
            patch("game_market_intel.research_reports.cost_provider.time.sleep")
        )
        for fault in ("none", "poll_timeout", "late_poll_timeout", "poll_http_error"):
            verify_case(fault)
    return {
        "cases": 4,
        "one_post_per_case": True,
        "terminal_settlement": True,
        "failed_poll_retains_hold": True,
        "real_source_calls": 0,
        "real_model_calls": 0,
        "socket_guard": True,
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        print(json.dumps(verify(), sort_keys=True))
    else:
        assert sys.argv[1:] == []
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                "-m",
                "tools.verification.model_poll_sdk",
                "--child",
            ],
            env=build_offline_child_environment(Path(__file__).resolve().parents[2]),
            timeout=60,
            check=False,
            encoding="utf-8",
        )
        raise SystemExit(result.returncode)
