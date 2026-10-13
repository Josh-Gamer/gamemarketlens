"""Receipt fail-closed invariants and admission changes at the dispatch boundary."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import CollectionCall
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from test_competition_transport import Ledger, Upstream, plan, source
    from test_igdb_competitive_profile import TARGET
else:
    from tests.unit.test_competition_transport import Ledger, Upstream, plan, source
    from tests.unit.test_igdb_competitive_profile import TARGET


@pytest.mark.parametrize(
    "state",
    ["reserved", "returned", "settled"],
)
def test_unused_reservation_cannot_skip_dispatch_or_create_cost(
    state: CollectionState,
) -> None:
    receipt = CollectionReceipt(call=plan().calls[0])
    with pytest.raises(ValueError):
        receipt.advance(state)
    released = receipt.advance("released")
    assert released.state == "released" and released.spent_usd_nano is None
    with pytest.raises(ValueError):
        released.advance("dispatched")


@pytest.mark.parametrize("state", ["dispatched", "released", "settled"])
def test_unknown_dispatch_cannot_replay_release_or_settle(
    state: CollectionState,
) -> None:
    receipt = CollectionReceipt(call=plan().calls[0]).advance("dispatched")
    with pytest.raises(ValueError):
        receipt.advance(state)
    assert receipt.observation is None and receipt.spent_usd_nano is None


@pytest.mark.parametrize(
    "change",
    [
        {"state": "settled", "spent_usd_nano": 0},
        {"state": "dispatched", "spent_usd_nano": 0},
        {"state": "returned", "observation": None},
        {"spent_usd_nano": 1},
        {"body": "untrusted private material"},
    ],
)
def test_forged_receipt_cannot_claim_completion(change: dict[str, Any]) -> None:
    payload = CollectionReceipt(call=plan().calls[0]).model_dump(mode="json")
    payload.update(change)
    with pytest.raises(ValidationError):
        CollectionReceipt.model_validate_json(json.dumps(payload))


def test_changed_admission_blocks_collection_but_allows_cleanup() -> None:
    current = plan()
    allowed = True

    class ChangingLedger(Ledger):
        async def transition(
            self,
            call: CollectionCall,
            state: CollectionState,
            observation: CollectionObservation | None = None,
        ) -> None:
            nonlocal allowed
            await super().transition(call, state, observation)
            if call.stage == "games" and state == "dispatched":
                allowed = False

    def check() -> None:
        if not allowed:
            raise ResearchCostUnavailable()

    ledger = ChangingLedger(current)
    upstream = Upstream(ledger)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(
            source(upstream).acquire(current, current.profiles[0], ledger, check=check)
        )
    assert upstream.stages == ["token", "validate", "revoke"]
    assert ledger.rows[f"igdb-{TARGET}-games"].state == "dispatched"
    assert ledger.rows[f"igdb-{TARGET}-games"].spent_usd_nano is None
    assert ledger.rows[f"igdb-{TARGET}-revoke"].state == "settled"
