"""Source credentials are read only after owned allowance and scheduling checks."""

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import Mock

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.gamalytic_collection import collect_gamalytic_detail
from game_market_intel.source_scheduling import SourceWaitRejected

if TYPE_CHECKING:
    from test_gamalytic_collection import Probe
    from test_gamalytic_collection_receipt import NOW
else:
    from tests.unit.test_gamalytic_collection import Probe
    from tests.unit.test_gamalytic_collection_receipt import NOW


@pytest.mark.parametrize("mode", ["ready", "queue_full", "revoked", "replay"])
def test_credential_is_deferred_until_current_dispatch(mode: str) -> None:
    probe = Probe()

    def read_key() -> SecretStr:
        assert probe.events == ["queue"]
        assert probe.receipt.state == "reserved"
        probe.require_current()
        return SecretStr("synthetic")

    key = Mock(side_effect=read_key)
    if mode == "queue_full":
        probe.queue_error = SourceWaitRejected("source_queue_full")
    elif mode == "revoked":
        probe.revoke_after_queue = True
    elif mode == "replay":
        asyncio.run(probe.collect())

    async def run() -> None:
        await collect_gamalytic_detail(
            probe,
            turns=probe,
            api_key=key,
            transport=httpx.MockTransport(probe.handle),
            utc_clock=lambda: NOW,
            monotonic=lambda: 0,
        )

    if mode == "revoked":
        with pytest.raises(PermissionError):
            asyncio.run(run())
    elif mode == "replay":
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(run())
    else:
        asyncio.run(run())
    assert key.call_count == int(mode == "ready")
    assert probe.events.count("http") == int(mode in {"ready", "replay"})
