"""Drive synthetic blind requests from the accepted panel without a client loop."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_accounting import (
    Posting,
    Record,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_blind import Response
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
    LinkedResponse,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.research_reports.quality_pair.experiment_rounds import CitedPanel
from game_market_intel.services import experiment_transmission as transport
from game_market_intel.services.experiment_cited_round import Round
from game_market_intel.services.experiment_observation import Match, Observation
from game_market_intel.services.experiment_panel_wire import BlindBudget
from game_market_intel.services.experiment_panel_worker import Start, drive
from game_market_intel.services.experiment_review import protocol
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Contact, Snapshot
from game_market_intel.services.experiment_successor import Position
from game_market_intel.services.experiment_supervisor import Status
from tools.verification.experiment_journal_audit import fixture

if TYPE_CHECKING:
    from test_experiment_accounting import balances
    from test_experiment_cited_panel import _round, roster
    from test_experiment_native import ballot
    from test_experiment_panel_relations import linked_answer
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_accounting import balances
    from tests.unit.test_experiment_cited_panel import _round, roster
    from tests.unit.test_experiment_native import ballot
    from tests.unit.test_experiment_panel_relations import linked_answer
    from tests.unit.test_experiment_progress import POLICY, Storage


@pytest.fixture(scope="module", params=[False, True], ids=["R1", "R2"])
def panel(request: pytest.FixtureRequest) -> CitedPanel:
    linked = request.param
    with pytest.MonkeyPatch.context() as patch:
        result = roster(patch, linked=linked)
    frozen = result.batch.rules.review_protocol
    assert frozen == protocol(linked=linked)
    assert (frozen == PROTOCOL) is linked
    return result


class _Port(Storage):
    """Only the SQL writes and remote service are simulated. No prepared answers."""

    def __init__(self, panel: CitedPanel, fault: str) -> None:
        reg = panel.registration
        super().__init__(panel.batch, 0, panel.key, registration=reg)
        self.panel = panel
        self.linked = panel.batch.rules.review_protocol == PROTOCOL
        self.answers: dict[UUID, Row] = {}
        self.fault = fault
        self.ticket = self.ticket.model_copy(update={"opens": panel.opened})
        self.now = panel.opened
        initial, self.base = _round(panel, self)
        assert isinstance(initial.step, Checkpoint)
        self.mark(initial.step)
        self.start = Start(
            BusinessSessionAuthorization(
                panel.batch.owner, uuid4(), bytes(32), self.ticket.deadline
            ),
            reg.deployment,
            reg.seal,
            self.ticket.ticket,
            self.tip,
            self.now,
            self.ticket.deadline,
        )
        self.bridge = Mock(registration=reg, policy=POLICY)
        self.bridge.approval.reviewers = panel.reviewers
        self.events: list[Contact] = []
        self.timeline: list[str] = []
        self.wire = Mock()
        self.wire.create.side_effect = self.answer
        prior = balances(0, 0, 0)
        cap = reg.budget.total + sum(prior[2])
        self.checks = [
            Check(
                ticket=self.ticket.ticket,
                operation=None,
                reason="admit",
                checked=self.now,
                policy_id="synthetic",
                ordinary=cap,
                effective=cap,
                exposure=reg.budget.review,
                balances=prior,
                day_receipt=None,
                owner_limit=None,
                site_limit=None,
            )
        ]

    def frame(self) -> Position:
        reg = self.panel.registration
        lane = Slice(
            self.ticket,
            tuple(self.entries),
            tuple(self.rows),
            self.tip,
            tuple(self.checks),
        )
        limits = reconcile(
            reg.order,
            reg.budget,
            self.ticket,
            lane.records,
            lane.checks,
            seal=reg.budget.key,
            day_receipt=None,
        )
        snap = Snapshot((*self.base.slices[:2], lane), tuple(self.events), limits)
        vote = Round.read(self.panel, snap, self.bridge)
        # No authority for a third ballot in this exercise.
        gate = None if len(self.rows) == 2 and self.rows[-1].state else Mock()
        return Position(snap, Mock(), journal=vote.journal, gate=gate, vote=vote)

    def risk(self, reason: str) -> None:
        row = self.rows[-1]
        hold = row.postings[0]
        self.timeline.append(reason)
        self.checks.append(
            self.checks[0].model_copy(
                update=dict(
                    operation=row.operation,
                    reason=reason,
                    checked=self.now,
                    exposure=hold.held_change,
                    balances=hold.balances,
                )
            )
        )

    def reserve(self, action: Action) -> None:
        p = action.proposal
        assert action.head == self.tip and p.position == self.position + 1
        self.append("request", p.position, p.content, p.proof)
        hold = charges()[p.slot - 1]
        posting = Posting(
            reason="reserve",
            account_day=self.now.date(),
            held_change=hold,
            spent_change=0,
            prior=balances(0, self.spent, 0),
            balances=balances(hold, self.spent, 1),
        )
        self.rows.append(
            Record(
                study=self.order.rules.study,
                owner=self.order.owner,
                approval=self.order.approval,
                sample=p.sample,
                operation=p.operation,
                slot=p.slot,
                pin=p.proof,
                request=p.checksum,
                issued=self.now,
                dispatched=None,
                response=None,
                state=None,
                consumed=None,
                evidence=None,
                bill=None,
                postings=(posting,),
            )
        )
        self.risk("reserve")

    def read(self) -> Journal:
        return self.recover()

    def issue(self, action: Action, attempt: int, identifier: UUID) -> str:
        p = action.proposal
        row = self.rows[-1]
        assert not attempt and row.dispatched is None and p.operation == row.operation
        payload = p.operation.bytes + sha256(p.content).digest()
        self.append("dispatch", p.position, payload, p.proof)
        self.rows[-1] = row.model_copy(update={"dispatched": self.now})
        self.risk("dispatch")
        self.events.append(
            Contact(
                operation=p.operation,
                ordinal=attempt,
                contact=identifier,
                worker=self.agent,
                generation=1,
                head=self.tip,
                issued=self.now,
                checked=None,
                received=None,
                status=None,
                fingerprint=None,
            )
        )
        return self.tip

    def confirm(
        self, action: Action, attempt: int, identifier: UUID
    ) -> transport.Reviewed:
        event = self.events[-1]
        assert event.contact == identifier and event.checked is None
        self.events[-1] = event.model_copy(update={"checked": self.now})
        self.risk("confirm")
        return transport.Reviewed(
            operation=event.operation,
            ordinal=attempt,
            contact=identifier,
            head=action.head,
            request=action.proposal.checksum or "",
            response_id=None,
            checked=self.now,
            deadline=min(self.ticket.deadline, self.now + timedelta(seconds=240)),
            audit_until=self.now + timedelta(seconds=1),
        )

    def answer(self, operation: UUID, wire: Row, seconds: float) -> Row:
        self.timeline.append("send")
        event = self.events[-1]
        assert operation == event.operation and event.checked == self.now
        assert seconds == 120 and wire["store"] is wire["background"] is False
        schema = wire["text"]["format"]["schema"]
        fields = LinkedResponse.model_fields if self.linked else Response.model_fields
        assert set(schema["required"]) == set(schema["properties"]) == set(fields)
        if self.fault == "timeout":
            self.now += timedelta(seconds=seconds)
            self.timeline.append("timeout")
            raise TimeoutError
        self.now += timedelta(seconds=31)
        linked = self.linked != (self.fault == "other_protocol")
        answer = (
            linked_answer(wire["input"], disagree=self.position == 2)
            if linked
            else ballot(wire["input"], disagree=self.position == 2)
        )
        self.answers[operation] = answer.model_dump(mode="json")
        text = answer.model_dump_json()
        return {
            **fixture(1)[1].bill,
            "id": f"resp_synthetic_{self.position}",
            "status": "completed",
            "metadata": wire["metadata"],
            "store": False,
            "background": False,
            "tools": [],
            "tool_choice": "none",
            "output": [
                dict(
                    type="message",
                    status="completed",
                    content=[dict(type="output_text", text=text)],
                )
            ]
            if self.fault != "invalid"
            else [],
        }

    def seen(
        self, action: Action, identifier: UUID, remote: ModelExecutionObservation
    ) -> None:
        event = self.events[-1]
        assert event.contact == identifier and event.received is None
        self.events[-1] = event.model_copy(
            update=dict(
                received=self.now,
                status=remote.status,
                fingerprint=remote.response_sha256,
            )
        )
        pin = sha256(remote.response_id.encode()).hexdigest()
        self.rows[-1] = self.rows[-1].model_copy(update={"response": pin})
        self.timeline.append("seen")
        if self.fault == "invalid" or (self.fault == "lost_ack" and self.position == 2):
            raise ConnectionError

    def match(self, identifier: UUID, result: Observation, final: str | None) -> Match:
        event = self.events[-1]
        step = self.read().steps[-1]
        assert event.contact == identifier and final is None and step.sent
        assert event.received and step.state == "bound"
        self.timeline.append("match")
        row = step.ledger
        return Match(
            step.sent.head,
            dict(
                sample=str(row.sample),
                slot=row.slot,
                position=self.position,
                pin=row.pin,
                request=row.request,
                response=row.response,
                status=event.status,
                reply=event.fingerprint,
                settlement=None,
            ),
        )

    def receipt(
        self, identifier: UUID, result: Observation, final: str | None
    ) -> Journal:
        assert identifier == self.events[-1].contact
        self.timeline.append("read_settlement" if final else "read_binding")
        return self.read()

    def complete(
        self, action: Action, identifier: UUID, bill: Row, document: bytes
    ) -> str:
        row = self.rows[-1]
        assert row.state is None and identifier == self.events[-1].contact
        (hold,) = row.postings
        self.append("response", self.position, document, bill["evidence"])
        self.spent += 15000
        posting = Posting(
            reason="settle",
            account_day=hold.account_day,
            held_change=-hold.held_change,
            spent_change=15000,
            prior=hold.balances,
            balances=balances(0, self.spent, 0),
        )
        self.rows[-1] = row.model_copy(
            update=dict(
                postings=(hold, posting),
                state=bill["state"],
                bill=bill["bill"],
                evidence=bill["evidence"],
                consumed=posting.spent_change,
            )
        )
        self.timeline.append("settle")
        if self.fault == "lost_ack" and self.position == 1:
            raise ConnectionError  # Committed. Only the next read can establish it.
        return self.tip

    def current(self) -> None:
        self.start.require(self.now)

    def clock(self) -> datetime:
        return self.now

    def execute(self, frame: Position) -> Status:
        assert frame.vote and isinstance(frame.vote.step, Action)
        step = frame.vote.step
        if step.kind == "prepare":
            self.reserve(step)
            return "recorded"
        assert step.kind == "reserved"
        return transport.run(
            self,
            self.wire,
            step,
            0,
            POLICY,
            panel=self.panel,
            authorize=self.current,
            clock=self.clock,
            blind=BlindBudget(self.now, self.ticket.deadline),
        )


@pytest.mark.parametrize("reason", ["revoked", "expired"])
def test_recovery_must_reauthorize_before_dispatch(
    panel: CitedPanel, reason: str
) -> None:
    port = _Port(panel, "normal")
    assert port.execute(port.frame()) == "recorded"
    reserved = port.read()
    assert reserved.steps[-1].state == "reserved"
    check = Mock(wraps=port.current)
    if reason == "revoked":
        check.side_effect = PermissionError
    else:
        port.now = port.start.until
    with pytest.raises(PermissionError):
        drive(port.start, POLICY, port.clock, check, port.frame, port.execute)
    assert check.call_count == int(reason == "revoked")
    assert port.read() == reserved and port.spent == 0
    assert port.timeline == ["reserve"] and not port.events
    port.wire.create.assert_not_called()
    port.wire.retrieve.assert_not_called()


@pytest.mark.parametrize(
    "fault", ["normal", "lost_ack", "invalid", "timeout", "other_protocol"]
)
def test_no_client_after_acceptance(panel: CitedPanel, fault: str) -> None:
    port = _Port(panel, fault)
    with ThreadPoolExecutor(max_workers=1) as service:
        result = service.submit(
            drive,
            port.start,
            POLICY,
            port.clock,
            port.current,
            port.frame,
            port.execute,
        ).result()
    # A fresh driver reading the same journal cannot repeat any step.
    resumed = drive(
        port.start, POLICY, port.clock, port.current, port.frame, port.execute
    )
    assert resumed == result and result.finding
    steps = port.read().steps
    assert [c.args[0] for c in port.wire.create.call_args_list] == [
        step.ledger.operation for step in steps
    ]
    port.wire.retrieve.assert_not_called()
    prefix = ["reserve", "dispatch", "confirm", "send"]
    normal = prefix + ["seen", "read_binding", "settle", "read_settlement"]
    recovered = prefix + ["seen", "match", "settle", "read_settlement"]
    if fault == "timeout":
        (pending,) = steps
        assert result.status == "reconcile" and result.finding.stage == "checked"
        assert result.finding.held == charges()[23] and result.finding.spent is None
        assert not pending.reply and port.spent == 0
        assert port.timeline == prefix + ["timeout"]
    elif fault in ("invalid", "other_protocol"):
        (failed,) = steps
        assert result.status == "reconcile" and result.finding.stage == "invalid"
        assert failed.ledger.reconcile(POLICY) == (0, 15000) and port.spent == 15000
        assert failed.reply and failed.reply.failure and not failed.reply.review_seal
        assert failed.reply.value is None
        assert port.timeline == (recovered if fault == "invalid" else normal)
    else:
        one, two = steps
        assert result.status == "blocked" and result.finding.stage == "answered"
        assert one.completed and two.ledger.issued and one.completed < two.ledger.issued
        assert one.ledger.operation != two.ledger.operation
        for step in steps:
            assert step.reply and step.reply.review_seal
            assert step.reply.value == port.answers[step.ledger.operation]
            assert step.ledger.reconcile(POLICY) == (0, 15000)
        assert port.spent == 30000
        expected = normal * 2 if fault == "normal" else normal[:-1] + recovered
        assert port.timeline == expected
