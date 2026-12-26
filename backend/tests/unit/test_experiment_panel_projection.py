"""Two synthetic SC161 lanes only, without runtime access or paid votes."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_markers import (
    markers,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import (
    CitedPanel,
)
from game_market_intel.services import experiment_review
from game_market_intel.services.experiment_panel_projection import (
    Lane,
    _rights,
    project_panel,
    projection_pin,
)
from game_market_intel.services.experiment_sealed_projection import project

if TYPE_CHECKING:
    from test_experiment_cited_panel import roster
else:
    from tests.unit.test_experiment_cited_panel import roster


@dataclass(frozen=True, repr=False)
class Projection:
    previous: CitedPanel
    registration: Registration
    lanes: tuple[Lane, Lane]
    heads: tuple[str, str]
    signatures: tuple[str, str]
    withdrawn: datetime
    opened: datetime

    @property
    def pin(self) -> str:
        return projection_pin(
            self.previous, self.registration, self.lanes, withdrawn=self.withdrawn
        )

    def build(
        self, *, expected: str | None = None, at: datetime | None = None
    ) -> CitedPanel:
        return project_panel(
            self.previous,
            self.registration,
            self.lanes,
            expected=self.pin if expected is None else expected,
            heads=self.heads,
            signatures=self.signatures,
            withdrawn=self.withdrawn,
            opened=self.opened,
            at=at or self.opened,
        )


DOMAINS = {
    experiment_review.protocol(linked=True): "sealed-panel-r2",
    COMBINED: "sealed-panel-r3",
    ORDERED: "sealed-panel-r4",
}


@pytest.fixture(scope="module", params=tuple(DOMAINS), ids=["R2", "R3", "R4"])
def sample(request: pytest.FixtureRequest) -> Projection:
    with pytest.MonkeyPatch.context() as mp:
        previous = roster(mp)
    old = previous.registration
    assert old.continuation is not None
    opens = old.order.closes + timedelta(hours=1)
    closes = opens + timedelta(seconds=old.order.rules.max_seconds)
    targets = tuple(t.model_copy(update={"sample": uuid4()}) for t in old.targets)
    rules = old.order.rules.model_copy(
        update={"study": uuid4(), "review_protocol": request.param}
    )
    order = old.order.model_copy(
        update=dict(
            opens=opens,
            closes=closes,
            approval=digest([request.param, "admission"]),
            rules=rules,
            selections=tuple(
                p.model_copy(
                    update=dict(
                        sample=t.sample,
                        target=t.key,
                        evidence_rights=digest(["renewed", t.key]),
                    )
                )
                for p, t in zip(old.order.selections, targets, strict=True)
            ),
        )
    )
    registration = old.model_copy(
        update=dict(
            targets=targets,
            order=order,
            scope=order.key,
            budget=Budget.quoted(order, daily=None),
            continuation=old.continuation.model_copy(
                update=dict(ticket=uuid4(), until=closes)
            ),
        )
    )

    def lane(i: int) -> Lane:
        case = previous.cases[i]
        until = closes + timedelta(seconds=1)
        return Lane(
            head=previous.heads[i],
            case=case.key,
            signature=digest(["signature", i]),
            closed=previous.opened,
            authority=order.selections[i].evidence_rights,
            retain_until=until,
            revoked=False,
            evidence=tuple(
                item.model_copy(
                    update=dict(
                        license_sha256=digest(["renewed", i, item.key]),
                        valid_until=until,
                    )
                )
                for item in case.custody.evidence
            ),
        )

    a, b = lane(0), lane(1)
    return Projection(
        previous,
        registration,
        (a, b),
        (a.head, b.head),
        (a.signature, b.signature),
        previous.opened + timedelta(seconds=1),
        opens + timedelta(seconds=1),
    )


def test_two_complete_replays_only_start_the_approved_panel(
    sample: Projection,
) -> None:
    previous = sample.previous
    original = previous.key, tuple(c.material for c in previous.cases)
    new = sample.build()
    assert new.key != previous.key
    assert new.synthetic and new.reviewers == previous.reviewers
    assert new.heads == tuple(t.binding for t in markers(new.registration))
    assert set(new.heads).isdisjoint(previous.heads)
    for old, copy, lane in zip(previous.cases, new.cases, sample.lanes, strict=True):
        assert old.key != copy.key
        assert old.inputs.graph() == copy.inputs.graph()
        assert old.plan.inventory == copy.plan.inventory
        assert old.criteria == copy.criteria
        assert copy.custody.evidence == lane.evidence
        assert copy.plan.rules.review_protocol == new.batch.rules.review_protocol
        assert copy.plan.rules.review_protocol in DOMAINS
        before = old.restore(lane.closed)
        after = copy.restore(new.opened)
        assert before.canonical == after.canonical
        assert before.baseline == after.baseline
        assert before.result.audit == after.result.audit
        assert before.result.editions == after.result.editions
        assert before.result.delivery == after.result.delivery
    ask = new.advance((), expected=new.key, at=new.opened).next_vote
    assert ask is not None and ask.linked and ask.ordinal == 1
    assert ask.review_protocol == sample.registration.order.rules.review_protocol
    assert ask.previous == new.key
    assert original == (previous.key, tuple(c.material for c in previous.cases))
    assert previous.batch.rules.review_protocol == experiment_review.protocol()


def test_markers_precede_the_first_vote(sample: Projection) -> None:
    from hashlib import sha256
    from unittest.mock import Mock

    from game_market_intel.services.experiment_cited_round import Round
    from game_market_intel.services.experiment_cited_round import roster as reopen
    from game_market_intel.services.experiment_snapshot import Frame, Snapshot

    if TYPE_CHECKING:
        from test_experiment_panel_service import _Port
        from test_experiment_progress import POLICY
    else:
        from tests.unit.test_experiment_panel_service import _Port
        from tests.unit.test_experiment_progress import POLICY

    projected = sample.build()
    reg = projected.registration
    first, second = markers(reg)
    domain = DOMAINS[reg.order.rules.review_protocol]

    def marker(prefix: str, label: str) -> str:
        return sha256(f"{prefix}:{reg.seal}:{label}".encode("ascii")).hexdigest()

    assert first.binding == marker(domain, "first")
    assert second.binding == marker(domain, "second")
    assert second.ticket.hex == marker(domain, "ticket")[:32]
    assert first.stopped == second.stopped == reg.order.opens
    port = _Port(projected, "normal")
    ticket = port.ticket
    bridge = Mock(registration=reg, policy=POLICY)
    bridge.approval.reviewers = projected.reviewers
    bridge.clock.return_value = projected.opened
    meta: dict[str, object] = dict(
        scope=reg.scope, seal=reg.seal, day=None, tickets=3, contacts=0, positions=0
    )
    packet: Frame = ("packet", -1, 0, meta, reg.pack())
    check: Frame = ("check", 0, 0, port.checks[0].model_dump(mode="json"), None)

    def restore(*frames: Frame) -> Snapshot:
        return Snapshot.read(
            reg, frames, POLICY, seal=reg.seal, budget=reg.budget.key, day=None
        )

    def tickets(**fault: object) -> tuple[Frame, ...]:
        return tuple(
            (
                "ticket",
                t.lane,
                0,
                dict(ticket=t.model_dump(mode="json"), head=t.binding, entries=0),
                None,
            )
            for t in (first, second.model_copy(update=fault), ticket)
        )

    snap = restore(packet, *tickets(), check)
    cases = projected.cases[0], projected.cases[1]
    panel = reopen(bridge, snap, cases, ticket.opens)
    assert projected.key == panel.key
    assert Round.read(panel, snap, bridge).phase(snap) == "advance"
    assert not snap.events
    for other in DOMAINS.values():
        if other != domain:
            with pytest.raises(ValueError):
                restore(packet, *tickets(binding=marker(other, "second")), check)
    for fault in (
        {"stopped": None},
        {"binding": sample.heads[1]},
        {"ticket": first.ticket},
    ):
        with pytest.raises(ValueError):
            restore(packet, *tickets(**fault), check)


def test_original_project_still_rejects_protocol_change(sample: Projection) -> None:
    case = sample.previous.cases[0]
    lane = sample.lanes[0]
    registration = sample.registration
    with pytest.raises(ValueError, match="Different study scope"):
        project(
            case,
            expected=case.key,
            closed=lane.closed,
            at=registration.order.opens,
            deadline=registration.order.closes,
            sample=registration.targets[0].sample,
            rules=registration.order.rules,
            uses=lane.evidence,
        )


def test_new_pin_cannot_authorize_another_protocol_or_paid_prefix(
    sample: Projection,
) -> None:
    old, new = sample.previous.registration, sample.registration
    prior, link = old.continuation, new.continuation
    assert prior is not None and link is not None
    for invalid in (
        link.model_copy(update={"ticket": prior.ticket}),
        link.model_copy(update={"origin": uuid4()}),
        link.model_copy(update={"original_seal": digest("other")}),
        link.model_copy(update={"operations": (uuid4(), uuid4())}),
    ):
        changed = new.model_copy(update={"continuation": invalid})
        with pytest.raises(ValueError, match="Unconfirmed R2 scope"):
            replace(sample, registration=changed).build()
    rules = new.order.rules
    for wrong in (
        rules.model_copy(update={"review_protocol": experiment_review.protocol()}),
        rules.model_copy(update={"review_protocol": digest("another panel")}),
        rules.model_copy(update={"study": old.order.rules.study}),
        rules.model_copy(update={"candidate_config": digest("different candidate")}),
    ):
        order = new.order.model_copy(update={"rules": wrong})
        changed = new.model_copy(
            update=dict(
                order=order, scope=order.key, budget=Budget.quoted(order, daily=None)
            )
        )
        with pytest.raises(ValueError, match="Unconfirmed R2 scope"):
            replace(sample, registration=changed).build()


def test_heads_signatures_and_time(sample: Projection) -> None:
    a, b = sample.lanes
    old = sample.previous
    end = sample.registration.order.closes
    for invalid in (
        replace(sample, heads=(b.head, a.head)),
        replace(sample, signatures=(b.signature, a.signature)),
        replace(sample, lanes=(b, a)),
        replace(
            sample,
            signatures=(a.signature, a.signature),
            lanes=(a, b.model_copy(update={"signature": a.signature})),
        ),
        replace(sample, withdrawn=old.opened - timedelta(microseconds=1)),
        replace(sample, withdrawn=sample.opened),
        replace(sample, opened=end),
        replace(sample, lanes=(a, b.model_copy(update={"closed": sample.opened}))),
        replace(
            sample,
            registration=sample.registration.model_copy(update={"trial": uuid4()}),
        ),
    ):
        with pytest.raises(ValueError):
            invalid.build()
    with pytest.raises(ValueError):
        sample.build(at=end)
    with pytest.raises(ValueError):
        sample.build(at=sample.opened - timedelta(microseconds=1))


def test_changed_pins_and_corrupt_original(sample: Projection) -> None:
    a, b = sample.lanes
    pin = sample.pin
    first_reviewer, second_reviewer, third_reviewer = sample.previous.reviewers
    for changed in (
        replace(sample, withdrawn=sample.withdrawn + timedelta(microseconds=1)),
        replace(sample, lanes=(a, b.model_copy(update={"signature": digest("new")}))),
        replace(sample, lanes=(b, a)),
        replace(
            sample,
            previous=replace(
                sample.previous,
                reviewers=(third_reviewer, second_reviewer, first_reviewer),
            ),
        ),
        replace(
            sample,
            registration=sample.registration.model_copy(
                update={"deployment": "e" * 40}
            ),
        ),
    ):
        assert changed.pin != pin
        with pytest.raises(ValueError):
            changed.build(expected=pin)
    first, second = sample.previous.cases
    broken = replace(sample.previous, cases=(first, replace(second, material=b"{}")))
    with pytest.raises(ValueError):
        replace(sample, previous=broken).build(expected=pin)


def test_renewal_does_not_extend_original_history_retention(sample: Projection) -> None:
    previous = sample.previous
    end = sample.registration.order.closes
    for i, case in enumerate(previous.cases):
        strategy = case.inputs.strategy
        if strategy is None:
            continue
        bundle = strategy.bundle
        row, *rest = bundle.histories
        for limit in (previous.batch.closes, end, end + timedelta(seconds=1), None):
            use = row.snapshot.use.model_copy(update={"retention_until": limit})
            snapshot = row.snapshot.model_copy(update={"use": use})
            updated = row.model_copy(update={"snapshot": snapshot})
            changed = bundle.model_copy(update={"histories": (updated, *rest)})
            data = strategy.model_copy(update={"bundle": changed})
            inputs = case.inputs.model_copy(update={"strategy": data})
            lanes = list(previous.cases)
            lanes[i] = replace(case, inputs=inputs)
            trial = replace(previous, cases=(lanes[0], lanes[1]))
            if limit is not None and limit <= end:
                with pytest.raises(ValueError, match="history retention"):
                    _rights(trial, sample.registration, sample.lanes)
            else:
                _rights(trial, sample.registration, sample.lanes)
    assert any(c.inputs.strategy is not None for c in previous.cases)


def test_check_both_permissions_before_any_replay(
    sample: Projection, monkeypatch: pytest.MonkeyPatch
) -> None:
    def forbidden(*args: object) -> None:
        raise AssertionError("Restricted replay before checking both uses")

    monkeypatch.setattr(CitedPanel, "_check", forbidden)
    a, b = sample.lanes
    end = sample.registration.order.closes
    item, *rest = b.evidence
    old = sample.previous.cases[1].custody.evidence
    for invalid in (
        b.model_copy(update={"revoked": True}),
        b.model_copy(update={"retain_until": end}),
        b.model_copy(update={"authority": a.authority}),
        b.model_copy(update={"case": a.case}),
        b.model_copy(update={"evidence": old}),
    ):
        with pytest.raises(ValueError):
            replace(sample, lanes=(a, invalid)).build()
    for bad in (
        item.model_copy(update={"record": digest("wrong")}),
        item.model_copy(update={"valid_until": end}),
        item.model_copy(update={"revoked": True}),
        item.model_copy(update={"candidate": frozenset({"review"})}),
        item.model_copy(update={"license_sha256": a.evidence[0].license_sha256}),
    ):
        invalid = b.model_copy(update={"evidence": (bad, *rest)})
        with pytest.raises(ValueError):
            replace(sample, lanes=(a, invalid)).build()
