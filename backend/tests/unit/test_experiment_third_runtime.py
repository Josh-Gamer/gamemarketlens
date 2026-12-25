"""SC160. Synthetic closed third reply, separate from the first two references."""

from datetime import datetime, timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
import test_experiment_progress as prior
from test_experiment_assessment import freeze
from test_experiment_fresh import records
from test_experiment_input import replies
from test_experiment_native import drive
from test_experiment_stream import independent
from test_experiment_supplement import acquire
from test_native_collection import collect, price_and_grants

from game_market_intel.research_reports.competition_bundle import history_evidence
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_fresh as fresh
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    SettledComparison,
)
from game_market_intel.research_reports.quality_pair.experiment_input import (
    Prepared,
    strategy_request,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Journal,
    Reply,
    Request,
)
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    Need,
    Rubric,
    _settled_comparison,
    after_root,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import Action
from game_market_intel.services import experiment_native as native
from game_market_intel.services.experiment_bridge import Lease, Worker
from game_market_intel.services.experiment_collection import Projected
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_native_reader import inherited_comparison
from game_market_intel.services.experiment_sealed_sources import read as material
from game_market_intel.services.experiment_successor import Position
from game_market_intel.services.experiment_supplement import capture
from tools.verification.experiment_journal_audit import fixture


def _admit(current: Mock, initial: Journal, cited: Journal) -> None:
    """Exercise the authenticated controller with independently observed positions."""
    ticket = initial.ticket
    seal = current.seal = digest("SC160")
    current.dispatch_retry = digest("earlier review")
    trace = Mock(key=digest("empty physical receipt"), receipts=())
    first = Mock(head=digest("first sealed"), decision=digest("prior"))
    first.report.receipt = digest("prior receipt")

    def position(journal: Journal) -> Position:
        later = Mock(ticket=ticket, head=journal.head)
        snap = Mock(events=(), slices=(Mock(), later))
        return Position(snap, first, journal, trace)

    lane = Mock()
    lane.plan.ticket = ticket.ticket
    bridge = lane.study.bridge
    bridge.registration = current
    now = cited.checkpoints[1].recorded
    bridge.clock.return_value = now
    agent = cited.checkpoints[1].worker
    assert agent
    lease = Lease(
        permit=uuid4(), head=cited.head, until=now + timedelta(seconds=58), fence=1
    )
    run = Mock(worker=Worker(bridge, ticket, agent, lease))
    lane.position.return_value = position(initial)
    lane.claim.return_value = run
    api = Control()
    read = Command(experiment="controlled-pair-v1", action="read", registration=seal)

    def apply(cmd: Command) -> object:
        return api.follow(lane, cmd, Mock(), Mock())

    start = apply(read)
    assert isinstance(start, View) and start.phase == "advance"
    advance = Command(
        experiment="controlled-pair-v1",
        action="advance",
        registration=seal,
        ticket=ticket.ticket,
        expected=start.cursor,
    )
    assert apply(advance) == "wait"
    run.step.assert_not_called()
    current.targets = (Mock(), Mock(sample=uuid4()))
    proof = Mock()
    proof.observed.seal = seal
    proof.observed.expires = lease.until
    bridge.reference_gate.expected = proof.observed
    bridge.reference_gate.approval = proof.observed.key
    proof.current.suffix.target = current
    proof.current.sample = current.targets[1].sample
    proof.current.prior.until = lease.until
    for fence in (1, 2):
        stale = Worker(bridge, ticket, agent, lease.model_copy(update={"fence": fence}))
        with pytest.raises(PermissionError, match="dedicated comparison"):
            material(stale, cited, proof, strategy=False, until=lease.until)
    bridge.factory.assert_not_called()

    lane.position.return_value = position(cited)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Confirmations, "observed", Mock(return_value=None))
        ready = apply(read)
        assert isinstance(ready, View) and ready.review == "prepare"
        with pytest.raises(PermissionError):
            apply(advance)
        review = Command(
            experiment="controlled-pair-v1",
            action="inventory",
            registration=seal,
            ticket=ticket.ticket,
            expected=ready.cursor,
        )
        # Only this explicit step rotates into the dedicated review generation.
        successor = lease.model_copy(update={"permit": uuid4(), "fence": 2})
        handoff = Mock(worker=Worker(bridge, ticket, uuid4(), successor))
        lane.claim.return_value = handoff
        assert apply(review) == "wait"
        assert lane.claim.call_args.args[1] == run.worker
        waiting = apply(read)
        assert isinstance(waiting, View) and waiting.review == "waiting"
        with pytest.raises(PermissionError):
            apply(review)
        assert lane.claim.call_count == 2
        bridge.clock.return_value = successor.until
        expired = apply(read)
        assert isinstance(expired, View) and expired.review == "prepare"
        handoff.step.assert_not_called()


@pytest.mark.parametrize("rebound", [False, True])
def test_settled_third_replays_to_inventory_then_only_control_four(
    rebound: bool,
) -> None:
    ref = independent()
    data, strategy = records(ref)
    at = strategy.at
    # Native comparison bundles use the original strategy check as their as-of.
    bundle = strategy.captured.model_copy(update={"collected_at": at})
    strategy = strategy.model_copy(update={"captured": bundle})
    plan, receipt = freeze(ref, data.owner, at)
    base = prior.order(plan.rules, data.owner, data.sample, at)
    sample = base.selections[0]
    first = sample.model_copy(
        update={"sample": uuid4(), "steam": 1, "target": digest("first sample")}
    )
    old = base.model_copy(
        update={
            "selections": (first, sample),
            "research_nano": 2 * base.research_nano,
            "review_nano": 2 * base.review_nano,
            "total_nano": 2 * base.total_nano,
        }
    ).validate_caps()
    link = Mock(
        origin=uuid4(),
        ticket=uuid4(),
        sealed=None,
        draft=None,
        lookup_retry=None,
        review=None,
        recovery=None,
        recheck=None,
    )
    earlier = uuid4()
    refs = (uuid5(earlier, "control-v1/1"), uuid5(earlier, "control-v1/2"))
    reg = Mock(
        order=old,
        continuation=link,
        third=None,
        comparison=Mock(operations=refs),
        second_prefix=refs,
        second_execution=refs,
        frozen=None,
    )
    previous = prior.Storage(old, 2, digest("previous"), registration=reg)
    root, proof = digest("root"), digest("comparison")
    previous.append("collection", 0, root.encode(), root)
    previous.append("strategy", 2, proof.encode(), proof)
    one, two, three = replies()
    request = after_root(
        reg,
        previous.recover(),
        data,
        strategy,
        (one, two),
        prior.POLICY,
        synthetic=False,
    )
    assert isinstance(request, Action) and request.proposal.position == 3
    previous.record(request, three.response_id, three.value)
    paid = previous.recover()
    (settled,) = paid.steps
    row = settled.ledger
    assert settled.completed and settled.reply and row.response
    assert row.consumed and row.evidence and row.request
    pin = SettledComparison(
        version="settled-comparison-v1",
        prior_seal=digest("closed"),
        ticket=paid.ticket.ticket,
        sample=row.sample,
        operation=row.operation,
        head=paid.head,
        root=root,
        root_head=paid.checkpoints[0].head,
        strategy_proof=proof,
        scope=data.key,
        review=strategy.key,
        receipt=strategy.proof,
        inventory=digest("signed"),
        checked=at,
        approved=paid.checkpoints[1].recorded,
        request=row.request,
        response=row.evidence,
        response_hash=row.response,
        completed=settled.completed,
        consumed=row.consumed,
        ledger=digest(row.model_dump(mode="json")),
        authority=digest("continuation"),
    )
    assert pin.ticket != earlier
    opening = paid.draft_completion(reg) + timedelta(seconds=1)
    order = old.model_copy(update={"opens": opening})
    if rebound:
        # The two signed references are historical. The eventual inventory
        # belongs to the new study, sample and current source allocation.
        data = data.model_copy(
            update={
                "study": uuid4(),
                "sample": uuid4(),
                "run": uuid4(),
                "paid_target_run": data.run,
                "evidence": digest("new source grant"),
            }
        )
        strategy = strategy.model_copy(update={"collection": data.key})
        sample = sample.model_copy(update={"sample": data.sample})
        order = order.model_copy(
            update={
                "rules": old.rules.model_copy(update={"study": data.study}),
                "selections": (first, sample),
            }
        )
        assert data.key != pin.scope and strategy.key != pin.review
        assert data.report_run != data.run
        with pytest.raises(ValueError, match="Incomplete"):
            after_root(
                reg,
                previous.recover(),
                data,
                strategy,
                (one, two),
                prior.POLICY,
                synthetic=False,
            )
    current = Mock(
        order=order,
        continuation=link,
        citation=Mock(proof=root),
        comparison=reg.comparison,
        second_prefix=(*refs, pin.operation),
        second_execution=(*refs, pin.operation),
        frozen=None,
        third=pin,
    )
    current.effective_path.return_value = ()
    store = prior.Storage(order, 2, digest("new"), registration=current)
    initial = store.recover()
    assert initial.position == 3 and not initial.steps and not initial.checkpoints
    expected = store.ticket.comparison_head(current, store.agent)
    store.append("collection", 0, root.encode(), root)
    with pytest.raises(ValueError, match="Missing custody"):
        store.recover()
    store.append("strategy", 2, proof.encode(), proof)
    journal = store.recover()
    _admit(current, initial, journal)
    assert journal.head == expected != store.ticket.comparison_head(current, uuid4())
    assert journal.inventory_start(current) == store.now
    assert journal.draft_completion(current) == pin.completed < store.ticket.opens
    current.third = pin.model_copy(update={"strategy_proof": digest("changed")})
    with pytest.raises(ValueError, match="signed comparison"):
        store.recover()
    current.third = pin

    def resume() -> Need | Action:
        step = after_root(
            current,
            store.recover(),
            data,
            strategy,
            (one, two),
            prior.POLICY,
            synthetic=False,
            settled_comparison=settled.reply,
        )
        assert isinstance(step, Need | Action)
        return step

    with pytest.raises(ValueError, match="Incomplete"):
        after_root(
            current, journal, data, strategy, (one, two), prior.POLICY, synthetic=False
        )
    for change in (
        {"checked": at - timedelta(seconds=1)},
        {"receipt": digest("other receipt")},
        {"request": digest("other request")},
        {"response": digest("other answer")},
        {"response_hash": digest("other id")},
        {"consumed": pin.consumed + 1},
        {"ticket": uuid4()},
    ):
        current.third = pin.model_copy(update=change)
        with pytest.raises(ValueError):
            resume()
    current.third = pin
    waiting = resume()
    assert isinstance(waiting, Need) and waiting.kind == "inventory"
    ready = waiting.source
    assert isinstance(ready, Prepared)
    rubric = Rubric(
        prior=fresh.BeforeArms(
            version="before-arms-v1",
            batch=order.key,
            collection=data.key,
            strategy=strategy.key,
            common=fresh.common_key(ready, ref.links),
            at=store.now,
            deadline=order.closes,
            evidence=receipt.evidence,
            inventory=plan.inventory,
        ),
        links=ref.links,
        criteria=("qualifications", "uncertainty"),
        inherited=digest(ready.pins),
        excluded_inventory=digest(ready.excluded),
    )
    store.append("inventory", 3, rubric.pack(), rubric.key)
    action = resume()
    assert isinstance(action, Action) and action.kind == "prepare"
    assert action.proposal.position == 4
    assert action.proposal.operation == uuid5(store.ticket.ticket, "control-v1/4")
    assert not store.rows and not store.spent
    assert previous.spent == pin.consumed


def test_rebuild_paid_comparison_under_new_history_authority() -> None:
    """Freeze the SC159 wire before building the SC160 view of the same sources."""
    ref, reading, old = acquire()
    data = collect(old)
    assert isinstance(data, fresh.Collection)
    prices, grants = price_and_grants(data)
    checked = reading.checked
    tick = timedelta(seconds=1)
    expiry = old.closes + tick
    original_use = prices.use.model_copy(update={"expires_at": expiry})
    saved = native.retained_history(prices, original_use, checked, old.closes, True)
    original, roots = drive(
        data.root(expected=data.key, deadline=old.closes, synthetic=True), range(1, 3)
    )
    bundle = native.comparison_bundle(
        original,
        native.selections((ref,)),
        saved,
        grants,
        at=checked,
        deadline=old.closes,
        cited=False,
    )
    old_strategy = native.ComparisonCustody(
        version="paired-strategy-v1",
        collection=data.key,
        proof=reading.receipt,
        at=checked,
        captured=bundle,
        grants=grants,
        reports=(ref,),
        target_kind="fresh",
    )
    predecessors = (roots[0], roots[1])
    (_, paid), _ = drive(
        fresh.shared(
            data,
            old_strategy,
            predecessors,
            expected_collection=data.key,
            expected_strategy=old_strategy.key,
            deadline=old.closes,
            synthetic=True,
        ),
        range(3, 4),
        subjects=2,
    )
    packet = strategy_request(bundle, checked)
    assert old_strategy.request() == packet
    assert paid[2].request_hash == packet.fingerprint
    ticket = uuid4()
    operation = uuid5(ticket, "control-v1/3")
    wire = Request.research(packet, operation, 3)
    _, stub = fixture(3)
    binding = wire.binding(operation, 3)
    remote = stub.remote.model_copy(
        update={"binding": binding, "response_id": paid[2].response_id}
    )
    reply = Reply(remote=remote, value=paid[2].value, bill=stub.bill)
    charge = wire.cost(prior.POLICY, operation, 3)
    pin = Mock(
        ticket=ticket,
        operation=operation,
        checked=checked,
        receipt=reading.receipt,
        request=sha256(wire.model_dump_json().encode()).hexdigest(),
        response=sha256(reply.model_dump_json().encode()).hexdigest(),
        response_hash=sha256(remote.response_id.encode("ascii")).hexdigest(),
        consumed=charge.usage_cost(binding.stage, reply.bill),
    )

    current = old.model_copy(
        update={
            "opens": expiry + tick,
            "closes": expiry + timedelta(minutes=5),
            "run": uuid4(),
        }
    )
    current.check(current.key)
    assert current.key != old.key and current.run != data.run
    assert expiry < current.opens < current.closes < prices.use.expires_at
    assert "paid_target_run" not in data.model_dump()
    target = fresh.Collection.model_validate_json(data.model_dump_json()).model_copy(
        update={
            "run": current.run,
            "paid_target_run": data.run,
            "evidence": digest("rebound source observations"),
        }
    )
    assert target.run == current.run and target.report_run == old.run
    assert target.key != data.key
    assert fresh.Collection.model_validate_json(target.model_dump_json()) == target

    # No new collector call or supplier model request.
    store, reviews = ref.resolve(
        expected=ref.key, deadline=current.closes, synthetic=True
    )
    left, right = (row for row in ref.outcomes if row.requested)
    assert left.binding_reference and left.binding_reference == right.binding_reference
    assert left.use_grant_reference and right.use_grant_reference
    manifest = UUID(left.binding_reference)
    store_grant = UUID(left.use_grant_reference)
    reviews_grant = UUID(right.use_grant_reference)
    reader = Mock(synthetic=True)
    reader.worker.ticket.lane = 2
    reader.worker.bridge.clock.return_value = current.opens
    reg = reader.worker.bridge.registration
    reg.third = pin
    reg.order.closes = current.closes
    reg.dispatch_retry = digest("retained sources")
    reg.comparison.receipt = digest("paid history and store")
    prefix = Mock(pin=reg.comparison)
    prefix.trace.key = reg.comparison.receipt
    prefix.history.data = saved
    prefix.store.data = Projected(store, None, None)
    prefix.reviews.data = Projected(reviews, None, None)
    prefix.reviews.slot = 54
    prefix.reviews.captured = ref.generated
    journal = Mock(ticket=Mock(ticket=uuid4(), lane=2))
    journal.draft_completion.return_value = checked + tick

    def rebuild(
        until: datetime,
        *,
        run: UUID = ref.run,
        source: UUID = manifest,
        historical: UUID | None = old.run,
    ) -> native.ComparisonCustody:
        subject = target.model_copy(update={"paid_target_run": historical})
        restored = fresh._resume(
            subject.root(expected=subject.key, deadline=current.closes, synthetic=True),
            1,
            predecessors,
        )
        if historical == data.run:
            assert restored == original
        else:
            assert restored.report.report_id != original.report.report_id
        use = saved.use.model_copy(update={"expires_at": until})
        history, (pair,) = inherited_comparison(
            reader, prefix, saved.request, use, (ref.descriptor.scope,)
        )
        item = capture(
            reading,
            old,
            group=1,
            descriptor=ref.descriptor,
            run=run,
            manifest=source,
            store_grant=store_grant,
            reviews_grant=reviews_grant,
            store=pair.store,
            reviews=pair.reviews,
            generated=pair.captured,
            at=checked,
            synthetic=True,
        )
        view = native.comparison_bundle(
            restored,
            native.selections((item,)),
            history,
            grants,
            at=checked,
            deadline=current.closes,
            cited=False,
        )
        return native.ComparisonCustody(
            version="paired-strategy-v1",
            collection=subject.key,
            proof=reading.receipt,
            at=checked,
            captured=view,
            grants=grants,
            reports=(item,),
            target_kind="fresh",
            paid_history_expiry=expiry,
        )

    with pytest.raises(ValueError, match="history authority"):
        rebuild(expiry)
    with pytest.raises(ValueError, match="price history rights"):
        rebuild(current.closes)
    renewed = rebuild(prices.use.expires_at)
    assert renewed.reports == old_strategy.reports
    before = history_evidence(bundle.histories[0])
    after = history_evidence(renewed.captured.histories[0])
    assert after.original_sha256 != before.original_sha256
    assert after.content_sha256 == before.content_sha256
    assert strategy_request(renewed.captured, checked) != packet
    assert renewed.request() == packet
    answer = _settled_comparison(reg, journal, renewed, reply, prior.POLICY)
    assert answer == paid[2]
    _, common = fresh._resume(
        fresh.shared(
            target,
            renewed,
            predecessors,
            expected_collection=target.key,
            expected_strategy=renewed.key,
            deadline=current.closes,
            synthetic=True,
        ),
        3,
        (answer,),
    )
    assert common == paid
    assert saved.use.expires_at == expiry
    assert renewed.captured.histories[0].snapshot.use == prices.use
    for invalid in (checked, prices.use.expires_at + tick):
        bad = renewed.model_copy(update={"paid_history_expiry": invalid})
        with pytest.raises(ValueError, match="historical price authorization"):
            _settled_comparison(reg, journal, bad, reply, prior.POLICY)
    for mismatch in (
        renewed.model_copy(update={"paid_history_expiry": None}),
        renewed.model_copy(update={"paid_history_expiry": expiry + tick}),
        rebuild(prices.use.expires_at, historical=None),
        rebuild(prices.use.expires_at, historical=uuid4()),
        rebuild(prices.use.expires_at, run=uuid4()),
        rebuild(prices.use.expires_at, source=uuid4()),
    ):
        assert mismatch.request() != packet
        with pytest.raises(ValueError, match="Unconfirmed comparison"):
            _settled_comparison(reg, journal, mismatch, reply, prior.POLICY)
