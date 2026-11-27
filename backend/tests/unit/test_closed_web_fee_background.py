"""A terminal source fee uses its original identity and separate posting claim."""

import asyncio
import json
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.research_reports.official_web_reconciliation import (
    web_log_identity,
)
from game_market_intel.services.closed_web_fee_background import ClosedWebFeeBackground
from game_market_intel.source_scheduling import SourceTurnResult, SourceWork
from game_market_intel.storage.postgresql.closed_web_fee_store import (
    ClosedFeeClaim,
    ClosedWebFeeStore,
)

if TYPE_CHECKING:
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, logs
else:
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import journal, logs


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (logs(), "matched"),
        (logs([]), "missing"),
        (logs([], count=3), "page_incomplete"),
    ],
    ids=["matched", "absent", "incomplete-page"],
)
def test_lookup_keeps_missing_sibling_separate_from_posting(
    raw: bytes, expected: str
) -> None:
    identity = web_log_identity(journal())
    stamp = NOW + timedelta(seconds=3)
    claim = ClosedFeeClaim(
        read_id=uuid4(),
        operation_id=uuid4(),
        owner_id=uuid4(),
        expires_at=stamp + timedelta(seconds=120),
        action="lookup",
        identity=identity,
    )
    posting = claim.model_copy(
        update={"read_id": uuid4(), "action": "post", "identity": None}
    )
    store = Mock(spec=ClosedWebFeeStore)
    store.claim.side_effect = [claim, posting if expected == "matched" else None]
    actions = []

    def turn(work: SourceWork, action: str) -> SourceTurnResult:
        assert (
            work.owner == claim.owner_id
            and work.request == work.operation == claim.read_id
        )
        assert (work.provider, work.purpose, work.step) == (
            "tavily",
            "fee_read",
            "official-web-logs",
        )
        actions.append(action)
        return {
            "enter": SourceTurnResult("running", 9500),
            "dispatch": SourceTurnResult("authorized"),
            "finish": SourceTurnResult("closed"),
            "cancel": SourceTurnResult("closed"),
        }[action]

    store.turn.side_effect = turn
    requests = []

    def wire(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url == "https://api.tavily.com/logs"
        body = json.loads(request.content)
        assert body["endpoints"] == ["search"] and body["filter_by_api_key"] is True
        requests.append(body)
        return httpx.Response(
            200, content=raw, headers={"Content-Type": "application/json"}
        )

    worker = ClosedWebFeeBackground(
        store,
        BffWorkerExecutor(),
        identity.account_sha256,
        lambda: SecretStr("synthetic"),
        lambda: stamp,
        lambda: httpx.MockTransport(wire),
    )

    async def run() -> None:
        assert await worker.step()
        store.assess.assert_not_called()
        assert await worker.step() == (expected == "matched")

    asyncio.run(run())
    store.record.assert_called_once()
    original, outcome, proof, at = store.record.call_args.args
    assert original == claim and outcome == expected
    release = "finish" if expected == "matched" else "cancel"
    assert actions == ["enter", "dispatch", release] and len(requests) == 1
    if expected == "matched":
        assert (
            proof.receipt.supplier_request_id == identity.supplier_request_id
            and at == stamp
        )
        store.assess.assert_called_once_with(posting)
    else:
        assert proof is None and at is None
        store.assess.assert_not_called()
