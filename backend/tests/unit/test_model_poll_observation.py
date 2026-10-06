"""Model request observations must not disrupt background polling or expose inputs."""

from __future__ import annotations

import json

import httpx
import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation


def test_poll_observation_needs_no_json_body_and_exposes_no_id() -> None:
    receipts: list[str] = []
    observer = BffResearchObservation(receipts.append)
    observer.model_request(
        httpx.Request(
            "GET",
            "https://api.openai.com/v1/responses/resp_CANARY",
            headers={"Authorization": "Bearer CANARY"},
        )
    )
    row = json.loads(receipts[0])
    assert row["event"] == "http_poll"
    assert row["category"] == "openai.responses"
    assert "CANARY" not in receipts[0]


@pytest.mark.parametrize("body", [b"", b"{", b"[]", b"null"])
def test_unexpected_body_is_finitely_observed_without_breaking_request(
    body: bytes,
) -> None:
    receipts: list[str] = []
    BffResearchObservation(receipts.append).model_request(
        httpx.Request("POST", "https://api.openai.com/v1/responses", content=body)
    )
    assert json.loads(receipts[0])["stage"] == "unclassified"


def test_model_observation_sink_failure_does_not_abort_dispatch() -> None:
    def unavailable(_: str) -> None:
        raise OSError("CANARY private sink failure")

    BffResearchObservation(unavailable).model_request(
        httpx.Request("GET", "https://api.openai.com/v1/responses/resp_CANARY")
    )
