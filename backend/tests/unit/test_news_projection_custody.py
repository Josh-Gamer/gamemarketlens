"""Safe C persistence representation; ordinary omissions retain other evidence."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.news_collection_completion import (
    NewsProjectionOutcome,
    verify_news_absence,
)
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)

if TYPE_CHECKING:
    from test_news_collection_completion import FINISHED, inventory, observed, snapshot
else:
    from tests.unit.test_news_collection_completion import (
        FINISHED,
        inventory,
        observed,
        snapshot,
    )


@pytest.mark.parametrize("ongoing", [False, True])
@pytest.mark.parametrize("feed", ["permitted", "unpermitted", "empty"])
def test_exact_inventory_and_receipt_parity(ongoing: bool, feed: str) -> None:
    _, plan, _ = inventory(ongoing=ongoing)
    source = plan.sources[0]
    saved = snapshot(
        source,
        feed=source.feed_names[0]
        if feed == "permitted"
        else None
        if feed == "empty"
        else "private",
    )
    retained = RetainedNewsProjection.capture(source, saved, now=FINISHED)
    assert len(retained.items) == (feed == "permitted")
    assert len(retained.withheld) == (feed == "unpermitted")
    if feed == "unpermitted":
        assert saved.items[0].title not in retained.model_dump_json()
        assert saved.items[0].excerpt not in retained.model_dump_json()
        assert saved.items[0].url not in retained.model_dump_json()
    prior = observed(source, size=saved.response_bytes).advance("settled", FINISHED)
    assert retained.classify(prior, source, now=FINISHED) == prior.project(
        source, saved, FINISHED
    )


def test_single_source_failure_keeps_other_substantive_evidence() -> None:
    parent, plan, attempt = inventory()
    first, second = plan.sources
    saved = snapshot(second, feed=second.feed_names[0])
    retained = RetainedNewsProjection.capture(second, saved, now=FINISHED)
    receipts = (
        observed(first, status=503)
        .advance("settled", FINISHED)
        .fail("news_upstream", FINISHED),
        retained.classify(
            observed(second, size=saved.response_bytes).advance("settled", FINISHED),
            second,
            now=FINISHED,
        ),
    )
    assert isinstance(receipts[1].outcome, NewsProjectionOutcome)
    assert receipts[1].outcome.permitted_items == 1
    with pytest.raises(ValueError):
        verify_news_absence(parent, plan, attempt, receipts, now=FINISHED)


@pytest.mark.parametrize(
    "change", ["missing", "duplicate", "foreign", "future", "expired", "hash"]
)
def test_custody_changes_refuse_instead_of_silently_zeroing(change: str) -> None:
    _, plan, _ = inventory()
    source = plan.sources[0]
    saved = snapshot(source, feed=source.feed_names[0])
    retained = RetainedNewsProjection.capture(source, saved, now=FINISHED)
    data = retained.model_dump(mode="json")
    if change == "missing":
        data["items"] = []
    elif change == "duplicate":
        data["items"] += data["items"]
    elif change == "foreign":
        data["request"]["steam_app_id"] += 1
    elif change == "future":
        data["retrieved_at"] = (FINISHED + timedelta(seconds=1)).isoformat()
    elif change == "hash":
        data["items"][0]["excerpt_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        result = RetainedNewsProjection.model_validate(data)
        until = source.permission.retention_until if change == "expired" else FINISHED
        assert until is not None
        result.require_source(source, now=until)


def test_execution_expiry_does_not_expire_saved_custody() -> None:
    _, plan, _ = inventory()
    source = plan.sources[0]
    saved = snapshot(source, feed=source.feed_names[0])
    retained = RetainedNewsProjection.capture(source, saved, now=FINISHED)
    assert source.permission.expires_at is not None
    retained.require_source(
        source, now=source.permission.expires_at + timedelta(seconds=1)
    )
