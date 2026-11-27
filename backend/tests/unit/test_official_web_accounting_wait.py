"""Finite waits, claimed-before-I/O history and no invented fee resolution."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
    WebAccountingLookup,
    WebAccountingReference,
)

NOW = datetime(2026, 11, 4, tzinfo=UTC)


def waiting() -> OfficialWebAccountingWait:
    return OfficialWebAccountingWait(
        owner_user_id=UUID(int=1),
        request_id=UUID(int=2),
        request_sha256="1" * 64,
        plan_sha256="2" * 64,
        checkpoint_sha256="3" * 64,
        news_run_id=UUID(int=3),
        news_collection_sha256="4" * 64,
        sources=(
            WebAccountingReference(
                operation_id=UUID(int=4),
                binding_sha256="5" * 64,
                content_sha256="6" * 64,
                endpoint="search",
            ),
            WebAccountingReference(
                operation_id=UUID(int=5),
                binding_sha256="7" * 64,
                content_sha256="8" * 64,
                endpoint="extract",
            ),
        ),
        opened_at=NOW,
        deadline_at=NOW + timedelta(minutes=30),
    )


def lookup(
    number: int, seconds: int, *, matched: tuple[UUID, ...] = ()
) -> WebAccountingLookup:
    return WebAccountingLookup(
        ordinal=number,
        lookup_id=UUID(int=number + 10),
        worker_id=UUID(int=number + 20),
        claimed_at=NOW + timedelta(seconds=seconds),
        lease_expires_at=NOW + timedelta(seconds=seconds + 120),
        finished_at=NOW + timedelta(seconds=seconds + 1),
        outcome="matched" if matched else "missing",
        log_response_sha256="9" * 64 if matched else None,
        matched_operations=matched,
    )


def with_lookups(
    value: OfficialWebAccountingWait, rows: tuple[WebAccountingLookup, ...]
) -> OfficialWebAccountingWait:
    return OfficialWebAccountingWait.model_validate(
        {**value.model_dump(), "lookups": rows}
    )


def test_late_receipts_close_same_request_without_changing_original_deadline() -> None:
    initial = waiting()
    first = with_lookups(initial, (lookup(1, 0),))
    second = with_lookups(
        first, first.lookups + (lookup(2, 301, matched=(UUID(int=4),)),)
    )
    last = with_lookups(
        second, second.lookups + (lookup(3, 900, matched=(UUID(int=5),)),)
    )
    done = OfficialWebAccountingWait.model_validate(
        {
            **last.model_dump(),
            "closed_at": NOW + timedelta(seconds=902),
            "close_reason": "ready",
        }
    )
    for before, after in (
        (initial, first),
        (first, second),
        (second, last),
        (last, done),
    ):
        after.require_continuation(before)
        assert after.context == initial.context
        assert after.deadline_at == initial.deadline_at
        assert after.sources == initial.sources
    assert done.next_lookup_at is None
    assert done.model_validate_json(done.model_dump_json()) == done
    data = done.model_dump()
    assert (
        not {
            "credential_digest",
            "api_key",
            "held_usd_nano",
            "actual_usd_nano",
            "successful_report",
            "sha256",
            "next_lookup_at",
        }
        & data.keys()
    )


def test_unacknowledged_lookup_consumes_slot_and_cannot_be_reissued() -> None:
    value = waiting()
    started = lookup(1, 0).model_copy(update={"finished_at": None, "outcome": None})
    active = with_lookups(value, (started,))
    assert active.next_lookup_at is None
    assert active.model_validate_json(active.model_dump_json()) == active
    with pytest.raises(ValueError):
        with_lookups(active, active.lookups + (lookup(2, 301),))
    abandoned = WebAccountingLookup.model_validate(
        {
            **started.model_dump(),
            "finished_at": NOW + timedelta(seconds=120),
            "outcome": "abandoned",
        }
    )
    recovered = with_lookups(active, (abandoned,))
    recovered.require_continuation(active)
    assert recovered.next_lookup_at == NOW + timedelta(seconds=420)
    with pytest.raises(ValueError):
        WebAccountingLookup.model_validate(
            {**abandoned.model_dump(), "finished_at": NOW + timedelta(seconds=119)}
        )


@pytest.mark.parametrize(
    "version", ["official-web-accounting-wait-v2", "reviewed-event-accounting-wait-v2"]
)
def test_new_plan_can_claim_fourth_lookup_at_40_minutes(version: str) -> None:
    value = OfficialWebAccountingWait.model_validate(
        {
            **waiting().model_dump(),
            "version": version,
            "deadline_at": NOW + timedelta(minutes=42),
        }
    )
    assert value.policy == "official-web-accounting-wait-v2"
    assert value.after_event_review == version.startswith("reviewed-event-")
    for ordinal, seconds in enumerate((0, 900, 1500, 2400), 1):
        assert value.next_lookup_at == NOW + timedelta(seconds=seconds)
        # Read the committed capsule back before each claim, as on worker restart.
        original = OfficialWebAccountingWait.model_validate_json(
            value.model_dump_json()
        )
        matched = (UUID(int=4), UUID(int=5)) if ordinal == 4 else ()
        value = with_lookups(
            original, original.lookups + (lookup(ordinal, seconds, matched=matched),)
        )
        value.require_continuation(original)
    done = OfficialWebAccountingWait.model_validate(
        {
            **value.model_dump(),
            "closed_at": NOW + timedelta(seconds=2402),
            "close_reason": "ready",
        }
    )
    done.require_continuation(value)
    assert done.next_lookup_at is None


def test_late_policy_does_not_extend_original_deadlines_or_retime_old_waits() -> None:
    old = waiting()
    shorter = OfficialWebAccountingWait.model_validate(
        {**old.model_dump(), "version": "official-web-accounting-wait-v2"}
    )
    with pytest.raises(ValueError, match="original scope"):
        shorter.require_continuation(old)
    for ordinal, seconds in enumerate((0, 900, 1500), 1):
        shorter = with_lookups(shorter, shorter.lookups + (lookup(ordinal, seconds),))
    assert shorter.next_lookup_at is None
    with pytest.raises(ValueError):
        with_lookups(shorter, shorter.lookups + (lookup(4, 2400),))
    for version, minutes in ((old.version, 31), (shorter.version, 43)):
        with pytest.raises(ValueError, match="deadline"):
            OfficialWebAccountingWait.model_validate(
                {
                    **old.model_dump(),
                    "version": version,
                    "deadline_at": NOW + timedelta(minutes=minutes),
                }
            )


def test_delayed_restart_does_not_catch_up_with_a_burst_of_reads() -> None:
    late_first = lookup(1, 1000)
    value = with_lookups(waiting(), (late_first,))
    assert value.next_lookup_at == NOW + timedelta(seconds=1301)
    with pytest.raises(ValueError):
        with_lookups(value, value.lookups + (lookup(2, 1002),))
    value = with_lookups(value, value.lookups + (lookup(2, 1301),))
    value = with_lookups(value, value.lookups + (lookup(3, 1602),))
    assert value.next_lookup_at is None


def test_missing_all_receipts_exhausts_four_reads_without_claiming_ready() -> None:
    value = waiting()
    for index, seconds in enumerate((0, 301, 900, 1500), 1):
        after = with_lookups(value, value.lookups + (lookup(index, seconds),))
        after.require_continuation(value)
        value = after
    assert value.next_lookup_at is None
    assert value.close_reason is None
    with pytest.raises(ValueError):
        OfficialWebAccountingWait.model_validate(
            {
                **value.model_dump(),
                "closed_at": NOW + timedelta(seconds=1502),
                "close_reason": "ready",
            }
        )
    expired = OfficialWebAccountingWait.model_validate(
        {
            **value.model_dump(),
            "closed_at": NOW + timedelta(minutes=30),
            "close_reason": "expired",
        }
    )
    expired.require_continuation(value)
    assert expired.next_lookup_at is None


@pytest.mark.parametrize("reason", ["ready", "cancelled", "expired", "unavailable"])
def test_wait_closure_cannot_erase_an_in_flight_lookup(reason: str) -> None:
    pending = with_lookups(
        waiting(),
        (lookup(1, 0).model_copy(update={"finished_at": None, "outcome": None}),),
    )
    with pytest.raises(ValueError):
        OfficialWebAccountingWait.model_validate(
            {
                **pending.model_dump(),
                "closed_at": pending.deadline_at,
                "close_reason": reason,
            }
        )


@pytest.mark.parametrize("reason", ["cancelled", "expired", "unavailable"])
def test_ended_wait_cannot_reset_deadline_or_reopen(reason: str) -> None:
    value = waiting()
    ended = OfficialWebAccountingWait.model_validate(
        {**value.model_dump(), "closed_at": value.deadline_at, "close_reason": reason}
    )
    ended.require_continuation(value)
    ended.require_continuation(ended)
    with pytest.raises(ValueError):
        value.require_continuation(ended)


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
        "deadline_at",
    ],
)
def test_continuation_cannot_rebind_request_content_or_clock(field: str) -> None:
    original = waiting()
    data = original.model_dump()
    old = data[field]
    data[field] = (
        UUID(int=98)
        if isinstance(old, UUID)
        else old - timedelta(seconds=1)
        if isinstance(old, datetime)
        else "a" * 64
    )
    candidate = OfficialWebAccountingWait.model_validate(data)
    with pytest.raises(ValueError):
        candidate.require_continuation(original)


def test_ready_requires_both_exact_operations_and_a_predeadline_result() -> None:
    value = with_lookups(waiting(), (lookup(1, 0, matched=(UUID(int=4),)),))
    with pytest.raises(ValueError):
        OfficialWebAccountingWait.model_validate(
            {
                **value.model_dump(),
                "closed_at": NOW + timedelta(seconds=2),
                "close_reason": "ready",
            }
        )
    with pytest.raises(ValueError):
        with_lookups(waiting(), (lookup(1, 0, matched=(UUID(int=99),)),))
    both = with_lookups(waiting(), (lookup(1, 0, matched=(UUID(int=4), UUID(int=5))),))
    with pytest.raises(ValueError):
        OfficialWebAccountingWait.model_validate(
            {
                **both.model_dump(),
                "closed_at": both.deadline_at,
                "close_reason": "ready",
            }
        )


def test_receipt_and_claim_identity_are_append_only() -> None:
    old = with_lookups(waiting(), (lookup(1, 0),))
    changed = with_lookups(old, (lookup(1, 0, matched=(UUID(int=4),)),))
    with pytest.raises(ValueError):
        changed.require_continuation(old)
    pending = with_lookups(
        waiting(),
        (lookup(1, 0).model_copy(update={"finished_at": None, "outcome": None}),),
    )
    claim = pending.lookups[0].model_copy(update={"worker_id": UUID(int=99)})
    with pytest.raises(ValueError):
        with_lookups(pending, (claim,)).require_continuation(pending)
