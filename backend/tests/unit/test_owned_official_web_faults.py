"""Faults at the owned web phase's recapture and publication boundary."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.sources.official_web_projection import WebExtractSnapshot
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)

if TYPE_CHECKING:
    from test_owned_official_web import Probe
else:
    from tests.unit.test_owned_official_web import Probe


@pytest.mark.parametrize("fault", ["policy", "receipt", "original", "missing"])
def test_extraction_uses_second_saved_capture_and_refuses_drift(fault: str) -> None:
    probe = Probe()

    def capture(execution: Any) -> tuple[object, bytes, bytes, datetime]:
        raw, policy, checkpoint, stamp = probe.capture(execution)
        assert isinstance(raw, dict)
        if len(probe.captures) == 2:
            if fault == "policy":
                policy = canonical(
                    probe.execution.policy.model_copy(
                        update={"revision": probe.execution.policy.revision + 1}
                    )
                )
            elif fault == "receipt":
                raw["attempt"] = probe.captured.attempt.model_dump(mode="json")
            elif fault == "original":
                raw["original"] = (probe.captured.original_bytes + b" ").hex()
            else:
                del raw["attempt"]
        return raw, policy, checkpoint, stamp

    probe.unit.strategy.capture_automatic_news_phase.side_effect = capture
    with probe.scope(), pytest.raises((ValueError, ResearchCostUnavailable)):
        asyncio.run(probe.run())
    assert len(probe.calls) == 1 and probe.trace.count("key") == 1
    assert len(probe.journals) == 1
    saved = next(iter(probe.journals.values()))
    assert saved.snapshot is not None and saved.actual_usd_nano is None
    assert saved.held_usd_nano == 100 and probe.attempt.result is None


def test_bad_registration_acknowledgement_rolls_back_before_http() -> None:
    probe = Probe()

    def bad_ack(*args: Any, **kwargs: Any) -> WebProductCommit:
        saved = probe.write(*args, **kwargs)
        return WebProductCommit(
            saved.journal, probe.captured.attempt, saved.product_revision
        )

    probe.unit.official_web_registration.write.side_effect = bad_ack
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.run())
    probe.unit.commit.assert_not_called()
    assert probe.journals == {} and probe.calls == [] and "key" not in probe.trace
    assert probe.revision == 4 and not probe.active


def test_no_usable_page_is_a_gap_even_when_transport_succeeds() -> None:
    class NoPageProbe(Probe):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            response = await super().handle(request)
            if request.url.path == "/extract":
                return httpx.Response(
                    200,
                    json={"results": [], "failed_results": [], "usage": {"credits": 0}},
                )
            return response

    probe = NoPageProbe()
    with probe.scope():
        result = asyncio.run(probe.run())
    assert result.omission == "extraction_unavailable"
    assert result.search is not None and result.search.snapshot is not None
    assert result.extraction is not None
    assert isinstance(result.extraction.snapshot, WebExtractSnapshot)
    assert all(
        page.status == "not_returned" for page in result.extraction.snapshot.pages
    )
    assert result.extraction.actual_usd_nano is None
    assert result.extraction.held_usd_nano == 200
    assert len(probe.calls) == 2 and probe.attempt.result is None
