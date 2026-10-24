"""Missing history headers do not erase evidence or become a fabricated response."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.research_reports.collection_receipt import (
    CollectionReceipt,
    CollectionState,
    HistoryTransportState,
)
from game_market_intel.research_reports.competition_bindings import collection_payload
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_receipt import collection_unresolved
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.storage.postgresql import competition_collection_rules as rules
from game_market_intel.storage.postgresql import competition_collection_store as store
from game_market_intel.storage.postgresql import history_transport_rules as successor
from game_market_intel.storage.postgresql.product_job_resume import COLLECTION

if TYPE_CHECKING:
    from test_competition_collection_payload import prepared
    from test_competition_transport import plan
    from test_owned_competition_collection import CollectionOwner
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_collection_payload import prepared
    from tests.unit.test_competition_transport import plan
    from tests.unit.test_owned_competition_collection import CollectionOwner
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("state", ["transport_timeout", "transport_failure"])
def test_history_terminal_consumes_dispatch_without_response_or_replay(
    state: HistoryTransportState,
) -> None:
    call = plan().calls[-1]
    reserved = CollectionReceipt(call=call)
    original = reserved.model_dump_json()
    assert set(json.loads(original)) == {
        "call",
        "state",
        "observation",
        "spent_usd_nano",
    }
    with pytest.raises(ValueError):
        reserved.advance(state)
    terminal = reserved.advance("dispatched").advance(state)
    assert terminal.call == call and terminal.observation is None
    assert terminal.spent_usd_nano == 0
    assert not collection_unresolved((terminal,))
    assert CollectionReceipt.model_validate_json(terminal.model_dump_json()) == terminal
    assert reserved.model_dump_json() == original
    attempts: tuple[CollectionState, ...] = ("released", "dispatched", "settled", state)
    for next_state in attempts:
        with pytest.raises(ValueError):
            terminal.advance(next_state)


@pytest.mark.parametrize("state", ["transport_timeout", "transport_failure"])
@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_history_classification_cannot_close_igdb_custody(
    state: HistoryTransportState, stage: str
) -> None:
    call = next(row for row in plan().calls if row.stage == stage)
    row = CollectionReceipt(call=call).advance("dispatched")
    with pytest.raises(ValueError):
        row.advance(state)
    assert row.state == "dispatched" and row.spent_usd_nano is None


@pytest.mark.parametrize("state", ["transport_timeout", "transport_failure"])
def test_failed_history_cannot_be_published_as_evidence(
    state: HistoryTransportState,
) -> None:
    bundle, receipt, originals = prepared()
    rows = tuple(
        CollectionReceipt(call=row.call).advance("dispatched").advance(state)
        if row.call.stage == "history"
        else row
        for row in receipt.collection_receipts
    )
    updated = CompetitionCollectionRun.model_validate_json(
        receipt.model_copy(update={"collection_receipts": rows}).model_dump_json()
    )
    with pytest.raises(ValueError, match="confirmed response"):
        collection_payload(
            bundle, updated, expected_base=bundle.base, originals=originals, now=NOW
        )
    bounded = bundle.model_copy(
        update={
            "histories": (),
            "collection_limitations": (
                "History transport failed; no history evidence.",
            ),
        }
    )
    saved = collection_payload(
        bounded, updated, expected_base=bundle.base, originals=originals, now=NOW
    )
    result = CompetitionBundle.model_validate_json(saved)
    assert result.base == bundle.base and result.all_profiles == bundle.all_profiles
    assert result.histories == ()
    original_history_ids = {row.evidence_id for row in bundle.histories}
    assert original_history_ids.isdisjoint(row.evidence_id for row in result.evidence)


@pytest.mark.parametrize("unknown_after_commit", [False, True])
def test_failure_classification_write_is_not_silently_assumed(
    unknown_after_commit: bool,
) -> None:
    async def run() -> None:
        db = CollectionOwner()
        if unknown_after_commit:

            def lose_ack() -> None:
                db.fail_commit = db.actions[-1][0] == "source_timeout"

            db.before_commit = lose_ack
        else:
            original_command = db.strategy.collection_command.side_effect

            def refuse(*args: Any, **kwargs: Any) -> CompetitionCollectionRun:
                if args[2] == "source_timeout":
                    raise ResearchCostUncertain()
                value = original_command(*args, **kwargs)
                assert isinstance(value, CompetitionCollectionRun)
                return value

            db.strategy.collection_command.side_effect = refuse
        with pytest.raises(ResearchCostUncertain):
            await db.execute(unknown_source=True)
        history = db.current.collection_receipts[-1]
        assert history.state == (
            "transport_timeout" if unknown_after_commit else "dispatched"
        )
        assert history.spent_usd_nano == (0 if unknown_after_commit else None)
        db.strategy.publish_collection.assert_not_called()
        db.daily_products.finish.assert_not_called()
        assert db.scheduler.state.active == 0 and not db.open

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["deadline", "disconnect"])
def test_owned_no_header_failure_preserves_other_evidence(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        monkeypatch.setattr(
            "game_market_intel.sources.itad_history.HISTORY_SECONDS", 0.05
        )
        db = CollectionOwner()
        calls = 0
        closed = False

        async def handle(_: httpx.Request) -> httpx.Response:
            nonlocal calls, closed
            calls += 1
            try:
                if failure == "deadline":
                    await asyncio.Event().wait()
                raise httpx.ConnectError("Synthetic no response.")
            finally:
                closed = True

        result = await asyncio.wait_for(
            db.execute(history_transport=httpx.MockTransport(handle)), 3
        )
        assert calls == 1 and closed and not db.open
        assert result.receipt.state == "collected"
        assert result.bundle.base == db.bundle.base and result.bundle.all_profiles
        assert not result.bundle.histories
        row = result.receipt.collection_receipts[-1]
        assert row.state == (
            "transport_timeout" if failure == "deadline" else "transport_failure"
        )
        assert row.observation is None and row.spent_usd_nano == 0
        assert db.scheduler.state.active == db.scheduler.state.waiting == 0
        db.strategy.publish_collection.assert_called_once()
        db.daily_products.finish.assert_not_called()

    asyncio.run(run())


def test_successor_uses_exact_predecessor_and_preserves_existing_guards() -> None:
    validated = successor.validator(rules.VALIDATE)
    advanced = successor.advance(rules.ADVANCE)
    command = successor.command(store.COMMAND)
    resumed = successor.resumable(COLLECTION)
    assert resumed.count(successor.TERMINAL) == 2
    assert "NOT gmi.competition_receipts_unresolved" in resumed
    assert "append_candidates" in successor.DDL
    assert "Transport terminal is history-only." in validated
    assert "stage='history' AND p_state IN" in advanced
    for guard in (
        "gmi.lock_daily_product_execution",
        "item.binding_sha256 IS DISTINCT FROM p_binding",
        "item.session_id IS DISTINCT FROM",
        "explicitly-included-no-incremental-charge",
        "item.state<>'collecting'",
        "call_row->>'state' IS DISTINCT FROM 'dispatched'",
    ):
        assert guard in command
    for change, old in (
        (successor.validator, rules.VALIDATE),
        (successor.advance, rules.ADVANCE),
        (successor.command, store.COMMAND),
        (successor.resumable, COLLECTION),
    ):
        with pytest.raises(ValueError):
            change(change(old))
