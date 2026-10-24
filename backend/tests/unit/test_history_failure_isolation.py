"""Price-history failure isolation without live calls or weakened cost fences."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.itad_history import (
    ItadHistorySource,
    ItadHistoryTransportError,
)
from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HistoryRequest,
)
from game_market_intel.sources.itad_prices import ItadSourceError

if TYPE_CHECKING:
    from test_competition_transport import Ledger, plan
    from test_itad_history import KEY, REQUEST, USE
    from test_owned_competition_collection import CollectionOwner
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_transport import Ledger, plan
    from tests.unit.test_itad_history import KEY, REQUEST, USE
    from tests.unit.test_owned_competition_collection import CollectionOwner
    from tests.unit.test_strategy_core import NOW


class Body(httpx.AsyncByteStream):
    def __init__(self, failure: str) -> None:
        self.failure = failure
        self.entered = asyncio.Event()
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        self.entered.set()
        if self.failure == "oversize":
            yield b" " * HISTORY_BYTES
            yield b" " * 8192
        elif self.failure == "invalid":
            yield b"not-json"
        else:
            yield b" " * 8192
            if self.failure == "timeout":
                raise httpx.ReadTimeout("Synthetic body timeout.")
            if self.failure == "disconnect":
                raise httpx.RemoteProtocolError("Synthetic body disconnect.")
            await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.parametrize("failure", ["timeout", "disconnect", "oversize", "invalid"])
def test_observed_failure_publishes_other_evidence_and_releases_turn(
    failure: str,
) -> None:
    async def run() -> None:
        db = CollectionOwner()
        body = Body(failure)
        result = await db.execute(history_stream=body)
        assert body.closed and not db.open
        assert result.receipt == db.current and db.current.state == "collected"
        assert result.bundle.base == db.bundle.base
        assert result.bundle.histories == () and result.bundle.evidence
        assert result.bundle.all_profiles
        assert any(
            "price history was not collected" in row
            for row in result.bundle.limitations
        )
        row = db.current.collection_receipts[-1]
        assert row.state == "settled" and row.spent_usd_nano == 0
        assert row.observation is not None and row.observation.status_code == 200
        assert row.observation.body_complete is (failure == "invalid")
        assert row.observation.received_bytes == (
            HISTORY_BYTES
            if failure == "oversize"
            else 8
            if failure == "invalid"
            else 8192
        )
        assert [a[0] for a in db.actions].count("publish") == 1
        assert not any(a[0] in {"fail", "expire"} for a in db.actions)
        assert db.scheduler.state.active == db.scheduler.state.waiting == 0
        db.daily_products.finish.assert_not_called()
        db.strategy.command.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("ending", ["deadline", "cancel"])
def test_blocked_body_records_response_but_cancellation_still_stops(
    ending: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        monkeypatch.setattr(
            "game_market_intel.sources.itad_history.HISTORY_SECONDS", 0.05
        )
        current = plan()
        ledger = Ledger(current)
        body = Body("blocked")
        source = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, stream=body, headers={"content-type": "application/json"}
                )
            ),
            utc_clock=lambda: NOW,
        )
        task = asyncio.create_task(
            source.acquire(current, current.histories[0], ledger, check=lambda: None)
        )
        await asyncio.wait_for(body.entered.wait(), 1)
        if ending == "cancel":
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, 1)
        else:
            with pytest.raises(ItadSourceError, match="itad_timeout") as error:
                await asyncio.wait_for(task, 1)
            assert not isinstance(error.value, ItadHistoryTransportError)
        row = ledger.rows["history-0"]
        assert row.state == "settled" and row.spent_usd_nano == 0
        assert row.observation is not None and row.observation.status_code == 200
        assert row.observation.received_bytes == 8192
        assert row.observation.body_complete is False and body.closed
        assert ledger.events == [
            ("history", "dispatched"),
            ("history", "returned"),
            ("history", "settled"),
        ]

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["timeout", "disconnect", "deadline"])
def test_preheader_transport_failure_has_no_fabricated_response(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        monkeypatch.setattr(
            "game_market_intel.sources.itad_history.HISTORY_SECONDS", 0.05
        )
        current = plan()
        ledger = Ledger(current)
        dispatched = 0

        async def handle(_: httpx.Request) -> httpx.Response:
            nonlocal dispatched
            dispatched += 1
            if failure == "deadline":
                await asyncio.Event().wait()
            if failure in {"timeout", "deadline"}:
                raise httpx.ReadTimeout("Synthetic no headers.")
            raise httpx.ConnectError("Synthetic no headers.")

        source = CompetitiveHistorySource(
            SecretStr("synthetic-history"),
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: NOW,
        )
        with pytest.raises(ItadHistoryTransportError):
            await asyncio.wait_for(
                source.acquire(
                    current, current.histories[0], ledger, check=lambda: None
                ),
                1,
            )
        row = ledger.rows["history-0"]
        # Classification alone grants no settlement; the owning durable
        # transition still needs its explicit included-charge outcome.
        assert row.state == "dispatched"
        assert row.observation is None and row.spent_usd_nano is None
        with pytest.raises(ResearchCostUncertain):
            await source.acquire(
                current, current.histories[0], ledger, check=lambda: None
            )
        assert dispatched == 1

    asyncio.run(run())


@pytest.mark.parametrize("stage", ["dispatch", "response"])
def test_callback_timeout_is_not_classified_as_provider_timeout(stage: str) -> None:
    async def run() -> None:
        calls = 0

        async def dispatch(_: HistoryRequest) -> None:
            if stage == "dispatch":
                raise TimeoutError("Synthetic accounting timeout.")

        async def observe(_status: int, _bytes: int, _complete: bool) -> None:
            raise TimeoutError("Synthetic accounting timeout.")

        def handle(_: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            return httpx.Response(200, json=[])

        source = ItadHistorySource(
            SecretStr(KEY),
            before_dispatch=dispatch,
            on_response=observe,
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: USE.expires_at.replace(hour=0),
        )
        with pytest.raises(TimeoutError, match="accounting"):
            await source.acquire(REQUEST, USE)
        assert calls == (0 if stage == "dispatch" else 1)

    asyncio.run(run())


@pytest.mark.parametrize("action", ["source_return", "source_settle"])
def test_observed_failure_does_not_hide_unknown_accounting(action: str) -> None:
    async def run() -> None:
        db = CollectionOwner()

        def fail() -> None:
            history_state = db.pending.collection_receipts[-1].state
            db.fail_commit = db.actions[-1][0] == action and history_state in {
                "returned",
                "settled",
            }

        body = Body("timeout")
        db.before_commit = fail
        with pytest.raises(ResearchCostUncertain):
            await db.execute(history_stream=body)
        assert body.entered.is_set() and body.closed
        assert db.current.collection_receipts[-1].state == (
            "returned" if action == "source_return" else "settled"
        )
        db.strategy.publish_collection.assert_not_called()
        assert not db.open and db.scheduler.state.active == 0
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


def test_source_deadline_preserves_owned_publication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        monkeypatch.setattr(
            "game_market_intel.sources.itad_history.HISTORY_SECONDS", 0.05
        )
        db = CollectionOwner()
        body = Body("blocked")
        result = await asyncio.wait_for(db.execute(history_stream=body), 3)
        assert body.closed and not db.open
        assert result.receipt.state == "collected"
        assert result.bundle.base == db.bundle.base and result.bundle.all_profiles
        assert result.bundle.histories == ()
        assert any("itad_timeout" in row for row in result.bundle.limitations)
        assert db.current.collection_receipts[-1].state == "settled"
        assert db.scheduler.state.active == db.scheduler.state.waiting == 0
        assert [a[0] for a in db.actions].count("publish") == 1
        db.daily_products.finish.assert_not_called()
        db.strategy.command.assert_not_called()

    asyncio.run(run())
