"""Installed SDK 2.54.0, direct URL, HTTP mock only; no socket or paid call."""

from __future__ import annotations

import json
import os
import socket
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch
from uuid import UUID

import httpx
from openai import OpenAI
from openai.types.responses import Response

from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission
from tools.verification.offline_isolation import (
    assert_canonical_offline_child_environment,
)


def verify_luna_sdk(
    admission: ResearchCostAdmission,
    owner: UUID,
    additional_owners: tuple[UUID, ...] = (),
) -> dict[str, Any]:
    from tests.unit.test_research_cost_luna import invoke_luna, luna_model

    assert not any(
        name in os.environ for name in ("OPENAI_CUSTOM_HEADERS", "OPENAI_LOG")
    )
    attempts = 0
    gates: list[str] = []
    cases = (
        "success",
        "incomplete",
        "refusal",
        "invalid_json",
        "invalid_schema",
        "timeout",
        "http_error",
        "missing_write",
        "null_write",
        "bool_write",
        "float_write",
        "string_write",
        "extra_usage",
        "extra_details",
        "wrong_model",
        "wrong_tier",
    )
    owners = (owner, *additional_owners)
    for index, fault in enumerate(cases):
        model = luna_model()
        captured: list[dict[str, Any]] = []

        def transport(request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            assert str(request.url) == "https://api.openai.com/v1/responses"
            body = json.loads(request.content)
            stage = (
                "synthesis"
                if body["text"]["format"]["name"] == "ReportFactSelectionPlan"
                else "extraction"
            )
            model.costs.policy.check_request(stage, body)
            captured.append(body)
            if fault == "timeout":
                raise httpx.ReadTimeout("Synthetic only.", request=request)
            if fault == "http_error":
                return httpx.Response(503, json={"error": {"message": "Synthetic"}})
            raw = model.create(**body)
            if fault == "incomplete":
                raw["status"] = "incomplete"
                raw["incomplete_details"] = {"reason": "max_output_tokens"}
                raw["output"] = []
            elif fault == "refusal":
                raw["output"][0]["content"] = [
                    {"type": "refusal", "refusal": "Synthetic refusal"}
                ]
            elif fault in ("invalid_json", "invalid_schema"):
                raw["output"][0]["content"][0]["text"] = (
                    "{" if fault == "invalid_json" else "{}"
                )
            elif fault == "missing_write":
                del raw["usage"]["input_tokens_details"]["cache_write_tokens"]
            elif fault in ("null_write", "bool_write", "float_write", "string_write"):
                value = {
                    "null_write": None,
                    "bool_write": True,
                    "float_write": 30.0,
                    "string_write": "30",
                }[fault]
                raw["usage"]["input_tokens_details"]["cache_write_tokens"] = value
            elif fault == "extra_usage":
                raw["usage"]["new_billing"] = 0
            elif fault == "extra_details":
                raw["usage"]["input_tokens_details"]["new_billing"] = None
            elif fault == "wrong_model":
                raw["model"] = "gpt-5.6-luna-unknown"
            elif fault == "wrong_tier":
                raw["service_tier"] = "flex"
            return httpx.Response(200, json=raw)

        with OpenAI(
            api_key="synthetic-task-only",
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
            ),
        ) as sdk:
            operation = admission.reserve(owners[index % len(owners)], LUNA_MODEL)
            synthetic = ResearchCostPolicy.model_validate(
                operation.policy.model_dump() | {"synthetic": True}
            )
            try:
                CostBoundOpenAIClient(
                    cast(Any, sdk), admission, replace(operation, policy=synthetic)
                )
            except ResearchCostUnavailable:
                pass
            else:
                raise AssertionError("Synthetic policy reached a real SDK client.")
            bounded = CostBoundOpenAIClient(cast(Any, sdk), admission, operation)
            before = attempts
            try:
                try:
                    parsed = invoke_luna(bounded)
                except ResearchCostUncertain:
                    assert fault not in ("success", "refusal")
                else:
                    assert isinstance(parsed, Response)
                    if fault == "refusal":
                        assert getattr(parsed, "output_parsed") is None
                    else:
                        assert fault == "success", f"Unexpected success: {fault}"
                        assert getattr(parsed, "output_parsed") is not None
                        usage = parsed.usage
                        assert usage is not None
                        assert usage.input_tokens_details.cache_write_tokens == 30
                        assert usage.output_tokens_details.reasoning_tokens == 12
                        assert invoke_luna(bounded, "synthesis") is not None
                assert attempts - before == (2 if fault == "success" else 1)
                assert [item["max_output_tokens"] for item in captured] == (
                    [4096, 8192] if fault == "success" else [4096]
                )
            finally:
                admission.close(operation)
            gates.append(fault)
    result = {"http_mock_attempts": attempts, "cases": gates, "real_model_calls": 0}
    return result


def main() -> None:
    assert sys.argv[1:] == ["--child"]
    assert_canonical_offline_child_environment(
        os.environ, Path(__file__).resolve().parents[2]
    )
    from tests.unit.test_research_cost_luna import OWNER, luna_model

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
                patch(target, side_effect=AssertionError("SDK no-socket guard"))
            )
        try:
            socket.getaddrinfo("synthetic.invalid", 443)
        except AssertionError as error:
            assert str(error) == "SDK no-socket guard"
        else:
            raise AssertionError("SDK no-socket guard did not engage")
        result = verify_luna_sdk(luna_model().costs, OWNER)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
