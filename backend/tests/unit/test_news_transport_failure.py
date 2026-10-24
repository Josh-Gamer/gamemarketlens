"""No-response C failures keep request custody without blocking valid evidence."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
    NewsTransportFailure,
    NewsTransportOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.strategy_contract import fingerprint

if TYPE_CHECKING:
    from test_news_collection import Probe
    from test_news_collection_completion import FINISHED, inventory
else:
    from tests.unit.test_news_collection import Probe
    from tests.unit.test_news_collection_completion import FINISHED, inventory


@pytest.mark.parametrize("reason", ["news_timeout", "news_upstream"])
def test_all_unobserved_sources_keep_root_without_model_success(
    reason: NewsTransportFailure,
) -> None:
    parent, plan, attempt = inventory()
    rows = tuple(
        NewsCollectionReceipt(
            source_sha256=fingerprint(source.model_dump(mode="json")),
            updated_at=plan.created_at,
        )
        .advance("dispatched", FINISHED)
        .transport_failed(reason, FINISHED)
        for source in plan.sources
    )
    assert all(
        row.observation is None
        and row.spent_usd_nano == 0
        and isinstance(row.outcome, NewsTransportOutcome)
        for row in rows
    )
    proof = verify_news_absence(parent, plan, attempt, rows, now=FINISHED)
    after = attempt.accept_news_absence(proof)
    assert after.original == attempt.original and after.result is None
    assert after.stages[2].state == after.stages[3].state == "no_evidence"
    for row in rows:
        with pytest.raises(ValueError):
            row.advance("dispatched", FINISHED)
        with pytest.raises(ValueError):
            row.transport_failed("news_timeout", FINISHED)
        with pytest.raises(ValueError):
            NewsCollectionReceipt.model_validate({**row.model_dump(), "outcome": None})


@pytest.mark.parametrize("point", ["dispatch", "transport_failure"])
def test_unknown_failure_acknowledgement_stops_without_replay(point: str) -> None:
    probe = Probe()
    probe.statuses[0] = "unknown"
    probe.fail_commit = point

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.collect(await probe.start())
        assert probe.requests == ([] if point == "dispatch" else [0])
        assert "close" not in probe.actions and "fail" not in probe.actions
        assert probe.saved.collection_receipts[0].observation is None
        assert not probe.projections
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


def test_unacknowledged_failure_write_keeps_unknown_dispatch() -> None:
    probe = Probe()
    probe.statuses[0] = "unknown"
    probe.fail_command = "transport_failure"

    async def run() -> None:
        with probe.scope(), pytest.raises(RuntimeError, match="transaction refusal"):
            await probe.collect(await probe.start())
        assert probe.saved.state == "uncertain"
        assert probe.requests == [0] and not probe.projections
        row = probe.saved.collection_receipts[0]
        assert row.state == "dispatched"
        assert row.observation is None
        assert row.spent_usd_nano is None
        assert row.outcome is None

    asyncio.run(run())
