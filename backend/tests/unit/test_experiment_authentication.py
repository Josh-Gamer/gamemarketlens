"""One independent business operation per authentication lifecycle."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_authentication as auth
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.research_risk import Dependency

if TYPE_CHECKING:
    from test_experiment_availability import END, NOW, fixture, register
    from test_experiment_capabilities import exposure
else:
    from tests.unit.test_experiment_availability import END, NOW, fixture, register
    from tests.unit.test_experiment_capabilities import exposure

PATH: tuple[auth.Phase, ...] = (
    "reserved",
    "issuing",
    "granted",
    "validating",
    "validated",
    "querying",
    "observed",
    "revoking",
    "closed",
)


def mandate(version: int, review: Review) -> auth.Mandate:
    return auth.Mandate(
        binding=fixture("profile", version, "success").binding,
        admission=review.authority,
        review=review.key,
        ticket=digest(["ticket", version]),
        opens=NOW,
        until=END,
        cleanup_seconds=3,
        quota=digest(["quota", version]),
    )


def simulate(
    book: auth.Journal,
    ticket: auth.Mandate,
    review: Review,
    *stages: auth.Phase,
    at: datetime = NOW,
    head: str | None = None,
    remaining: int = 4,
) -> auth.Journal:
    op = ticket.binding.operation
    for phase in stages:
        expires = END if phase in ("granted", "validated") else None
        event = auth.Event(
            operation=op,
            mandate=ticket.key,
            phase=phase,
            at=at,
            receipt=digest([op, phase]),
            valid_until=expires,
        )
        book = auth.transition(
            auth.Journal.model_validate_json(book.model_dump_json()),
            ticket,
            event,
            previous=head or book.key,
            expected=ticket.key,
            review=review,
            ceiling=25,
            remaining=remaining,
        )
    return book


def empty() -> auth.Journal:
    return auth.Journal(application=digest("shared"), events=())


def test_reserved_before_network_and_no_concurrent_or_duplicate_issue() -> None:
    review = register()
    first = mandate(1, review)
    second = mandate(2, review)
    saved = simulate(empty(), first, review, "reserved")
    with pytest.raises(PermissionError):
        simulate(saved, second, review, "reserved", head=empty().key)
    with pytest.raises(PermissionError):
        simulate(saved, second, review, "reserved")
    with pytest.raises(PermissionError):
        simulate(saved, second, review, "issuing")
    stopped = simulate(saved, first, review, "cancelled")
    assert [e.phase for e in stopped.events] == ["reserved", "cancelled"]
    assert len(simulate(stopped, second, review, *PATH).events) == 11
    with pytest.raises(PermissionError):
        simulate(stopped, first, review, "reserved")
    with pytest.raises(PermissionError):
        simulate(empty(), first, review, "reserved", remaining=3)


@pytest.mark.parametrize("cut", (2, 3, 4, 6, 8))
def test_unobserved_phase_keeps_original_receipts_and_stops_new_worker(
    cut: int,
) -> None:
    review = register()
    first = mandate(1, review)
    next_job = mandate(2, review)
    prior = simulate(empty(), first, review, *PATH[:cut])
    # No inference of non-issuance, validation, query or cleanup on restart.
    with pytest.raises(PermissionError):
        simulate(prior, next_job, review, "reserved")
    book = simulate(prior, first, review, "unknown", at=END)
    assert book.events[:-1] == prior.events
    assert book.events[-1].phase == "unknown"
    with pytest.raises(PermissionError):
        simulate(book, next_job, review, "reserved", at=END)
    with pytest.raises(PermissionError):
        simulate(prior, first, review, PATH[cut - 1])


def test_only_independent_fact_allows_a_different_new_operation() -> None:
    review = register()
    first = mandate(1, review)
    book = simulate(empty(), first, review, "reserved", "issuing", "unknown")
    with pytest.raises(PermissionError):
        simulate(book, mandate(2, review), review, "reserved")
    affected = exposure(
        Dependency(resource="application", identity=book.application),
        Dependency(resource="operation", identity=first.binding.operation),
    ).model_copy(update={"event": book.events[-1].receipt})
    held = review.model_copy(update={"exposures": (affected,)})
    with pytest.raises(PermissionError):
        simulate(book, mandate(2, held), held, "reserved")
    # External independent non-egress evidence in this synthetic scenario only.
    finding = affected.model_copy(
        update={"resolution": "not-occurred", "finding": digest("no egress")}
    )
    released = review.model_copy(update={"exposures": (finding,)})
    with pytest.raises(PermissionError):
        simulate(book, mandate(1, released), released, "reserved")
    fresh = mandate(2, released)
    settled = simulate(book, fresh, released, *PATH)
    assert settled.events[:3] == book.events
    assert sum(e.phase == "querying" for e in settled.events) == 1
    # Removing the finding must block the next worker even after a success.
    with pytest.raises(PermissionError):
        simulate(settled, mandate(3, review), review, "reserved")
    stopped = simulate(
        settled, mandate(3, released), released, "reserved", "issuing", "unknown"
    )
    with pytest.raises(PermissionError):
        simulate(stopped, mandate(4, released), released, "reserved")


def test_validation_failure_and_revocation_ambiguity() -> None:
    review = register()
    ticket = mandate(1, review)
    pending = simulate(empty(), ticket, review, *PATH[:4], "cleanup")
    with pytest.raises(PermissionError):
        simulate(pending, ticket, review, "querying")
    with pytest.raises(PermissionError):
        simulate(pending, ticket, review, "revoking", remaining=0)
    revoke = simulate(pending, ticket, review, "revoking", remaining=1)
    ambiguous = simulate(revoke, ticket, review, "unknown")
    with pytest.raises(PermissionError):
        simulate(ambiguous, ticket, review, "revoking")
    with pytest.raises(PermissionError):
        simulate(ambiguous, mandate(2, review), review, "reserved")
    assert not any(e.phase == "querying" for e in ambiguous.events)
    denied = simulate(empty(), ticket, review, "reserved", "issuing", "rejected")
    with pytest.raises(PermissionError):
        simulate(denied, ticket, review, "granted")


def test_capacity_and_authority_must_cover_cleanup() -> None:
    original = register()
    assert original.capacity
    expires = NOW + timedelta(seconds=3)
    expiring = original.capacity.model_copy(update={"expires": expires})
    for review in (
        original.model_copy(update={"expires": expires}),
        original.model_copy(update={"capacity": expiring}),
    ):
        with pytest.raises(PermissionError):
            simulate(empty(), mandate(1, review), review, "reserved")


def test_revoked_or_expiring_turn_preserves_time_for_cleanup() -> None:
    # Cleanup stays within the original separate reservation.
    review = register()
    ticket = mandate(1, review)
    pending = simulate(empty(), ticket, review, *PATH[:5])
    revoked = review.model_copy(update={"authority": digest("changed")})
    with pytest.raises(ValueError):
        simulate(pending, ticket, revoked, "querying")
    late = END - timedelta(seconds=2)
    with pytest.raises(PermissionError):
        simulate(pending, ticket, review, "querying", at=late)
    closed = simulate(
        pending, ticket, revoked, "cleanup", "revoking", "closed", at=late
    )
    assert closed.events[-1].phase == "closed"
