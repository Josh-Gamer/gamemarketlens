"""Actual installed SDK attempt counts over a synthetic, no-socket transport."""

from __future__ import annotations

import json
import os
from typing import Any, cast
from uuid import UUID

import httpx
from openai import OpenAI

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission


def verify_sdk_io(admission: ResearchCostAdmission, owner: UUID) -> int:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_provider import invoke

    assert not any(
        name in os.environ for name in ("OPENAI_CUSTOM_HEADERS", "OPENAI_LOG")
    )
    attempts = 0
    for fault in ("success", "timeout", "http_error"):
        model = SyntheticModel()

        def transport(request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            assert request.url.host == "synthetic-model.example.invalid"
            body = json.loads(request.content)
            model.costs.policy.check_request("extraction", body)
            if fault == "timeout":
                raise httpx.ReadTimeout("Synthetic timeout.", request=request)
            if fault == "http_error":
                return httpx.Response(503, json={"error": {"message": "Synthetic"}})
            return httpx.Response(200, json=model.create(**body))

        with OpenAI(
            api_key="synthetic-task-only",
            admin_api_key="",
            organization="",
            project="",
            webhook_secret="",
            base_url="https://synthetic-model.example.invalid/v1",
            max_retries=0,
            timeout=1,
            http_client=httpx.Client(
                transport=httpx.MockTransport(transport),
                follow_redirects=False,
                trust_env=False,
            ),
        ) as sdk:
            # This trusted test seam connects synthetic policy to the real SDK.
            # Its sole transport is the no-socket mock above. Production's raw
            # SDK client still rejects synthetic policy before dispatch.
            class SyntheticSdk:
                responses = sdk.responses

            operation = admission.reserve(owner, "synthetic-model")
            bounded = CostBoundOpenAIClient(
                cast(Any, SyntheticSdk()), admission, operation
            )
            before = attempts
            try:
                try:
                    invoke(bounded)
                except ResearchCostUncertain:
                    assert fault != "success"
                else:
                    assert fault == "success"
                assert attempts == before + 1
            finally:
                admission.close(operation)
    return attempts
