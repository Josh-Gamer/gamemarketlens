"""Supplier quota is shared across users; it never substitutes for USD or rights."""

import json
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebCreditEvidence,
)
from game_market_intel.research_reports.official_web_allowance import (
    WebAllowancePolicy,
    allowance_usage,
    require_allowance,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_projection import NOW


def policy(**changes: object) -> WebAllowancePolicy:
    return WebAllowancePolicy.model_validate(
        dict(
            revision=1,
            enabled=True,
            account_sha256="4" * 64,
            authority_sha256="e" * 64,
            period_starts_at=NOW - timedelta(hours=1),
            period_ends_at=NOW + timedelta(days=1),
            verified_at=NOW,
            allocated_credits=Decimal(2),
            request_limit=3,
        )
        | changes
    )


def record(
    selected: WebAllowancePolicy, number: int = 1
) -> OfficialWebCollectionRecord:
    raw = reserved().model_dump(mode="json")
    raw["binding"]["owner_user_id"] = str(UUID(int=number))
    raw["binding"]["operation_id"] = str(UUID(int=number + 100))
    raw["binding"]["supplier_quote"]["allowance_sha256"] = selected.sha256
    return OfficialWebCollectionRecord.model_validate_json(json.dumps(raw))


def settle(
    item: OfficialWebCollectionRecord, amount: str
) -> OfficialWebCollectionRecord:
    return item.verify_credits(
        WebCreditEvidence(
            binding_sha256=item.binding.sha256,
            evidence_sha256="f" * 64,
            charged_credits=Decimal(amount),
            verified_at=NOW,
        ),
        NOW,
    )


def test_two_users_share_one_allocation_and_dispatch_counts_reservation_once() -> None:
    selected = policy()
    first, second, third = (record(selected, number) for number in (1, 2, 3))
    require_allowance(selected, first, (), dispatch=False, now=NOW)
    require_allowance(selected, second, (first,), dispatch=False, now=NOW)
    usage = require_allowance(selected, second, (first, second), dispatch=True, now=NOW)
    assert usage.requests == 1 and usage.held_credits == 1
    with pytest.raises(ValueError, match="exhausted"):
        require_allowance(selected, third, (first, second), dispatch=False, now=NOW)


@pytest.mark.parametrize("kind", ["unknown", "zero", "fractional", "overage"])
def test_content_failure_does_not_invent_credit_settlement(kind: str) -> None:
    selected = policy()
    item = record(selected).dispatch(NOW).fail("web_timeout", NOW)
    if kind != "unknown":
        item = settle(
            item, {"zero": "0", "fractional": "0.25", "overage": "1.25"}[kind]
        )
    usage = allowance_usage(selected, (item,), now=NOW)
    assert usage.requests == 1
    assert usage.held_credits == (1 if kind == "unknown" else 0)
    assert usage.exceeded_quote is (kind == "overage")
    assert item.actual_usd_nano is None and item.held_usd_nano == 100
    if kind == "overage":
        with pytest.raises(ValueError, match="review"):
            require_allowance(
                selected, record(selected, 2), (item,), dispatch=False, now=NOW
            )


def test_zero_credits_still_consume_request_limit() -> None:
    selected = policy(request_limit=1)
    item = settle(record(selected).dispatch(NOW), "0")
    with pytest.raises(ValueError, match="exhausted"):
        require_allowance(
            selected, record(selected, 2), (item,), dispatch=False, now=NOW
        )


def test_released_unsent_call_frees_quota_without_removing_history() -> None:
    selected = policy(allocated_credits=Decimal(1))
    item = record(selected).release("source_queue_busy", NOW)
    before = item.model_dump_json()
    usage = require_allowance(
        selected, record(selected, 2), (item,), dispatch=False, now=NOW
    )
    assert usage.requests == 0 and usage.held_credits == 0
    assert item.model_dump_json() == before


def test_revision_keeps_prior_usage_and_requires_new_quote_for_dispatch() -> None:
    old = policy()
    item = record(old)
    revised = policy(revision=2, authority_sha256="d" * 64)
    with pytest.raises(ValueError, match="unavailable"):
        require_allowance(revised, item, (item,), dispatch=True, now=NOW)
    assert allowance_usage(revised, (item,), now=NOW).held_credits == 1


def test_supplier_rollover_preserves_unknown_holds_but_not_old_known_usage() -> None:
    old = policy()
    unknown = record(old).dispatch(NOW)
    paid = settle(record(old, 2).dispatch(NOW), "0.5")
    next_start = old.period_ends_at
    revised = policy(
        revision=2,
        period_starts_at=next_start,
        period_ends_at=next_start + timedelta(days=1),
        verified_at=next_start,
    )
    usage = allowance_usage(revised, (unknown, paid), now=next_start)
    assert usage.requests == 1 and usage.held_credits == 1
    assert usage.spent_credits == 0
    assert unknown.credits is None


@pytest.mark.parametrize(
    "change",
    [
        {"enabled": False},
        {"verified_at": NOW + timedelta(seconds=1)},
        {"period_ends_at": NOW},
        {"account_sha256": "c" * 64},
    ],
)
def test_inactive_stale_or_other_supplier_authority_refuses(
    change: dict[str, object],
) -> None:
    original = policy()
    with pytest.raises(ValueError):
        selected = policy(**change)
        require_allowance(selected, record(original), (), dispatch=False, now=NOW)


def test_duplicate_future_or_wrong_dispatch_inventory_refuses() -> None:
    selected = policy()
    item = record(selected)
    with pytest.raises(ValueError, match="duplicated"):
        allowance_usage(selected, (item, item), now=NOW)
    with pytest.raises(ValueError, match="future"):
        allowance_usage(selected, (item,), now=NOW - timedelta(seconds=1))
    with pytest.raises(ValueError, match="dispatch state"):
        require_allowance(selected, item, (), dispatch=True, now=NOW)
    with pytest.raises(ValueError, match="dispatch state"):
        require_allowance(selected, item, (item,), dispatch=False, now=NOW)
