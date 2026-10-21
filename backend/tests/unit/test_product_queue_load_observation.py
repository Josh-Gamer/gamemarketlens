"""A failed burst response must not erase other observations or imply refusal."""

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest

from tools.verification.product_queue_load_observation import (
    observe_readable_result,
    observe_submission,
)


def test_mixed_burst_preserves_timeout_and_successful_responses() -> None:
    def response(method: str, path: str, **kwargs: object) -> httpx.Response:
        if kwargs["owner"] == 1:
            raise httpx.ReadTimeout("synthetic transport detail must not be retained")
        status = 202 if kwargs["owner"] == 0 else 429
        data = {"state": "queued"} if status == 202 else {"reason": "queue_full"}
        return httpx.Response(status, json={"data": data, "warnings": [], "errors": []})

    request_call = Mock(side_effect=response)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(
            pool.map(
                lambda owner: observe_submission(
                    request_call,
                    "/synthetic-submit",
                    owner=owner,
                    command={},
                    request=UUID(int=owner + 1),
                ),
                range(3),
            )
        )
    assert [row["status"] for row in rows] == [202, None, 429]
    assert [row["request_id"] for row in rows] == [str(UUID(int=i)) for i in (1, 2, 3)]
    assert rows[0]["data"] == {"state": "queued"}
    assert rows[2]["data"] == {"reason": "queue_full"}
    assert rows[1]["data"] is None
    assert rows[1]["server_state"] == "unknown"
    assert rows[1]["transport_error"] == "ReadTimeout"
    assert "synthetic transport detail" not in str(rows)
    assert request_call.call_count == 3
    assert all(row["elapsed"] >= 0 for row in rows)
    # The load gate accepts only exact queue/ingress refusals after acceptance.
    assert not all(row["status"] == 429 for row in rows[1:])


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.RemoteProtocolError])
def test_transport_errors_are_observed_once_without_retry(
    error: type[httpx.TransportError],
) -> None:
    request_call = Mock(side_effect=error("synthetic transport error"))
    result = observe_submission(
        request_call, "/synthetic-submit", owner=0, command={}, request=UUID(int=1)
    )
    assert result["status"] is None and result["server_state"] == "unknown"
    assert result["transport_error"] == error.__name__
    request_call.assert_called_once()


def test_malformed_response_still_fails_instead_of_becoming_a_refusal() -> None:
    request_call = Mock(return_value=httpx.Response(202, json={"unexpected": True}))
    with pytest.raises(KeyError, match="data"):
        observe_submission(
            request_call, "/synthetic-submit", owner=0, command={}, request=UUID(int=1)
        )
    request_call.assert_called_once()


def readable_responses(state: str = "completed") -> list[httpx.Response]:
    report = None if state == "failed" else "report-0123456789ab"
    status: dict[str, object] = dict(
        operation="research_job_status",
        request_id=str(UUID(int=1)),
        state=state,
        report_id=report,
        closed_at="2026-10-20T00:00:00Z",
    )
    values = [status]
    if report is not None:
        values.append(
            dict(
                summary={"report_id": report},
                markdown="Synthetic readable report",
                json_export={"synthetic": True},
            )
        )
    return [
        httpx.Response(
            200,
            headers={"cache-control": "no-store"},
            json={"data": data, "warnings": [], "errors": []},
        )
        for data in values
    ]


@pytest.mark.parametrize("state", ["completed", "partial", "failed"])
def test_terminal_readability_keeps_partial_and_failure_distinct(
    state: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Both clocks are in the driver; latency includes polling lag and HTTP bytes.
    ticks = iter([20.0, 21.0, 22.0, 23.0, 25.0])
    monkeypatch.setattr(
        "tools.verification.product_queue_load_observation.time.monotonic",
        lambda: next(ticks),
    )
    request_call = Mock(side_effect=readable_responses(state))
    result = observe_readable_result(
        request_call,
        owner=0,
        request=UUID(int=1),
        expected_state=state,
        report_id=None if state == "failed" else "report-0123456789ab",
        submitted_at=10.0,
    )
    assert result["terminal_verified"] is True
    assert result["expected_state"] == state
    assert result["submission_to_terminal_seconds"] == 12.0
    assert "observation_error" not in result
    if state == "failed":
        assert result["report_readable"] is False
        assert "submission_to_readable_seconds" not in result
        assert request_call.call_count == 1
    else:
        assert result["report_readable"] is True
        assert result["submission_to_readable_seconds"] == 15.0
        assert request_call.call_count == 2


@pytest.mark.parametrize("failure", ["timeout", "503", "binding", "cache", "missing"])
def test_read_failure_never_becomes_success_or_a_zero_latency(failure: str) -> None:
    responses = readable_responses()
    if failure == "503":
        responses[1] = httpx.Response(503)
    elif failure == "cache":
        responses[1].headers["cache-control"] = "public"
    elif failure != "timeout":
        payload = responses[1].json()
        if failure == "binding":
            payload["data"]["summary"]["report_id"] = "report-ffffffffffff"
        else:
            del payload["data"]["json_export"]
        responses[1] = httpx.Response(
            200, headers={"cache-control": "no-store"}, json=payload
        )
    side_effects: list[httpx.Response | httpx.ReadTimeout] = list(responses)
    if failure == "timeout":
        side_effects[1] = httpx.ReadTimeout("private failure details")
    request_call = Mock(side_effect=side_effects)
    result = observe_readable_result(
        request_call,
        owner=0,
        request=UUID(int=1),
        expected_state="completed",
        report_id="report-0123456789ab",
        submitted_at=1.0,
    )
    assert result["terminal_verified"] is True
    assert result["report_readable"] is False
    assert "observation_error" in result
    assert "submission_to_readable_seconds" not in result
    assert len(result["reads"]) == request_call.call_count == 2
    assert "private failure details" not in str(result)
