"""Both automatic product paths require this request's saved root publication."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable

if TYPE_CHECKING:
    from test_owned_automatic_original import OriginalOwner
    from test_owned_automatic_product import AutomaticProductOwner
else:
    from tests.unit.test_owned_automatic_original import OriginalOwner
    from tests.unit.test_owned_automatic_product import AutomaticProductOwner


@pytest.mark.parametrize("collected", [False, True])
@pytest.mark.parametrize("second_read", [False, True])
@pytest.mark.parametrize(
    "fault",
    ["missing", "unbound", "report", "hash", "owner", "request", "unsettled", "closed"],
)
def test_current_root_is_required_before_binding_or_external_work(
    collected: bool, second_read: bool, fault: str
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner() if collected else OriginalOwner()
        parent = db.daily_products.read.return_value
        assert parent.original is not None
        if fault == "missing":
            invalid = None
        elif fault == "unbound":
            invalid = parent.model_copy(update={"original": None})
        elif fault in {"report", "hash"}:
            original = parent.original.model_copy(
                update={"report_id": "report-ffffffffffff"}
                if fault == "report"
                else {"content_sha256": "b" * 64}
            )
            invalid = parent.model_copy(update={"original": original})
        elif fault == "owner":
            invalid = parent.model_copy(update={"owner_user_id": UUID(int=99)})
        elif fault == "request":
            invalid = parent.model_copy(update={"request_sha256": "b" * 64})
        elif fault == "unsettled":
            invalid = parent.model_copy(update={"stages": db.start.attempt.stages})
        else:
            invalid = parent.model_copy(update={"closed_at": db.clock})
        db.daily_products.read.side_effect = (
            [parent, invalid] if second_read else [invalid]
        )
        with pytest.raises(ResearchCostUnavailable):
            await db.run()
        assert db.daily_products.read.call_count == (2 if second_read else 1)
        db.daily_products.operation.assert_not_called()
        assert not db.bound and not db.open and not db.client_threads
        if isinstance(db, AutomaticProductOwner):
            db.assert_no_dispatch()
        else:
            db.assert_no_collection()
            assert not db.registered and not db.transport.requests
            db.queue.acquire.assert_not_called()

    asyncio.run(run())
