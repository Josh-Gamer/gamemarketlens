"""Synthetic enrolled manifest, separate application lease and parent closure."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_turn as gate
from game_market_intel.services.experiment_archive_grant import project
from game_market_intel.services.experiment_availability import Review
from game_market_intel.services.lookup_snapshot import Manifest, Order
from game_market_intel.storage.postgresql.lookup_dispatch import EDGES

if TYPE_CHECKING:
    import test_experiment_lookup as lookup
    import test_experiment_quiescence as cuts
    from test_experiment_archive_grant import source
    from test_experiment_authentication import mandate as ticket
    from test_experiment_availability import NOW
    from test_experiment_turn import Memory
else:
    from tests.unit import test_experiment_lookup as lookup
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit.test_experiment_archive_grant import source
    from tests.unit.test_experiment_authentication import mandate as ticket
    from tests.unit.test_experiment_availability import NOW
    from tests.unit.test_experiment_turn import Memory


def test_sc128_migration_preserves_the_reviewed_transition_graph() -> None:
    from game_market_intel.services.experiment_authentication import _TRANSITIONS

    assert EDGES == _TRANSITIONS


def manifest(
    patch: pytest.MonkeyPatch,
    build: str,
    account: UUID,
    origin: UUID,
    executor: str,
    keeper: str,
    *,
    search_proof: str | None = None,
) -> tuple[Manifest, Review]:
    # Supply the actual fixture identifiers before constructing the approvals.
    event, view, proof = source(patch)
    legacy = project(event, view, proof, pinned=event.key).model_copy(
        update={
            "account": digest(str(account)),
            "ticket": digest(["source-permit", str(origin)]),
        }
    )
    members = cuts.fleet()
    first, second = members.members
    members = members.model_copy(
        update={
            "members": (first.model_copy(update={"deployment": digest(build)}), second)
        }
    )
    patch.setattr(cuts, "fleet", lambda: members)
    patch.setattr(lookup, "fleet", lambda: members)
    patch.setattr(
        lookup,
        "mandate",
        lambda v, r: ticket(v, r).model_copy(update={"cleanup_seconds": 4}),
    )
    worker, release = lookup.ready(
        archived=legacy, account=account, attributed=True, search_proof=search_proof
    )
    assignment = worker.turn.assignment
    decision = release.decision
    order = Order(
        request=uuid4(),
        origin=origin,
        owner_id=account,
        application=worker.turn.application,
        assignment=assignment.key,
        clearance=release.key,
        history=legacy.opening().key,
        operation=assignment.ticket.binding.operation,
        mandate=assignment.ticket.key,
        executor=executor,
        custodian=keeper,
        deployment=build,
        subject=decision.game,
        authorized=decision.approved,
        deadline=assignment.ticket.until,
        cleanup_seconds=assignment.ticket.cleanup_seconds,
    )
    return Manifest(order, assignment, release, uuid4()), worker.turn.review


def test_enrollment_cannot_move_to_another_order_or_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan, book = manifest(
        monkeypatch, "b" * 40, uuid4(), uuid4(), digest("live"), digest("cleanup")
    )
    plan.verify()
    plan.clearance.check(
        plan.clearance.baseline,
        plan.assignment.ticket,
        book,
        plan.order.authorized,
        25,
        4,
    )
    for key, value in (
        ("subject", 28),
        ("owner_id", uuid4()),
        ("origin", uuid4()),
        ("deployment", "a" * 40),
        ("deadline", plan.order.deadline + timedelta(seconds=1)),
        ("executor", plan.order.custodian),
        ("clearance", digest("other")),
        ("history", digest("other")),
    ):
        with pytest.raises(PermissionError):
            replace(plan, order=plan.order.model_copy(update={key: value})).verify()


def test_lease_charges_wait_before_egress(monkeypatch: pytest.MonkeyPatch) -> None:
    worker = Memory()
    ticket = worker.turn.assignment.ticket
    reserve = ticket.cleanup_seconds
    worker.change(source_end=NOW + timedelta(seconds=reserve))
    with pytest.raises(gate.Unconfirmed):
        worker.advance("reserved")
    worker.change(source_end=NOW + timedelta(seconds=reserve + 1))
    worker.advance("reserved")
    ticks = iter([0.0, 0.05, 1.1])
    monkeypatch.setattr(gate, "monotonic", lambda: next(ticks))
    with pytest.raises(gate.Unconfirmed):
        asyncio.run(
            worker.turn.perform(
                worker.state.key, "issuing", digest("first"), worker.send
            )
        )
    assert worker.sent == 0 and worker.state.journal.events[-1].phase == "issuing"
