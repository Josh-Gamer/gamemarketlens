"""Exercise the complete C service entry after a delayed, sealed receipt wait.

Storage adapters are isolated; the retained custody, clocks and fee validators
are real. This is not SQL or live-provider acceptance.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.services.owned_event_accounting_wait import (
    OwnedEventAccountingWait,
)
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.storage.postgresql.official_web_wait_repository import (
    RetainedWebWait,
)

if TYPE_CHECKING:
    from test_recovered_event_input import fixture
else:
    from tests.unit.test_recovered_event_input import fixture


@pytest.mark.parametrize("fault", [None, "unposted", "phase_expired", "revoked"])
def test_service_entry_resumes_retained_sources_before_fresh_collection_validation(
    monkeypatch: pytest.MonkeyPatch,
    fault: str | None,
) -> None:
    r = fixture()
    p = r.source
    p.worker = r.worker
    before = p.captured if fault == "unposted" else r.captured
    assert p.checkpoint.current is not None
    assert r.initial.journal.binding.plan is not None
    assert r.initial.journal.binding.plan.deadline_at < p.now()
    assert p.now() < p.checkpoint.current.deadline_at
    if fault == "phase_expired":
        p.seconds = int((p.checkpoint.current.deadline_at - p.started).total_seconds())
    if fault == "revoked":
        p.revoked = True
    original = before.attempt.model_dump_json(), p.checkpoint.model_dump_json()
    calls = tuple(p.calls)
    unit = Mock()
    unit.__enter__ = Mock(return_value=unit)
    unit.__exit__ = Mock(return_value=False)
    unit.strategy.capture_automatic_news_phase.return_value = (
        object(),
        p.execution.policy.model_dump_json(),
        p.checkpoint.model_dump_json(),
        p.now(),
    )
    # The typed fixture has separately validated the captured JSON envelope.
    # Keep this test focused on the complete service routing, not SQL decoding.
    monkeypatch.setattr(AutomaticNewsInput, "capture", Mock(return_value=before))
    unit.official_web_wait.read.return_value = RetainedWebWait(
        r.waiting,
        tuple(row for row in (r.collected.search, r.collected.extraction) if row),
    )
    unit.news_collection.read.return_value = r.initial.journal
    unit.news_projections.capture_known.return_value = r.initial.projections
    factory = Mock(return_value=unit)
    wait = OwnedEventAccountingWait(factory, p.executor, clock=p.now)
    collector = AsyncMock(side_effect=AssertionError("No source recollection"))
    monkeypatch.setattr(
        "game_market_intel.services.owned_news_phase.collect_event_input", collector
    )
    models, published = AsyncMock(return_value=Mock()), Mock()
    publication = Mock()
    publication.publish_events = AsyncMock(return_value=published)
    monkeypatch.setattr(
        "game_market_intel.services.owned_news_phase.DurableEventPublication",
        Mock(return_value=publication),
    )
    news = OwnedNewsPhase(
        factory,
        p.executor,
        Mock(),
        Mock(),
        web=Mock(),
        accounting_wait=wait,
        clock=p.now,
    )
    monkeypatch.setattr(news, "_models_and_close", models)
    client = Mock(side_effect=AssertionError("No real model"))
    with p.scope():
        action = news.execute(
            p.execution,
            p.quote,
            client_factory=client,
            cancelled=lambda: False,
            check=p.check,
        )
        if fault:
            with pytest.raises((ValueError, SessionAuthorizationRequired)):
                asyncio.run(action)
            models.assert_not_awaited()
            publication.publish_events.assert_not_awaited()
        else:
            assert asyncio.run(action) is published
            models.assert_awaited_once()
            assert models.call_args.args[0].records == r.initial.records
            assert (
                publication.publish_events.call_args.kwargs["accounting_wait"]
                == r.waiting
            )
    collector.assert_not_awaited()
    unit.official_web_wait.open.assert_not_called()
    client.assert_not_called()
    assert tuple(p.calls) == calls
    assert original == (
        before.attempt.model_dump_json(),
        p.checkpoint.model_dump_json(),
    )
