"""Mixed v7 worker routing with injected owners; no SQL or provider acceptance.

Reuse the existing typed B/commercial fixtures. Completion is an orchestration
sentinel here, not an increment of the database's complete-success count.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, Mock

import pytest

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_initial_strategy import _initial_request
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.daily_product_usage import VerifiedEventAbsence
from game_market_intel.product_job_execution import (
    product_job_execution_scope,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_model_scope import (
    EventModelScope,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    import test_automatic_strategy_phase as phases
    import test_commercial_report_coordinator as commercial
    import test_commercial_strategy_entry as entry
    import test_post_news_product_preparation as reopening
    from test_automatic_official_web_planning import product, web_policy
    from test_automatic_official_web_search import case as web_case
    from test_commercial_product_phases import commercial_policy
else:
    from tests.unit import test_automatic_strategy_phase as phases
    from tests.unit import test_commercial_report_coordinator as commercial
    from tests.unit import test_commercial_strategy_entry as entry
    from tests.unit import test_post_news_product_preparation as reopening
    from tests.unit.test_automatic_official_web_planning import product, web_policy
    from tests.unit.test_automatic_official_web_search import case as web_case
    from tests.unit.test_commercial_product_phases import commercial_policy


def mixed_policy(*args: Any, **kwargs: Any) -> UniformResearchPolicy:
    data = commercial_policy(*args, **kwargs).model_dump()
    web = web_policy().official_web
    assert web is not None
    data.update(version="uniform-research-policy-v9", official_web=web.model_dump())
    return UniformResearchPolicy.model_validate(data)


@contextmanager
def mixed_fixture(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    with monkeypatch.context() as local:
        local.setattr(
            "tests.unit.test_automatic_gamalytic_comparisons.commercial_policy",
            mixed_policy,
        )
        local.setattr("tests.unit.test_automatic_news_binding.attempt", product)
        local.setattr("tests.unit.test_commercial_report_coordinator.attempt", product)
        yield


def harness(**kwargs: Any) -> commercial.Harness:
    value = commercial.Harness(**kwargs)
    assert value.plan.version == "automatic-research-plan-v7"
    assert value.claim.quote.version == "product-job-quote-v4"
    assert value.state.checkpoint.version == "product-job-checkpoint-v3"
    assert value.product.attempt.source_charges == value.plan.source_charges
    return value


STARTS = (
    "commercial_target",
    "research",
    "competition_collection",
    "commercial_comparisons",
    "news",
)


@pytest.mark.parametrize("start", STARTS)
def test_mixed_whole_report_reentry_preserves_completed_prefix(
    monkeypatch: pytest.MonkeyPatch, start: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start=start)
    before = h.state.checkpoint
    assert asyncio.run(h.run_report()) is None
    assert h.success == 1  # Injected completion owner reached once; not SQL success.
    assert h.state.checkpoint.completed[: len(before.completed)] == before.completed
    assert h.state.checkpoint.execution_deadline == before.execution_deadline
    assert h.state.attempt.attempt_id == h.product.attempt.attempt_id
    assert h.state.attempt.original == h.captured.attempt.original
    remaining = tuple(p.phase for p in before.inventory.phases)[len(before.completed) :]
    for phase in ("commercial_target", "commercial_comparisons"):
        assert h.calls.count("collect:" + phase) == int(phase in remaining)
    assert h.calls.count("generate") == int(start in STARTS[:2])
    assert h.calls.count("prepare") == int(start in STARTS[:3])
    for action in ("news", "analyze", "finish"):
        assert h.calls.count(action) == 1
    h.client.assert_not_called()


@pytest.mark.parametrize(
    "boundary", ["commercial_target", "commercial_comparisons", "news"]
)
def test_mixed_pause_returns_exact_fence_without_later_actions(
    monkeypatch: pytest.MonkeyPatch, boundary: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(pause_after=boundary)
    result = asyncio.run(h.run_report())
    assert isinstance(result, ProductPhaseProgress)
    result.require_authentication_pause(h.claim, h.plan)
    assert h.fenced and not h.success and h.calls[-1] == boundary
    assert "analyze" not in h.calls and "finish" not in h.calls


@pytest.mark.parametrize("start", STARTS)
def test_cancelled_mixed_entry_has_no_collection_or_save(
    monkeypatch: pytest.MonkeyPatch, start: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start=start)
    before = h.state
    h.stopped = True
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(h.run_report())
    assert h.state == before and not h.calls and not h.success


@pytest.mark.parametrize("phase", ["commercial_target", "news"])
def test_unknown_mixed_fee_or_publication_never_advances_or_retries(
    monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start=phase)
    owner = h.commercial if phase == "commercial_target" else h.news
    owner.execute.side_effect = ResearchCostUncertain()
    before = h.state
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(h.run_report())
    assert h.state == before and not h.success
    assert owner.execute.await_count == 1
    assert "generate" not in h.calls and "analyze" not in h.calls


def test_resumed_mixed_root_with_dispatched_model_is_not_restarted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start="research")
    journal = h.state.attempt.dispatch("extraction", h.plan.created_at)
    h.state = replace(h.state, attempt=journal)
    h.product = replace(h.product, attempt=journal)
    with pytest.raises(PersistenceConflictError):
        asyncio.run(h.run_report())
    h.generate.assert_not_awaited()
    assert not h.success


def test_missing_commercial_owner_cannot_silently_skip_mixed_phase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness()
    h.service._commercial = None
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(h.run_report())
    h.generate.assert_not_awaited()
    h.news.execute.assert_not_awaited()
    assert not h.success


@pytest.mark.parametrize("missing", [False, True])
def test_mixed_bff_entry_never_uses_unphased_fallback(
    monkeypatch: pytest.MonkeyPatch, missing: bool
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness()
    runtime = Mock(spec=BffDirectResearchRuntime)
    runtime.history = Mock()
    runtime.history.strategy = Mock()
    phases = Mock(spec=OwnedProductReportPhases)
    phases.execute = AsyncMock(return_value=None)
    operation = BffProductJobOperation(
        runtime, report_phases=None if missing else phases
    )

    async def run() -> None:
        with product_job_execution_scope(
            h.claim.lease, h.claim.authorization, now=h.claim.lease.claimed_at
        ):
            assert await operation(h.claim, h.product, Event()) is None

    if missing:
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(run())
        phases.execute.assert_not_called()
    else:
        asyncio.run(run())
        phases.execute.assert_awaited_once()
        assert phases.execute.call_args.args == (h.claim, h.product)
    runtime.history.products.jobs.checkpoint.assert_not_called()
    runtime.history.reports.read.assert_not_called()


@pytest.mark.parametrize("delay", [0, 200])
def test_mixed_reentry_preserves_original_composition_cutoff(
    monkeypatch: pytest.MonkeyPatch, delay: int
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start="news")
    assert h.product.attempt.original is not None and h.final.current is not None
    original = h.product.attempt.original
    runtime = Mock(spec=BffReportHistoryRuntime)
    runtime.strategy, runtime.reports = Mock(), Mock()
    runtime.reports.read.return_value.report_json_bytes = h.captured.original_bytes
    runtime.reports.read.return_value.json_sha256 = original.content_sha256
    runtime.pdf_clock = lambda: h.final.current.started_at + timedelta(seconds=delay)
    request = _initial_request(runtime, h.product, original.report_id)
    assert request.as_of == h.plan.created_at
    assert request.selections[0].original_sha256 == original.content_sha256


@pytest.mark.parametrize("fault", ["none", "quote", "expired", "shifted"])
def test_mixed_model_clock_still_rechecked_before_and_after_queue(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start="news")
    monkeypatch.setattr(
        entry,
        "strategy_ready",
        lambda **_: (h.captured, h.after_news, h.final, h.claim.quote),
    )
    entry.test_comparison_model_owner_checks_phase_before_queue_and_after_wait(
        fault, monkeypatch
    )


@pytest.mark.parametrize("fault", ["none", "foreign", "authority", "missing"])
def test_mixed_repository_clock_keeps_owner_and_authority_guards(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    with mixed_fixture(monkeypatch):
        h = harness(start="news")
    monkeypatch.setattr(
        entry,
        "strategy_ready",
        lambda **_: (h.captured, h.after_news, h.final, h.claim.quote),
    )
    entry.test_repository_capture_retains_current_authority(fault, monkeypatch)


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize(
    "fault", ["none", "absence", "quote", "operation", "paused", "expired", "bundle"]
)
def test_mixed_reopening_preserves_original_and_b_custody(
    monkeypatch: pytest.MonkeyPatch, original_only: bool, fault: str
) -> None:
    if original_only:
        # Use the existing licensed root; web discovery may have no eligible host.
        captured, quote, checkpoint, _ = web_case(urls=None)
        with monkeypatch.context() as local:
            local.setattr(phases, "prepared", lambda **_: (captured, quote, checkpoint))
            ready = phases.strategy_ready(original_only=True)
    else:
        with mixed_fixture(monkeypatch):
            h = harness(start="news")
        ready = h.captured, h.after_news, h.final, h.claim.quote
    assert ready[0].execution.version == "automatic-research-plan-v7"
    assert ready[0].attempt.source_charges == ready[0].execution.source_charges
    if fault == "absence":
        # Typed injected receipt only. Source/SQL completeness has separate proof.
        news_phase = ready[2].completed[-1]
        assert news_phase.phase == "news"

        def absence(**values: Any) -> VerifiedEventAbsence:
            return VerifiedEventAbsence(
                **values,
                scope=EventModelScope(
                    owner_user_id=values["owner_user_id"],
                    attempt_id=values["attempt_id"],
                    request_sha256=values["request_sha256"],
                    parent_execution_sha256=values["execution_sha256"],
                    checkpoint_sha256=fingerprint(ready[2].model_dump(mode="json")),
                    news_binding_sha256=values["news_plan_sha256"],
                    news_collection_sha256=values["collection_sha256"],
                    web_collection_sha256=(),
                    phase_started_at=news_phase.started_at,
                    phase_deadline_at=news_phase.deadline_at,
                ),
            )

        monkeypatch.setattr(reopening, "VerifiedNewsAbsence", absence)
    monkeypatch.setattr(reopening, "strategy_ready", lambda *_args, **_kw: ready)
    reopening.test_post_news_reopening_preserves_sources_and_rechecks_phase(
        original_only, True, fault, monkeypatch
    )
