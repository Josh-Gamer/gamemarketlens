"""Reconstruct an expired, unsigned proposal from synthetic collector bytes."""

import asyncio
from dataclasses import asdict, replace
from datetime import timedelta
from hashlib import sha256
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
import test_experiment_lookup_operator as lookup
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_fresh_run import setup
from test_experiment_lookup_retry import _retry
from test_experiment_native_capacity import contacts
from test_experiment_native_strategy import previous, record, review
from test_experiment_observer_retry import _expired, _observer
from test_experiment_sealed_carry import sealed_case

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ProjectionCitation,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services.experiment_acquisition import Acquisition
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_native_reader import Reader
from game_market_intel.services.experiment_native_replay import FreshLane, bind
from game_market_intel.services.experiment_native_root import _assemble
from game_market_intel.services.experiment_prefix_decision import SourceReview
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_steps import Document
from game_market_intel.storage.postgresql.evaluation_store import Method
from tools.experiment_observer_inventory import (
    InventoryCheck,
    Projection,
    _Original,
    inspect_collection,
)
from tools.experiment_sealed_transfer import verify
from tools.experiment_transfer import retry_inventory

pair = prior.pair
type Example = tuple[_Original, tuple[Projection, ...]]


def _history(
    reader: Reader, permits: tuple[UUID, ...]
) -> tuple[SourceReview, cap.Report]:
    """Use a genuinely retained first lane and 14 previously spent contacts."""
    route = reader.route
    first, second = route.inventory
    plan = first.plan
    target = plan.target
    assert target.notice
    study, sample = uuid4(), uuid4()
    approval = digest("historical purchase")
    opens = plan.opens - timedelta(seconds=4)
    notice = target.notice.model_copy(
        update={
            "subject": ReleaseNotice.binding(
                plan.owner, study, approval, sample, target.title, target.steam
            ),
            "checked": opens,
            "released": opens.date(),
        }
    )
    old = plan.model_copy(
        update={
            "target": target.model_copy(update={"sample": sample, "notice": notice}),
            "opens": opens,
            "approval": approval,
            "study": study,
            "run": uuid4(),
        }
    )
    a, b = route.allocation.lanes
    cutoff = opens - timedelta(hours=1)
    prior = replace(first, generated=cutoff, plan=old)
    earlier = route.allocation.model_copy(
        update={"lanes": (a.model_copy(update={"plan": old.key}), b)}
    )
    historical = replace(route, allocation=earlier, inventory=(prior, second))
    report = previous(replace(reader, route=historical))
    saved = cap.SealedSources(
        allocation=earlier.key, plan=old, report=report, sealed=report.checked
    )
    prior_calls = frozenset(x.permit for x in report.trace.receipts)
    first = replace(
        first,
        generated=cutoff,
        permits=first.permits | prior_calls | frozenset(uuid4() for _ in range(6)),
        prior=contacts(7, 32, 3),
    )
    second = replace(second, permits=frozenset(permits), prior=contacts(0, 14, 3))
    lanes = tuple(
        lane.model_copy(
            update={
                "prior": state.prior,
                "issued": len(state.permits),
                "inventory_key": cap.inventory(state.permits),
                "original_cutoff": state.generated,
                "normal_ceiling": ceiling,
                "retained": retained,
            }
        )
        for state, lane, ceiling, retained in (
            (first, a, 32, saved),
            (second, b, 28, None),
        )
    )
    order = route.allocation.model_copy(
        update={
            "lanes": lanes,
            "prior_permits": cap.inventory(first.permits | second.permits),
            "maximum": contacts(7, 92, 6),
        }
    )
    current = record(review(plan, cutoff, plan.opens), report.trace, plan.opens)
    return SourceReview(order, (first, second), order.ledger), current


def _acquire(patch: pytest.MonkeyPatch) -> Example:
    run, slots, wires = setup(patch)
    s, w = run.sources, run.worker
    steps = Acquisition(w, w.lease.head, run.executor, run.resources, None)
    original = Reader(steps, s.route, lambda *args: True)
    permits = tuple(uuid4() for _ in range(14))
    sources, report = _history(original, permits)
    link = sealed_case()[3].target.continuation
    assert link and link.draft and link.sealed
    reg = w.bridge.registration
    before = reg.order.opens - timedelta(seconds=1)
    signed = link.model_copy(
        update={
            "until": reg.order.closes,
            "allocation": sources.order.key,
            "draft": link.draft.model_copy(
                update={"completed": before, "trace": report.receipt}
            ),
            "sealed": link.sealed.model_copy(update={"withdrawn": before}),
            "lookup_retry": _retry(permits),
        }
    )
    packet = reg.model_copy(update={"continuation": signed})
    head = bind(packet, s.previous, (report,), sources, w.ticket.opens)
    ticket = w.ticket.model_copy(update={"binding": head})
    seal = replace(w.bridge.approval.scope, seal=packet.seal)
    authorized: list[int] = []

    def approval(scope: object, method: str, target: object) -> bool:
        assert scope == seal and method == "authorized"
        assert target == (ticket.ticket, head)
        assert len(authorized) == len(wires) == len(slots) - 1
        authorized.append(slots[-1])
        return True

    factory = MagicMock()
    factory.return_value.__enter__.return_value.evaluation.apply.side_effect = approval
    bridge = replace(
        w.bridge,
        factory=factory,
        registration=packet,
        approval=replace(w.bridge.approval, scope=seal),
    )
    worker = replace(
        w, bridge=bridge, ticket=ticket, lease=w.lease.model_copy(update={"head": head})
    )
    route = replace(
        s.route,
        allocation=sources.order,
        inventory=sources.live,
        registration=packet.seal,
    )
    reader = replace(
        original, route=route, run=replace(steps, worker=worker, head=head)
    )
    rows: list[Projection] = []
    backend = Bridge.apply

    def capture(self: Bridge, method: Method, *args: object) -> object:
        assert args[:2] == worker.target
        result = backend(self, method, *w.target, *args[2:])
        if method == "turn" and args[-2] == "enter":
            first = args[-4]
            assert type(first) is int
            _, seconds = turn(signed.paths[1], first, lookup_retry=True)
            return dict(outcome="running", remaining_ms=seconds * 1000)
        if method == "source_save":
            key, generation, raw = args[2], args[3], args[-1]
            assert isinstance(raw, bytes) and isinstance(result, bytes)
            assert isinstance(key, UUID) and type(generation) is int
            doc = Document.model_validate_json(raw)
            rows.append(
                Projection(
                    doc.sample,
                    doc.slot,
                    doc.binding,
                    doc.ticket,
                    doc.prior,
                    key,
                    generation,
                    self.clock(),
                    result,
                    raw,
                )
            )
        return result

    patch.setattr(Bridge, "apply", capture)
    terms = s.plan.root
    pair, quote = asyncio.run(reader.root(terms.steam))
    trace = reader.worker.trace()
    grants = terms.bind(sources.live[1].plan, quote, trace)
    data = _assemble(reader, trace, terms.steam, pair, quote, grants)
    prior, fresh = sources.live
    final = replace(sources, live=(prior, replace(fresh, generated=data.generated)))
    lane = FreshLane(packet, s.previous, (report,), final, data, trace)
    proposal = s.plan.proposal(lane, ticket, bridge.clock())
    assert slots == authorized == list(range(42, 50)) and len(wires) == 8
    manifest = ",".join(f"{r.slot}/{sha256(r.content).hexdigest()}" for r in rows)
    witness = Witness(
        **proposal.model_dump(),
        inventory=sha256(manifest.encode()).hexdigest(),
        proposed=bridge.clock(),
        approved=None,
    )
    stop = bridge.clock() + timedelta(minutes=5)
    closed = ticket.model_copy(update={"stopped": stop})
    prior_ids = prior.permits | fresh.permits
    assert len(prior_ids) == 64
    context = _Original(
        packet,
        closed,
        witness,
        trace,
        s.plan,
        sources,
        s.previous,
        (report,),
        prior_ids,
    )
    return context, tuple(rows)


@pytest.fixture(scope="module")
def example() -> Example:
    with pytest.MonkeyPatch.context() as patch:
        return _acquire(patch)


def _read(original: _Original, rows: tuple[Projection, ...]) -> InventoryCheck:
    return inspect_collection(
        packet=original.packet,
        ticket=original.ticket,
        proposal=original.proposal,
        trace=original.trace,
        projections=rows,
        plan=original.plan,
        sources=original.sources,
        previous=original.previous,
        earlier=original.earlier,
        seen=original.seen,
    )


def test_unsigned_proposal_at_original_time(example: Example) -> None:
    old, rows = example
    result = _read(old, rows)
    assert result.verified and result.reason == "verified_unsigned"
    assert all(
        g.verified and g.checksum == r.checksum.hex()
        for g, r in zip(result.groups, rows, strict=True)
    )
    assert result.checked and result.inventory and result.receipt
    assert result.review and result.scope and result.proof
    assert result.cutoff == Document.model_validate_json(rows[2].content).captured
    assert old.ticket.stopped and old.proposal.approved is None
    assert str(old.ticket.ticket) not in str(asdict(result))
    assert str(old.trace.owner) not in str(asdict(result))
    assert _read(old, rows) == result


@pytest.mark.parametrize("field", ["scope", "review", "proof", "receipt", "inventory"])
def test_recomputes_proposal_digests(example: Example, field: str) -> None:
    old, rows = example
    changed = old.proposal.model_copy(update={field: digest("other")})
    result = _read(replace(old, proposal=changed), rows)
    assert not result.verified and result.reason == "proposal"
    assert asdict(result)[field] is False and result.cutoff is None


def test_no_late_approval_or_replacement_authority(example: Example) -> None:
    old, rows = example
    w = old.proposal
    expiry = old.trace.receipts[0].issued + timedelta(seconds=180)
    for changed in (
        replace(old, seen=frozenset()),
        replace(old, previous=(digest("different"),)),
        replace(old, earlier=()),
        replace(old, ticket=old.ticket.model_copy(update={"stopped": None})),
        replace(old, proposal=w.model_copy(update={"checked": expiry})),
        replace(old, proposal=w.model_copy(update={"proposed": expiry})),
        replace(old, proposal=w.model_copy(update={"approved": w.proposed})),
        replace(old, proposal=w.model_copy(update={"prior": digest("wrong")})),
        replace(old, plan=old.plan.model_copy(update={"ticket": uuid4()})),
        replace(old, trace=old.trace.model_copy(update={"receipts": ()})),
    ):
        result = _read(changed, rows)
        assert not result.verified and result.cutoff is None
        assert not any(g.verified for g in result.groups)


@pytest.mark.parametrize("index", [0, 1, 2])
def test_independent_group_checks(example: Example, index: int) -> None:
    old, rows = example
    row = rows[index]
    invalid = b'{"restricted": "nonpublic text"}'
    for bad in (
        replace(row, ticket=uuid4()),
        replace(row, sample=uuid4()),
        replace(row, binding=digest("other")),
        replace(row, checksum=b"x" * 32),
        replace(row, content=invalid, checksum=sha256(invalid).digest()),
        replace(row, recorded=old.proposal.checked + timedelta(seconds=1)),
        replace(row, generation=0),
    ):
        result = _read(old, (*rows[:index], bad, *rows[index + 1 :]))
        assert not result.verified and result.scope is None
        assert sum(g.verified for g in result.groups) == 2
        assert result.groups[index].status == "invalid"
        assert "nonpublic text" not in str(asdict(result))
    for partial in ((*rows, row), (*rows[:index], *rows[index + 1 :])):
        result = _read(old, partial)
        assert not result.verified and not result.groups[index].verified
        assert sum(g.verified for g in result.groups) == 2
    repeated = replace(rows[1], generation=rows[0].generation)
    rejected = _read(old, (rows[0], repeated, rows[2]))
    assert not rejected.verified and rejected.reason == "projection_order"


def test_registered_citation_survives_independent_readback(pair: prior.Example) -> None:
    reader = MagicMock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    books = pair.study[1].sealed_books
    assert books
    gap = lookup._interruption(pair, tuple(uuid4() for _ in range(6)))
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(gap)]
    base, charged = retry_inventory(
        reader, books.registration, pair.study[3].target, digest("risk")
    )
    expired, approval = lookup._successor(pair, base)
    eight = tuple(uuid4() for _ in range(8))
    retry = _observer(base, (*charged, *eight), expired.seal, expired.targets[1].sample)
    observed = retry.observer
    assert observed
    closed = _expired(expired, approval, retry, eight)
    signatures = digest("root store"), digest("root reviews"), digest("root price")
    raw = f"42/{signatures[0]},43/{signatures[1]},47/{signatures[2]}"
    item = ProjectionCitation(
        version="closed-projection-v1",
        prior=digest("old bound"),
        checked=expired.order.opens - timedelta(minutes=4),
        cutoff=expired.order.opens - timedelta(minutes=5),
        scope=digest("original scope"),
        receipt=digest("original calls"),
        review=digest("original check"),
        proof=observed.proposal,
        check=digest("separate inspection"),
        inventory=sha256(raw.encode("ascii")).hexdigest(),
        checksums=signatures,
        until=expired.order.closes,
    )
    cited = observed.model_copy(update={"citation": item})
    registered = retry.model_copy(update={"observer": cited})
    packet, grant = lookup._successor(
        pair, registered, lookup_approval=approval.approval
    )
    link, pin = grant.transfer, grant.expected
    assert link and packet.citation == item and packet.seal == pin.seal
    evidence = (
        *closed,
        approval.expected.rights,
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.inventory,
        list(signatures),
        item.cutoff,
        item.checked,
    )

    def supply(receipt: object, found: bool) -> None:
        reader.reset_mock()
        reader.execute.side_effect = [
            prior._row(row)
            for row in (pair.previous(), receipt, gap, (True,) if found else None)
        ]

    for found in (False, True):
        supply(evidence, found)
        verify(reader, link, pin, packet.trial, found)
        assert reader.execute.call_count == 4
        query, args = reader.execute.call_args_list[1].args
        assert set(query.compile().params) == args.keys()
        assert args["fresh"] == pin.seal and args["destination"] == pin.ticket
        assert args["retry"] == registered.model_dump_json()
        assert args["lookup"] == base.model_dump_json()
        assert "d.checksum" in str(query) and ".content" not in str(query)
        assert "transaction_read_only" in str(query)
        assert "{observer,citation,until}" in str(query)
        assert "d.recorded<=z.checked" in str(query)
    for bad in (None, closed, (*evidence, None)):
        supply(bad, True)
        with pytest.raises(PermissionError):
            verify(reader, link, pin, packet.trial, True)
    for index, value in (
        (12, digest("changed proof")),
        (13, pin.rights),
        (14, pin.head),
        (15, item.cutoff),
        (16, digest("changed scope")),
        (17, digest("changed receipt")),
        (18, digest("changed review")),
        (19, digest("wrong inventory")),
        (20, list(reversed(signatures))),
        (21, item.checked),
        (22, item.checked + timedelta(seconds=1)),
    ):
        supply((*evidence[:index], value, *evidence[index + 1 :]), False)
        with pytest.raises(PermissionError, match="registered source evidence"):
            verify(reader, link, pin, packet.trial, False)
    wrong = pin.model_copy(update={"expires": pin.expires + timedelta(seconds=1)})
    supply(evidence, False)
    with pytest.raises(PermissionError, match="citation interval"):
        verify(reader, link, wrong, packet.trial, False)
    reader.execute.assert_called_once()
