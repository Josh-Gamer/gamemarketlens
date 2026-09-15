"""R3 installed-SDK request and receipt checks over an exclusive HTTP mock."""

from __future__ import annotations

import json
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
from openai import OpenAI, __version__

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.controlled_research import r3_cost_policy
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAISelectedIgdbProfileFactExtractionContent as Schema,
)
from tools.verification.offline_isolation import build_offline_child_environment


def verify() -> dict[str, Any]:
    from tests.unit.test_research_cost_luna import OWNER, invoke_luna, luna_model

    assert __version__ == "2.54.0"
    model = luna_model()
    policy = r3_cost_policy()
    model.costs.policy = policy
    receipts: list[str] = []
    observed: list[dict[str, Any]] = []
    observation = BffResearchObservation(receipts.append)

    def transport(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert len(request.content) <= 262144
        body = json.loads(request.content)
        observed.append(body)
        stage = "extraction" if body["max_output_tokens"] == 4096 else "synthesis"
        policy.check_request(stage, body)
        assert body["reasoning"] == {"effort": "medium", "mode": "standard"}
        assert body["service_tier"] == "default"
        assert body["text"]["format"]["strict"] is True
        assert body["store"] is body["stream"] is body["background"] is False
        assert body["truncation"] == "disabled"
        assert body["tools"] == [] and body["tool_choice"] == "none"
        return httpx.Response(200, json=model.create(**body))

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
            stack.enter_context(
                patch(target, side_effect=AssertionError("R3 no-socket guard"))
            )
        try:
            socket.getaddrinfo("synthetic.invalid", 443)
        except AssertionError as error:
            assert str(error) == "R3 no-socket guard"
        else:
            raise AssertionError("No-socket guard did not engage")
        sdk = stack.enter_context(
            OpenAI(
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
                    event_hooks={"request": [observation.model_request]},
                ),
            )
        )
        for _ in range(2):
            operation = model.costs.reserve(OWNER, policy.model)
            bounded = CostBoundOpenAIClient(
                cast(Any, sdk),
                model.costs,
                operation,
                on_settlement=observation.settled,
            )
            try:
                assert invoke_luna(bounded) is not None
                assert invoke_luna(bounded, "synthesis") is not None
            finally:
                model.costs.close(operation)
        assert len(observed) == 4
        assert [body["max_output_tokens"] for body in observed] == [
            4096,
            6144,
            4096,
            6144,
        ]
        operation = model.costs.reserve(OWNER, policy.model)
        bounded = CostBoundOpenAIClient(cast(Any, sdk), model.costs, operation)
        try:
            try:
                bounded.parse(
                    model=policy.model,
                    instructions="x" * 262144,
                    input="synthetic",
                    text_format=Schema,
                    store=False,
                )
            except ResearchCostUnavailable:
                pass
            else:
                raise AssertionError("Oversized complete request was admitted")
            assert len(observed) == 4
        finally:
            model.costs.close(operation)
    rows = [json.loads(row) for row in receipts]
    assert len(rows) == 8
    assert [row["event"] for row in rows] == ["http_attempt", "settled"] * 4
    assert all(
        row["spent_usd_nano"] == 43700
        and row["cache_write_tokens"] == 30
        and row["reasoning_tokens"] == 12
        for row in rows
        if row["event"] == "settled"
    )
    assert model.costs.spent == 174800 and model.costs.held == 0
    assert "CANARY" not in "\n".join(receipts)
    return {
        "sdk": __version__,
        "http_mock_attempts": len(observed),
        "stage_output_caps": [4096, 6144],
        "request_bytes": [
            row["request_bytes"] for row in rows if row["event"] == "http_attempt"
        ],
        "synthetic_spent_usd_nano": model.costs.spent,
        "real_source_calls": 0,
        "real_model_calls": 0,
        "oversized_request_blocked_before_dispatch": True,
    }


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        print(json.dumps(verify(), sort_keys=True))
    else:
        assert sys.argv[1:] == []
        result = subprocess.run(
            [sys.executable, "-m", "tools.verification.r3_sdk", "--child"],
            env=build_offline_child_environment(Path(__file__).resolve().parents[2]),
            check=False,
            encoding="utf-8",
        )
        raise SystemExit(result.returncode)
