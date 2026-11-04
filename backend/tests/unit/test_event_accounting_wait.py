"""Delayed usage keeps saved sources, fixed clocks and unknown money intact."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.event_accounting_wait import (
    prepare_event_accounting_wait,
    require_event_accounting_custody,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
)

if TYPE_CHECKING:
    from test_automatic_official_web_search import case
    from test_event_model_input import acquire, prepared, verified
    from test_official_web_page_permission import permission
    from test_owned_official_web import Probe
else:
    from tests.unit.test_automatic_official_web_search import case
    from tests.unit.test_event_model_input import acquire, prepared, verified
    from tests.unit.test_official_web_page_permission import permission
    from tests.unit.test_owned_official_web import Probe


class ReceiptProbe(Probe):
    async def handle(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle(request)
        body = response.json()
        body["request_id"] = "synthetic-" + request.url.path.strip("/")
        return httpx.Response(response.status_code, json=body)


def probe(*, assessed_budget: bool = False) -> ReceiptProbe:
    return ReceiptProbe(
        case(
            assessed_budget=assessed_budget,
            accounting_wait=True,
            page_permission=permission(retention_until=None),
        )
    )


def test_wait_seals_both_sources_and_preserves_fees_root_and_model_stop() -> None:
    source = probe()
    collected = acquire(source)
    value = prepared(source, collected, usable=True)
    before = (
        source.attempt.model_dump_json(),
        source.checkpoint.model_dump_json(),
        source.captured.original_bytes,
        tuple(row.model_dump_json() for row in value.web),
    )
    waiting = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, value, now=source.now()
    )
    assert waiting is not None
    assert waiting.context == source.worker.product
    assert len(waiting.sources) == 2
    assert waiting.deadline_at == source.now() + timedelta(seconds=1800)
    assert waiting.deadline_at + timedelta(seconds=630) <= value.scope.phase_deadline_at
    assert waiting.lookups == () and waiting.closed_at is None
    assert len(source.calls) == 2
    assert before == (
        source.attempt.model_dump_json(),
        source.checkpoint.model_dump_json(),
        source.captured.original_bytes,
        tuple(row.model_dump_json() for row in value.web),
    )
    assert sum(row.held_usd_nano for row in value.web) == 300
    assert all(row.actual_usd_nano is None for row in value.web)
    require_event_accounting_custody(waiting, value, now=source.now())
    with pytest.raises(ValueError, match="fee recovery"):
        value.model_binding(UUID(int=703), now=source.now())


def test_late_accounting_changes_no_content_seal_or_source_clock() -> None:
    source = probe()
    collected = acquire(source)
    value = prepared(source, collected)
    waiting = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, value, now=source.now()
    )
    assert waiting is not None
    source.seconds = 950
    settled = prepared(
        source,
        replace(
            collected,
            search=verified(collected.search),
            extraction=verified(collected.extraction),
        ),
    )
    require_event_accounting_custody(waiting, settled, now=source.now())
    settled.require_model_wait(source.now())
    assert settled.scope == value.scope and settled.records == value.records
    assert all(row.binding.deadline_at < source.now() for row in settled.web)
    assert len(source.calls) == 2
    # This helper proves only custody; no lookup acknowledgement or SQL posting.
    assert waiting.closed_at is None and waiting.lookups == ()


def test_only_still_unknown_operation_is_scheduled_and_all_settled_skips_wait() -> None:
    source = probe()
    collected = acquire(source)
    one = prepared(source, replace(collected, search=verified(collected.search)))
    waiting = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, one, now=source.now()
    )
    assert waiting is not None
    assert [row.endpoint for row in waiting.sources] == ["extract"]
    done = prepared(
        source,
        replace(
            collected,
            search=verified(collected.search),
            extraction=verified(collected.extraction),
        ),
    )
    assert (
        prepare_event_accounting_wait(
            source.captured, source.quote, source.checkpoint, done, now=source.now()
        )
        is None
    )


def test_old_plan_cannot_acquire_a_new_waiting_window() -> None:
    source = ReceiptProbe(case(page_permission=permission(retention_until=None)))
    value = prepared(source, acquire(source))
    with pytest.raises(ValueError, match="opted-in"):
        prepare_event_accounting_wait(
            source.captured, source.quote, source.checkpoint, value, now=source.now()
        )


def test_missing_response_identity_is_not_polled_or_marked_zero() -> None:
    source = Probe(
        case(accounting_wait=True, page_permission=permission(retention_until=None))
    )
    value = prepared(source, acquire(source))
    with pytest.raises(WebLogUnavailable):
        prepare_event_accounting_wait(
            source.captured, source.quote, source.checkpoint, value, now=source.now()
        )
    assert all(
        row.actual_usd_nano is None and row.held_usd_nano > 0 for row in value.web
    )
    assert len(source.calls) == 2


def test_waiting_cannot_consume_model_queue_or_completion_headroom() -> None:
    source = probe()
    value = prepared(source, acquire(source))
    at_limit = value.scope.phase_deadline_at - timedelta(seconds=630)
    with pytest.raises(ValueError, match="headroom"):
        prepare_event_accounting_wait(
            source.captured, source.quote, source.checkpoint, value, now=at_limit
        )


@pytest.mark.parametrize(
    "field",
    [
        "owner_user_id",
        "request_id",
        "request_sha256",
        "plan_sha256",
        "checkpoint_sha256",
        "news_run_id",
        "news_collection_sha256",
    ],
)
def test_changed_wait_identity_or_retained_journal_is_refused(field: str) -> None:
    source = probe()
    value = prepared(source, acquire(source))
    waiting = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, value, now=source.now()
    )
    assert waiting is not None
    data = waiting.model_dump()
    data[field] = "f" * 64 if field.endswith("sha256") else UUID(int=994)
    changed = OfficialWebAccountingWait.model_validate(data)
    with pytest.raises(ValueError, match="retained C"):
        require_event_accounting_custody(changed, value, now=source.now())


@pytest.mark.parametrize("field", ["binding_sha256", "content_sha256", "endpoint"])
def test_source_reference_cannot_be_replaced_on_recovery(field: str) -> None:
    source = probe()
    collected = acquire(source)
    value = prepared(source, replace(collected, search=verified(collected.search)))
    waiting = prepare_event_accounting_wait(
        source.captured, source.quote, source.checkpoint, value, now=source.now()
    )
    assert waiting is not None
    data = waiting.model_dump()
    data["sources"][0][field] = "search" if field == "endpoint" else "f" * 64
    changed = OfficialWebAccountingWait.model_validate(data)
    with pytest.raises(ValueError, match="retained C"):
        require_event_accounting_custody(changed, value, now=source.now())
