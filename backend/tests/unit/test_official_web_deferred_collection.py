"""New wait plans collect once before lookup; predecessor plans stay unchanged."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import httpx
import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.services.official_web_accounting_handoff import (
    OwnedOfficialWebAccounting,
)
from game_market_intel.services.owned_official_web_phase import OwnedOfficialWebPhase
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


@pytest.mark.parametrize("deferred", [False, True])
@pytest.mark.parametrize("extraction_timeout", [False, True])
def test_collection_clocks_and_unknown_holds_do_not_depend_on_log_availability(
    deferred: bool, extraction_timeout: bool
) -> None:
    probe = Probe(
        case(
            accounting_wait=deferred,
            page_permission=permission(retention_until=None),
        )
    )
    if extraction_timeout:
        probe.http_timeout = "extract"
    accounting = MagicMock(spec=OwnedOfficialWebAccounting)
    lookup_calls: list[str] = []

    async def missing_log(
        journal: OfficialWebCollectionRecord, **_options: object
    ) -> OfficialWebCollectionRecord:
        assert not probe.active
        name = "search" if not lookup_calls else "extract"
        lookup_calls.append(name)
        probe.trace.append("lookup:" + name)
        return journal

    accounting.complete.side_effect = missing_log
    phase = OwnedOfficialWebPhase(
        probe.factory,
        probe.executor,
        SourceAcquisitionGate(scheduler=probe.scheduler),
        api_key=probe.key,
        transport=httpx.MockTransport(probe.handle),
        accounting=accounting,
        clock=probe.now,
    )
    with probe.scope():
        result = asyncio.run(
            phase.execute(
                probe.execution,
                probe.quote,
                cancelled=lambda: probe.cancelled,
                check=probe.check,
            )
        )
    assert result.search is not None and result.extraction is not None
    assert result.search.binding.deadline_at == probe.started + timedelta(seconds=120)
    assert result.extraction.binding.deadline_at == probe.started + timedelta(
        seconds=240
    )
    assert len(probe.calls) == 2
    assert result.search.snapshot is not None
    assert (result.extraction.snapshot is None) == extraction_timeout
    assert lookup_calls == ([] if deferred else ["search", "extract"])
    if not deferred:
        assert (
            probe.trace.index("http:search")
            < probe.trace.index("lookup:search")
            < probe.trace.index("http:extract")
        )
    assert all(row.actual_usd_nano is None for row in probe.journals.values())
    assert sum(row.held_usd_nano for row in probe.journals.values()) == 300
    assert not probe.attempt.successful_report
    assert probe.attempt.attempt_id == probe.worker.product.attempt_id
    assert not probe.active and probe.scheduler.state.active == 0
