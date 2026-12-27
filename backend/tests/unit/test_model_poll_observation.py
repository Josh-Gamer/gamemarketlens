"""Model request observations must not disrupt background polling or expose inputs."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.services import experiment_panel_comparison as comparison
from game_market_intel.services import experiment_panel_wire as panel
from game_market_intel.services.experiment_timing import monitor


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


@pytest.mark.parametrize(
    ("limit", "stage"),
    [
        (4096, "extraction"),
        (6144, "synthesis"),
        (8192, "synthesis"),
        (32768, "unclassified"),
    ],
)
def test_request_fields_alone_never_identify_a_ballot(limit: int, stage: str) -> None:
    lines: list[str] = []
    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/responses",
        headers={"X-Client-Request-Id": "gml-study-CANARY"},
        json={"max_output_tokens": limit, "stage": "panel_initial", "input": "CANARY"},
    )
    BffResearchObservation(lines.append).model_request(request)
    event = json.loads(lines[0])
    assert event["stage"] == stage and "attempt_tag" not in event
    assert "panel_metrics" not in event and "CANARY" not in lines[0]


def test_copied_extensions_are_not_trusted_panel_context() -> None:
    op = uuid4()
    request = httpx.Request(
        "POST",
        "https://api.openai.com/v1/responses",
        headers={"X-Client-Request-Id": f"gml-study-{op}"},
        content=b"{}",
    )
    progress = panel._Progress()
    progress.bind(uuid4(), uuid4(), op)
    progress.attempt(op, request, 24)
    assert panel.panel_attempt(request) is not None
    other = httpx.Request(
        "POST", request.url, headers=request.headers, extensions=request.extensions
    )
    assert panel.panel_attempt(other) is None


def test_no_cross_binding_between_worker_attempts_or_restarts() -> None:
    task = uuid4()
    operation = uuid4()
    peer = uuid4()
    turns = [str(uuid4()) for _ in range(3)]
    lines: list[str] = []
    observer = BffResearchObservation(lines.append)
    barrier = Barrier(2, timeout=10)

    def emit(sink: BffResearchObservation, turn: str, key: UUID, slot: int) -> None:
        request = httpx.Request(
            "POST",
            "https://api.openai.com/v1/responses",
            headers={"X-Client-Request-Id": f"gml-study-{key}"},
            json={"max_output_tokens": 32768, "input": "CANARY"},
        )
        progress = panel._Progress()
        progress.bind(task, uuid4(), key)
        progress.attempt(key, request, slot)

        def send() -> None:
            if turn != turns[2]:
                barrier.wait()
            sink.model_request(request)

        with monitor(sink.study_timing, request_id=turn):
            sink.study_worker(send)

    with (
        patch.object(
            comparison, "panel_request_metrics", side_effect=ValueError("CANARY")
        ) as measure,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        a = pool.submit(emit, observer, turns[0], operation, 25)
        b = pool.submit(emit, observer, turns[1], peer, 41)
        a.result()
        b.result()
        emit(BffResearchObservation(lines.append), turns[2], operation, 25)
        assert measure.call_count == 3
    assert "CANARY" not in "".join(lines)
    rows = [json.loads(line) for line in lines]
    assert len(rows) == 6
    attempts = []
    for turn, key, stage in zip(
        turns,
        (operation, peer, operation),
        ("panel_initial", "panel_arbitration", "panel_initial"),
        strict=True,
    ):
        attempt, worker = [row for row in rows if row["request_id"] == turn]
        assert attempt["event"] == "http_attempt" and attempt["stage"] == stage
        assert worker["event"] == "study_request" and worker["action"] == "worker"
        assert worker["boot"] == attempt["boot"] and "panel_metrics" not in attempt
        assert attempt["panel_metrics_reason"] == "schema_metrics_unavailable"
        assert attempt["task_tag"] == panel._tag("task", task)
        assert attempt["operation_tag"] == panel._tag("operation", key)
        assert str(key) not in "".join(lines)
        attempts.append(attempt)
    assert len({item["attempt_tag"] for item in attempts}) == 3
    assert len({item["contact_tag"] for item in attempts}) == 3
    assert attempts[0]["boot"] == attempts[1]["boot"] != attempts[2]["boot"]


def test_model_observation_sink_failure_does_not_abort_dispatch() -> None:
    def unavailable(_: str) -> None:
        raise OSError("CANARY private sink failure")

    BffResearchObservation(unavailable).model_request(
        httpx.Request("GET", "https://api.openai.com/v1/responses/resp_CANARY")
    )
