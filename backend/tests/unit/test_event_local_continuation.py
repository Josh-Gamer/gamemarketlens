"""Run a metered, locally filtered news phase through the C report router."""

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.news_review import NewsEventDraft
from game_market_intel.services.news_publication import PublishedNewsPhase
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_news_cycle_isolation import link
    from test_news_date_isolation import incorrectly_dated
    from test_news_events import event
    from test_news_provider import prepare, run
    from test_news_review import review_for
    from test_news_wording_isolation import isolated
    from test_owned_product_report_phases import Harness
else:
    from tests.unit.test_news_cycle_isolation import link
    from tests.unit.test_news_date_isolation import incorrectly_dated
    from tests.unit.test_news_events import event
    from tests.unit.test_news_provider import prepare, run
    from tests.unit.test_news_review import review_for
    from tests.unit.test_news_wording_isolation import isolated
    from tests.unit.test_owned_product_report_phases import Harness


@pytest.mark.parametrize("cycle", [False, True])
def test_local_news_exclusion_continues_to_strategy_and_requested_language(
    cycle: bool,
) -> None:
    # Start one phase before the existing translated-report fixture. Keep
    # the saved original, admission, plan and post-news handoff unchanged.
    h = Harness(start="strategy", language=True, partial=True)
    h.final = h.state.checkpoint
    h.after_news = h.state.attempt
    initial = ProductAttempt.model_validate_json(
        h.captured.attempt.model_copy(
            update=dict(
                stages=(*h.captured.attempt.stages, h.plan.stages[-1]),
                expires_at=h.plan.deadline_at,
                execution_budget=h.plan.budget,
            )
        ).model_dump_json()
    )
    h.state = h.at(len(h.final.completed) - 1, initial)
    h.product = replace(h.product, attempt=initial)
    assert h.state.checkpoint.next_phase == "news"
    client, transport, ledger, recorder, records = prepare()
    source = records[0]
    wording, _ = isolated(records)
    kept = tuple(event(source, event_id=f"item-{n}") for n in range(9))
    rows = (*kept, wording.events[1])
    if cycle:
        dated, _ = incorrectly_dated(records)
        rows = (
            link(source, "a", "b"),
            link(source, "b", "a"),
            *kept[:6],
            wording.events[1],
            *kept[6:],
            dated.events[1],
        )
    draft = NewsEventDraft(events=rows, limitations=wording.limitations)
    review = review_for(records, draft.model_copy(update={"events": kept}))
    transport.outputs = draft, review

    async def publish(*args: object, **kwargs: object) -> PublishedNewsPhase:
        h.check()
        reviewed = run(client, records)
        assert reviewed.draft == draft and reviewed.reviewable_events == kept
        assert reviewed.excluded_candidate_count == (4 if cycle else 1)
        assert tuple(d.event_id for d in reviewed.review.decisions) == tuple(
            e.event_id for e in kept
        )
        return await h.publish_news(*args, **kwargs)

    h.news.execute.side_effect = publish
    # The real completion predicate is covered by test_event_semantic_completion.
    # This harness simulates that terminal conflict, never an extra paid retry.
    with pytest.raises(PersistenceConflictError):
        asyncio.run(h.run_report())
    assert [k for k in h.calls if k in {"news", "analyze", "translate", "finish"}] == [
        "news",
        "analyze",
        "translate",
        "finish",
    ]
    assert len(transport.requests) == 2
    assert recorder.events.count("invoked:extraction") == 1
    assert recorder.events.count("invoked:synthesis") == 1
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert ledger.spent == 880
    assert h.state.attempt.original == initial.original
    assert h.state.checkpoint.next_phase is None and h.success == 0
    assert all(row.state == "settled" for row in h.state.attempt.stages)
    h.generate.assert_not_awaited()
    h.translation.assert_awaited_once()
