"""The fixed study sends one synthetic request and recovers the same response."""

from __future__ import annotations

import json
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.quality_review_manifest import (
    CASES,
    RESERVE_NANO_USD,
)
from game_market_intel.research_reports.quality_study_packets import (
    ReviewRequest,
    prepare_review,
    read_decisions,
)
from game_market_intel.services.quality_study import OwnedQualityStudy
from game_market_intel.storage.postgresql.quality_study import StudyClaim

if TYPE_CHECKING:
    from test_research_cost_luna import luna_policy, luna_response
else:
    from tests.unit.test_research_cost_luna import luna_policy, luna_response


def study_policy() -> ResearchCostPolicy:
    return luna_policy(
        version="strategic-core-gpt6-v3",
        bound_method="responses-max-input-v1",
        input_ceiling=922_000,
        extraction_output=16_384,
        request_bytes=16_777_216,
    )


def completion(packet: ReviewRequest) -> dict[str, Any]:
    content = packet.case.purpose == "content_review"
    votes = []
    for unit_id, unit in packet.units.items():
        vote: dict[str, Any] = {"unit_id": unit_id, "action": "revise"}
        if content:
            vote["evidence_ids"] = unit["support"] + unit["contrary"]
        votes.append(vote)
    return {
        "edition_sha256": packet.case.edition_sha256,
        "decisions" if content else "verdicts": votes,
    }


def receipt(packet: ReviewRequest, answer: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "resp_studytest",
        "object": "response",
        "created_at": 1,
        "model": packet.wire["model"],
        "metadata": packet.wire["metadata"],
        "service_tier": "default",
        "status": "completed",
        "error": None,
        "tools": [],
        "tool_choice": "none",
        "parallel_tool_calls": False,
        "usage": luna_response()["usage"],
        "output": [
            {
                "id": "msg_fixture",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": json.dumps(answer),
                        "annotations": [],
                    }
                ],
            }
        ],
    }


@pytest.mark.parametrize("ordinal", range(1, 18))
def test_frozen_wire_and_single_vote_per_unit(ordinal: int) -> None:
    policy = study_policy()
    packet = prepare_review(ordinal, policy)
    assert packet.case == CASES[ordinal - 1]
    assert packet.wire["metadata"]["gml_request_sha256"] == packet.case.request_sha256
    assert policy.reserve("synthesis") == RESERVE_NANO_USD
    answer = completion(packet)
    status, votes = read_decisions(packet, receipt(packet, answer))
    assert status == "validated"
    assert {row["unit_id"] for row in votes} == packet.units.keys()
    key = "decisions" if ordinal > 15 else "verdicts"
    answer[key].append(answer[key][0])
    assert read_decisions(packet, receipt(packet, answer)) == ("decision_coverage", [])


@pytest.mark.parametrize("fault", ["edition", "reference", "incomplete"])
def test_rejected_votes_are_never_returned(fault: str) -> None:
    packet = prepare_review(17, study_policy())
    answer = completion(packet)
    if fault == "edition":
        answer["edition_sha256"] = "0" * 64
    elif fault == "reference":
        answer["decisions"][0]["evidence_ids"] = ["unrelated"]
    raw = receipt(packet, answer)
    if fault == "incomplete":
        raw["status"] = "incomplete"
    expected = {
        "edition": "edition_mismatch",
        "reference": "evidence_mismatch",
        "incomplete": "incomplete",
    }
    assert read_decisions(packet, raw) == (expected[fault], [])


@pytest.mark.parametrize("missing_usage", [False, True])
def test_dispatch_then_reopen_does_not_recreate_or_lose_response(
    missing_usage: bool,
) -> None:
    owner, ticket = UUID(int=5), UUID(int=8)
    packet = prepare_review(1, study_policy())
    raw = receipt(packet, completion(packet))
    if missing_usage:
        raw["usage"] = None
    uow = Mock()
    uow.quality_study.policy.return_value = study_policy()
    deadline = datetime.now(UTC) + timedelta(minutes=5)
    claims = [
        StudyClaim(state="reserved", deadline=deadline),
        StudyClaim(state="reserved", deadline=deadline),
        StudyClaim(state="dispatch", deadline=deadline),
        StudyClaim(state="bound", response_id=raw["id"], deadline=deadline),
    ]
    uow.quality_study.claim.side_effect = claims
    sent: list[str] = []
    sdk = Mock(base_url="https://api.openai.com/v1/", max_retries=0)
    stream = sdk.responses.with_streaming_response

    def create(**wire: Any) -> nullcontext[httpx.Response]:
        sent.append("POST")
        assert 0 < wire.pop("timeout") <= 30
        assert wire.pop("extra_headers") == {
            "X-Client-Request-Id": f"gml-study-{packet.case.operation}"
        }
        assert wire == packet.wire
        return nullcontext(
            httpx.Response(200, json={**raw, "status": "queued", "usage": None})
        )

    def get(response_id: str, **options: Any) -> nullcontext[httpx.Response]:
        sent.append("GET")
        assert response_id == raw["id"]
        assert options["extra_headers"] == {
            "X-Client-Request-Id": f"gml-recovery-{packet.case.operation}"
        }
        return nullcontext(httpx.Response(200, json=raw))

    stream.create.side_effect = create
    stream.retrieve.side_effect = get
    sdk.close.side_effect = RuntimeError("simulated cleanup failure")

    def client() -> OpenAIClient:
        return cast(OpenAIClient, sdk)

    def step(confirm: UUID | None) -> dict[str, Any]:
        service = OwnedQualityStudy(lambda _owner: nullcontext(uow), client)
        return service.run(owner, 1, confirm, Mock())

    assert step(None)["state"] == "reserved"
    assert not sent
    assert step(ticket)["state"] == "bound"
    (first,) = uow.quality_study.record.call_args_list
    assert first.args[0].response_id == raw["id"]
    assert first.args[1] is None
    result = step(None)
    assert sent == ["POST", "GET"]
    assert sdk.close.call_count == 2
    records = uow.quality_study.record.call_args_list
    assert all(
        item.args[0].binding.operation_id == packet.case.operation for item in records
    )
    if missing_usage:
        assert result["state"] == "usage_unknown"
        assert all(item.args[1] is None for item in records)
    else:
        assert result["state"] == "settled"
        assert result["review_status"] == "validated"
        assert result["actual_nano_usd"] == study_policy().usage_cost("synthesis", raw)
        assert len(records) == 3
        assert records[-1].args[1]["usage"] == raw["usage"]
