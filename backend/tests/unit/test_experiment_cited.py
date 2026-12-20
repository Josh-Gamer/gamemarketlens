"""Read a closed prefix only through the approved, active first successor."""

from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_prefix_decision import _case, _decision, _sources

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_reference_gate import (
    Evidence,
    Gate,
    Original,
)
from game_market_intel.services.experiment_transfer import Window
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore, Scope


def test_only_leased_worker_reads_under_the_separate_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    event, citation, current = case
    view = current.prior
    old, new = view.registration, current.suffix.target
    reviewers: tuple[str, str, str] = ("a" * 64, "b" * 64, "c" * 64)
    prefix = current.prefix.model_copy(
        update={"evaluation": digest([old.scope, reviewers])}
    )
    evidence = Evidence(
        event,
        citation,
        replace(current, prefix=prefix),
        _sources(event, current, new.targets),
        pin,
    )
    previous = Mock(spec=Window)
    previous.registration = old
    previous.batch = event.batch
    previous.terms = citation.archived
    previous.rights = citation.original
    previous.ticket = Mock(ticket=pin.origin, stopped=event.closure.stopped)
    archive = Original(previous, reviewers)
    bound = Scope(pin.owner, new.order.rules.study, new.seal, new.deployment)
    session = Mock()
    session.execute.return_value = [("ticket", 1, 0, {}, None)]
    lookup = EvaluationStore(session, pin.owner, Mock())
    tx = Mock(evaluation=lookup)
    bridge = Mock(spec=Bridge)
    bridge.factory = Mock(return_value=nullcontext(tx))
    bridge.approval = Mock(scope=bound)
    bridge.reference_gate = Gate(Mock(), pin, pin.key)
    bridge.clock = Mock(return_value=view.now)
    lease = Lease(permit=uuid4(), fence=3, head=pin.head, until=view.until)
    ticket = Ticket(
        ticket=pin.ticket,
        binding=pin.head,
        lane=1,
        opens=view.now,
        deadline=new.order.closes,
        stopped=None,
    )
    worker = Worker(bridge, ticket, uuid4(), lease)
    with pytest.raises(PermissionError):
        archive.material(worker, pin.head, pin, evidence, pin.expires)
    with pytest.raises(PermissionError):
        replace(archive, reviewers=(reviewers[2], reviewers[1], reviewers[0])).material(
            worker, pin.head, pin, evidence, view.until
        )
    with pytest.raises(PermissionError):
        archive.material(
            worker,
            pin.head,
            pin,
            replace(
                evidence, observed=pin.model_copy(update={"rights": digest("another")})
            ),
            view.until,
        )
    with pytest.raises(ValueError):
        lookup.cited(replace(bound, owner=uuid4()), (None,) * 16)
    with pytest.raises(ValueError):
        lookup.cited(bound, ())
    with pytest.raises(PermissionError):
        archive.material(worker, pin.head, pin, evidence, view.now)
    session.execute.assert_not_called()
    # The independent permit can be revoked as the worker opens its unit of work.
    revoked = False

    def authorize() -> None:
        if revoked:
            raise PermissionError("Custody revoked")

    def withdraw(owner: object) -> nullcontext[object]:
        nonlocal revoked
        revoked = True
        return nullcontext(tx)

    bridge.current.side_effect = authorize
    bridge.factory.side_effect = withdraw
    with pytest.raises(PermissionError, match="Custody revoked"):
        archive.material(worker, pin.head, pin, evidence, view.until)
    session.execute.assert_not_called()
    revoked = False
    bridge.factory.side_effect = None
    packet = archive.material(worker, pin.head, pin, evidence, view.until)
    assert packet.source is previous and packet.frames == tuple(
        session.execute.return_value
    )
    tx.commit.assert_not_called()
    query, params = session.execute.call_args.args
    assert "gmi.study_cited(" in str(query) and "study_snapshot" not in str(query)
    assert tuple(params.values()) == (
        pin.owner,
        bound.study,
        pin.seal,
        pin.release,
        *worker.args(pin.head),
        pin.request,
        pin.origin,
        *pin.operations,
        pin.old,
        pin.basis,
        pin.rights,
        pin.carry,
        pin.expires,
        view.until,
    )

    def late(*args: object) -> list[object]:
        bridge.clock.return_value = view.until
        return []

    session.execute.side_effect = late
    with pytest.raises(PermissionError, match="finished too late"):
        archive.material(worker, pin.head, pin, evidence, view.until)
    assert session.execute.call_count == 2
    tx.commit.assert_not_called()
