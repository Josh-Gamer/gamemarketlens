"""Continuing PAYGO preserves historical grants, pending calls and money risk."""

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
    ContinuingWebAllowancePolicy,
    WebAllowance,
    WebAllowancePolicy,
    allowance_usage,
    parse_allowance,
    require_allowance,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_allowance import policy as finite_policy
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_allowance import policy as finite_policy
    from tests.unit.test_official_web_projection import NOW


def continuing(**changes: object) -> ContinuingWebAllowancePolicy:
    return ContinuingWebAllowancePolicy.model_validate(
        dict(
            revision=1,
            enabled=True,
            account_sha256="4" * 64,
            authority_sha256="d" * 64,
            starts_at=NOW - timedelta(days=365),
            verified_at=NOW - timedelta(days=365),
            allocated_credits=Decimal(2),
            request_limit=2,
        )
        | changes
    )


def call(selected: WebAllowance, number: int = 1) -> OfficialWebCollectionRecord:
    original = reserved()
    binding = original.binding.model_copy(
        update={
            "operation_id": UUID(int=number + 100),
            "owner_user_id": UUID(int=number),
            "supplier_quote": original.binding.supplier_quote.model_copy(
                update={"allowance_sha256": selected.sha256}
            ),
        }
    )
    return OfficialWebCollectionRecord(
        binding=binding, revision=1, state="reserved", updated_at=NOW
    )


def known(
    item: OfficialWebCollectionRecord,
    amount: str = "1",
    *,
    delay: timedelta = timedelta(0),
) -> OfficialWebCollectionRecord:
    stamp = NOW + delay
    return item.verify_credits(
        WebCreditEvidence(
            binding_sha256=item.binding.sha256,
            evidence_sha256="e" * 64,
            charged_credits=Decimal(amount),
            verified_at=stamp,
        ),
        stamp,
    )


def test_continuing_has_no_expiry_and_old_policy_stays_finite() -> None:
    selected = continuing()
    require_allowance(selected, call(selected), (), dispatch=False, now=NOW)
    assert "period_ends_at" not in selected.model_dump()
    assert parse_allowance(selected.model_dump_json()) == selected
    finite = finite_policy(
        period_starts_at=NOW - timedelta(days=2),
        verified_at=NOW - timedelta(days=2),
        period_ends_at=NOW - timedelta(days=1),
    )
    original = finite.model_dump_json()
    assert isinstance(parse_allowance(original), WebAllowancePolicy)
    assert parse_allowance(original).model_dump_json() == original
    assert parse_allowance(original).sha256 == finite.sha256
    with pytest.raises(ValueError, match="unavailable"):
        require_allowance(finite, call(finite), (), dispatch=False, now=NOW)
    assert finite.model_dump_json() == original


def test_new_policy_does_not_renew_old_quote_or_execution_deadline() -> None:
    selected = continuing()
    old = call(finite_policy())
    with pytest.raises(ValueError, match="unavailable"):
        require_allowance(selected, old, (old,), dispatch=True, now=NOW)
    candidate = call(selected)
    with pytest.raises(ValueError, match="unavailable"):
        require_allowance(
            selected,
            candidate,
            (candidate,),
            dispatch=True,
            now=candidate.binding.deadline_at,
        )


@pytest.mark.parametrize(
    "change",
    [
        {"enabled": False},
        {"verified_at": NOW + timedelta(seconds=1)},
        {
            "starts_at": NOW + timedelta(seconds=1),
            "verified_at": NOW + timedelta(seconds=1),
        },
        {"account_sha256": "c" * 64},
        {"revision": 2},
    ],
)
def test_revocation_future_authority_wrong_account_or_stale_quote_refuses(
    change: dict[str, object],
) -> None:
    candidate = call(continuing())
    with pytest.raises(ValueError, match="unavailable"):
        require_allowance(
            continuing(**change), candidate, (candidate,), dispatch=True, now=NOW
        )


@pytest.mark.parametrize("credits_known", [False, True])
def test_unfinished_call_never_ages_out_even_with_a_credit_receipt(
    credits_known: bool,
) -> None:
    selected = continuing()
    item = call(selected).dispatch(NOW)
    if credits_known:
        item = known(item)
    usage = allowance_usage(selected, (item,), now=NOW + timedelta(days=31))
    assert usage.requests == 1
    assert usage.held_credits + usage.spent_credits == 1
    assert item.actual_usd_nano is None and item.held_usd_nano == 100


def test_terminal_usage_ages_from_completion_and_credit_verification() -> None:
    selected = continuing()
    item = known(
        call(selected).dispatch(NOW).fail("web_timeout", NOW), delay=timedelta(days=2)
    )
    before = item.model_dump_json()
    occupied = allowance_usage(
        selected, (item,), now=NOW + timedelta(days=3, microseconds=-1)
    )
    expired = allowance_usage(selected, (item,), now=NOW + timedelta(days=3))
    assert occupied.requests == 1 and occupied.spent_credits == 1
    assert expired.requests == 0 and expired.spent_credits == 0
    assert item.model_dump_json() == before
    assert item.actual_usd_nano is None and item.held_usd_nano == 100


def test_terminal_unknown_credit_stays_held_across_new_policy_revisions() -> None:
    old = finite_policy()
    item = call(old).dispatch(NOW).fail("web_timeout", NOW)
    usage = allowance_usage(
        continuing(revision=4), (item,), now=NOW + timedelta(days=31)
    )
    assert usage.requests == 1 and usage.held_credits == 1
    assert item.credits is None and item.held_usd_nano == 100


def test_shared_accounts_and_zero_credit_calls_still_consume_request_capacity() -> None:
    selected = continuing(request_limit=1)
    item = known(call(selected).dispatch(NOW).fail("web_timeout", NOW), "0")
    with pytest.raises(ValueError, match="exhausted"):
        require_allowance(selected, call(selected, 2), (item,), dispatch=False, now=NOW)
    assert item.binding.owner_user_id != call(selected, 2).binding.owner_user_id


def test_historical_credit_overage_does_not_disappear_after_rolling_window() -> None:
    selected = continuing()
    item = known(call(selected).dispatch(NOW).fail("web_timeout", NOW), "1.25")
    usage = allowance_usage(selected, (item,), now=NOW + timedelta(days=31))
    assert usage.requests == 0 and usage.exceeded_quote


@pytest.mark.parametrize(
    "change",
    [{"period_ends_at": NOW}, {"window_seconds": 1}, {"billing_basis": "free"}],
)
def test_continuing_version_cannot_silently_reinterpret_a_finite_or_free_grant(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValueError):
        continuing(**change)
