"""Same-run history accounting, actual bounded HTTP parsing, no live requests."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionState
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.itad_prices import ItadSourceError

if TYPE_CHECKING:
    from test_competition_transport import Ledger, plan
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_transport import Ledger, plan
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize(
    "status,content,kind,expected,complete",
    [
        (200, b"[]", "application/json", None, True),
        (200, b"invalid-json", "application/json", "itad_response_invalid", True),
        (200, b"unread", "text/html", "itad_response_invalid", False),
        (400, b"unread", "application/json", "itad_request_rejected", False),
        (401, b"unread", "application/json", "itad_permission", False),
        (403, b"unread", "application/json", "itad_permission", False),
        (404, b"unread", "application/json", "itad_unavailable", False),
        (429, b"unread", "application/json", "itad_rate_limited", False),
        (503, b"unread", "application/json", "itad_upstream", False),
        (302, b"unread", "application/json", "itad_response_invalid", False),
    ],
)
def test_returned_http_is_accounted_separately_from_projected_data(
    status: int, content: bytes, kind: str, expected: str | None, complete: bool
) -> None:
    current = plan()
    ledger = Ledger(current)
    history = current.histories[0]
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        assert ledger.rows["history-0"].state == "dispatched"
        requests.append(request)
        assert str(request.url).startswith(
            "https://api.isthereanydeal.com/games/history/v2?"
        )
        assert dict(request.url.params) == {
            "id": history.request.binding.itad_id,
            "country": "US",
            "shops": "61",
            "since": history.request.since.isoformat(),
        }
        return httpx.Response(
            status,
            content=content,
            headers={"Content-Type": kind, "Location": "https://forbidden.invalid"},
        )

    source = CompetitiveHistorySource(
        SecretStr("original-synthetic-key"),
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    if expected is None:
        result = asyncio.run(
            source.acquire(current, history, ledger, check=lambda: None)
        )
        assert result.events == () and result.request == history.request
    else:
        with pytest.raises(ItadSourceError) as error:
            asyncio.run(source.acquire(current, history, ledger, check=lambda: None))
        assert error.value.category == expected
    row = ledger.rows["history-0"]
    assert row.state == "settled" and row.spent_usd_nano == 0
    assert row.observation is not None
    assert row.observation.status_code == status
    assert row.observation.body_complete == complete
    assert row.observation.received_bytes == (len(content) if complete else 0)
    assert len(requests) == 1
    assert ledger.events == [
        ("history", "dispatched"),
        ("history", "returned"),
        ("history", "settled"),
    ]
    assert "original-synthetic-key" not in row.model_dump_json()


def test_unknown_response_remains_held_and_same_call_cannot_replay() -> None:
    current = plan()
    ledger = Ledger(current)
    count = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        raise httpx.ReadTimeout("Synthetic unknown effect.")

    source = CompetitiveHistorySource(
        SecretStr("original-synthetic-key"),
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ItadSourceError):
        asyncio.run(
            source.acquire(current, current.histories[0], ledger, check=lambda: None)
        )
    assert ledger.rows["history-0"].state == "dispatched"
    assert ledger.rows["history-0"].spent_usd_nano is None
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(
            source.acquire(current, current.histories[0], ledger, check=lambda: None)
        )
    assert count == 1


@pytest.mark.parametrize("state", ["dispatched", "returned", "settled"])
@pytest.mark.parametrize("status", [200, 400])
def test_receipt_fault_does_not_publish_or_retry(
    state: CollectionState, status: int
) -> None:
    current = plan()
    ledger = Ledger(current, fail=("history", state))
    count = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal count
        count += 1
        return httpx.Response(status, json=[])

    source = CompetitiveHistorySource(
        SecretStr("original-synthetic-key"),
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(
            source.acquire(current, current.histories[0], ledger, check=lambda: None)
        )
    assert count == (0 if state == "dispatched" else 1)
    assert ledger.rows["history-0"].spent_usd_nano is None
