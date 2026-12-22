"""Read a closed prefix only through the approved, active first successor."""

from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from hashlib import sha256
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
from game_market_intel.services.experiment_retained_sources import (
    _read,
    read,
    review_history,
)
from game_market_intel.services.experiment_transfer import Window
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore, Scope


def test_approved_replacement_read_is_leased_and_hash_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    current = case[2]
    view = current.prior
    study = current.suffix.target.order.rules.study
    bound = Scope(pin.owner, study, pin.seal, pin.release)
    active = Mock()
    session = Mock()
    lookup = EvaluationStore(session, pin.owner, active)
    tx = Mock(evaluation=lookup)
    bridge = Mock(spec=Bridge)
    bridge.factory = Mock(return_value=nullcontext(tx))
    bridge.approval = Mock(scope=bound)
    bridge.reference_gate = Gate(Mock(), pin, pin.key)
    bridge.clock = Mock(return_value=view.now)
    bridge.policy = Mock(synthetic=False)
    bridge.registration = Mock()
    product = b"synthetic approved review"
    link = bridge.registration.continuation
    proof = Mock(product=sha256(product).hexdigest())
    link.recovery = proof
    lease = Lease(permit=uuid4(), fence=3, head=pin.head, until=pin.expires)
    ticket = Ticket(
        ticket=pin.ticket,
        binding=pin.head,
        lane=1,
        opens=view.now,
        deadline=pin.expires,
        stopped=None,
    )
    worker = Worker(bridge, ticket, uuid4(), lease)
    state = Mock(until=view.until)
    state.evidence = Mock(current=current, observed=pin)
    state.journal = Mock(head=pin.head, ticket=ticket, checkpoints=())
    state.destination.successor = bridge.registration
    with pytest.raises(PermissionError):
        review_history(worker, state)
    with pytest.raises(ValueError):
        lookup.key_order(replace(bound, owner=uuid4()), (None,) * 16)
    with pytest.raises(ValueError):
        lookup.key_order(bound, ())
    session.execute.assert_not_called()

    fences: list[int] = []
    held = False

    @contextmanager
    def transaction(owner: object) -> Iterator[Mock]:
        nonlocal held
        assert owner == pin.owner and not held
        before = session.execute.call_count
        try:
            yield tx
        finally:
            fences.append(session.execute.call_count - before)
            held = False

    def lock(*args: object, **kwargs: object) -> list[object] | Mock:
        nonlocal held
        assert not held
        held = True
        return saved if "gmi.study_key_order(" in str(args[0]) else []

    def authenticate() -> None:
        assert not held, "Independent login check would wait on the account lock"

    bridge.factory.side_effect = transaction
    bridge.current.side_effect = authenticate
    session.execute.side_effect = lock
    assert read(worker, state) == ()
    assert "gmi.study_retained(" in str(session.execute.call_args.args[0])
    link.recovery = None
    assert _read(worker, state, reviewed=True) == ((), None)
    assert fences == [1, 1]
    link.recovery = proof
    saved = Mock()
    saved.scalar_one.return_value = product
    assert _read(worker, state, reviewed=True) == ((), product)
    assert fences == [1, 1, 1, 1]
    first, last = session.execute.call_args_list[-2:]
    assert "gmi.study_reviewed(" in str(first.args[0])
    assert "gmi.study_key_order(" in str(last.args[0])
    assert first.args[1] == last.args[1]
    assert tuple(last.args[1].values())[4:10] == worker.args(pin.head)
    assert tuple(last.args[1].values())[-2:] == (pin.expires, view.until)

    with pytest.raises(PermissionError, match="No independent recheck"):
        _read(worker, state, reviewed=False, recheck=True)
    state.evidence.current = replace(current, prior=replace(view, recheck_books=Mock()))
    with pytest.raises(PermissionError, match="No independent recheck"):
        _read(worker, state, reviewed=True, recheck=True)
    assert fences[-2:] == [0, 0]
    assert _read(worker, state, reviewed=False, recheck=True) == ((), None)
    scoped = session.execute.call_args
    assert "gmi.study_rechecked(" in str(scoped.args[0])
    assert scoped.args[1] == last.args[1]
    assert fences[-1] == 1
    with pytest.raises(ValueError):
        lookup.rechecked(replace(bound, owner=uuid4()), (None,) * 16)
    bridge.current.side_effect = [None, PermissionError("revoked")]
    with pytest.raises(PermissionError, match="revoked"):
        _read(worker, state, reviewed=False, recheck=True)
    assert fences[-1] == 1 and not held
    bridge.current.side_effect = authenticate
    state.evidence.current = current

    for changed in (None, b"", b"x" * 1_048_577, b"other"):
        saved.scalar_one.return_value = changed
        session.execute.side_effect = [[], saved]
        with pytest.raises(PermissionError):
            _read(worker, state, reviewed=True)
    saved.scalar_one.return_value = product
    session.execute.reset_mock()
    session.execute.side_effect = [[]]
    bridge.current.side_effect = [None, PermissionError("revoked")]
    with pytest.raises(PermissionError, match="revoked"):
        _read(worker, state, reviewed=True)
    assert session.execute.call_count == 1
    bridge.current.side_effect = None

    def expire() -> bytes:
        bridge.clock.return_value = view.until
        return product

    saved.scalar_one.side_effect = expire
    session.execute.side_effect = [[], saved]
    with pytest.raises(PermissionError, match="Expired"):
        _read(worker, state, reviewed=True)
    tx.commit.assert_not_called()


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
