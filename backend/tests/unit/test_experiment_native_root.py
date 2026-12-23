"""Join the three physical source turns, with no synthetic candidate reports."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from test_experiment_lookup_retry import _retry
from test_experiment_review_handoff import _mark
from test_experiment_sealed_carry import sealed_case

from game_market_intel.research_reports.joint_contract import JointScope, JointStop
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_native import REQUIRED
from game_market_intel.services.experiment_native_reader import (
    Material,
    PendingReader,
    Reader,
    SealedReader,
)
from game_market_intel.services.experiment_native_root import (
    Grants,
    TargetTerms,
    _assemble,
    collect,
)
from game_market_intel.sources.itad_projection import ItadSnapshot

if TYPE_CHECKING:
    from test_experiment_native_reader import fixture, mapped_fixture
    from test_native_collection import subject
else:
    from tests.unit.test_experiment_native_reader import fixture, mapped_fixture
    from tests.unit.test_native_collection import subject


def approve(
    steam: JointScope, pair: Material, quote: ItadSnapshot, trace: Trace
) -> Grants:
    obj = steam.research_object
    scope = subject(obj.title, int(obj.canonical_source_id), REQUIRED)
    term = steam.use_versions[-1].retention_until
    price = scope.use_versions[-1].model_copy(update={"retention_until": term})
    assert quote.binding.itad_id == scope.bindings[-1].provider_id
    return Grants(
        scope.model_copy(update={"use_versions": (*steam.use_versions, price)}),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        trace.key,
    )


@pytest.mark.parametrize("mapped", (True, False))
def test_target_waits_for_independent_review_without_new_requests(
    monkeypatch: pytest.MonkeyPatch, mapped: bool
) -> None:
    if mapped:
        reader, steam, _, slots, wires = mapped_fixture(monkeypatch)
    else:
        reader, steam, _, _, slots, wires = fixture(monkeypatch, 2)
    w = reader.worker
    plan = reader.route.inventory[1].plan
    price = subject(plan.target.title, plan.target.steam, REQUIRED).use_versions[-1]
    price = price.model_copy(
        update={"retention_until": plan.closes + timedelta(days=1)}
    )
    terms = TargetTerms(steam, price, uuid4(), uuid4(), uuid4(), uuid4())
    terms.check(plan)
    for invalid in (
        replace(terms, price=terms.store),
        replace(terms, price_use=price.model_copy(update={"model_metrics": False})),
        replace(
            terms, price_use=price.model_copy(update={"retention_until": plan.closes})
        ),
    ):
        with pytest.raises(PermissionError):
            invalid.check(plan)
    assert not slots and not wires
    monkeypatch.setattr(Bridge, "current", lambda b: None)
    pending = PendingReader(
        w, reader.route, reader.parent, w.lease.until, reader.current
    )
    with pytest.raises(JointStop):
        pending.root(steam)
    pair, prices = asyncio.run(reader.root(steam))
    w = reader.worker
    pending = replace(pending, worker=w, until=w.lease.until)
    trace = w.trace()
    grants = terms.bind(plan, prices, trace)
    before = _assemble(reader, trace, steam, pair, prices, grants)
    restored, snapshot = pending.root(steam)
    assert (restored, snapshot) == (pair, prices)
    assert (
        _assemble(
            pending, trace, steam, restored, snapshot, terms.bind(plan, snapshot, trace)
        )
        == before
    )
    for denied in (42, 43, 50 if mapped else 47):

        def reject(*args: object) -> bool:
            return args[3] != denied

        with pytest.raises(JointStop):
            replace(pending, current=reject).root(steam)
    assert len(slots) == len(wires) == (7 if mapped else 8)


@pytest.mark.parametrize("mapped", (True, False))
def test_acquisition_recovers_same_unmodified_evidence_across_price_paths(
    monkeypatch: pytest.MonkeyPatch,
    mapped: bool,
) -> None:
    if mapped:
        reader, steam, _, slots, wires = mapped_fixture(monkeypatch)
    else:
        reader, steam, _, _, slots, wires = fixture(monkeypatch, 2)
    records: list[tuple[Material, ItadSnapshot, Grants]] = []

    def review(
        scope: JointScope, pair: Material, quote: ItadSnapshot, trace: Trace
    ) -> Grants:
        if not records:
            records.append((pair, quote, approve(scope, pair, quote, trace)))
        old, price, grants = records[0]
        assert (scope, pair, quote, trace.key) == (steam, old, price, grants.trace)
        return grants

    data = asyncio.run(collect(reader, steam, review))
    source, _, grants = records[0]
    stop = reader.run.worker.bridge.registration.order.closes
    assert data.generated == source.captured
    assert data.descriptor.scope == grants.scope
    rows = data.resolve(expected=data.key, deadline=stop, synthetic=True)
    assert tuple(r.source.stream for r in rows) == REQUIRED
    for before, after in zip((source.store, source.reviews), rows[:2], strict=True):
        assert before.source.source_id != after.source.source_id
        assert before.source.content_sha256 == after.source.content_sha256
        assert before.source.retrieved_at == after.source.retrieved_at
        assert [(f.locator, f.statement) for f in before.facts] == [
            (f.locator, f.statement) for f in after.facts
        ]
    assert [o.authorized_dispatch_count for o in data.outcomes if o.requested] == [
        1,
        4,
        2 if mapped else 3,
    ]
    first = next(data.root(expected=data.key, deadline=stop, synthetic=True))
    restarted = replace(reader, run=replace(reader.run))
    rebuilt = asyncio.run(collect(restarted, steam, review))
    assert rebuilt == data
    second = next(rebuilt.root(expected=data.key, deadline=stop, synthetic=True))
    assert first.ordinal == second.ordinal == 1
    assert first.packet.fingerprint == second.packet.fingerprint
    assert len(slots) == len(wires) == (7 if mapped else 8)


@pytest.mark.parametrize(
    "fault",
    (
        "trace",
        "terms",
        "wrong_app",
        "grant",
        "old_id",
        "changed_fact",
        "bad_parse",
        "moved_clock",
        "changed_approval",
        "order",
        "retry",
        "expense",
        "scope",
        "expired",
        "revoked",
    ),
)
def test_unsafe_root_is_rejected(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    reader, scope, _, _, slots, wires = fixture(monkeypatch, 2)
    pair, prices = asyncio.run(reader.root(scope))
    w = reader.run.worker
    trace = w.trace()
    grant = approve(scope, pair, prices, trace)
    if fault == "trace":
        grant = replace(grant, trace="d" * 64)
    elif fault == "terms":
        u = grant.scope.use_versions
        altered = (
            u[0].model_copy(
                update={"retention_until": w.ticket.deadline + timedelta(days=4)}
            ),
            *u[1:],
        )
        grant = replace(
            grant, scope=grant.scope.model_copy(update={"use_versions": altered})
        )
    elif fault == "wrong_app":
        prices = prices.model_copy(
            update={"binding": prices.binding.model_copy(update={"steam_app_id": 123})}
        )
    elif fault == "grant":
        grant = replace(grant, price=grant.store)
    elif fault == "old_id":
        pair = replace(
            pair,
            store=replace(
                pair.store,
                source=pair.store.source.model_copy(
                    update={"source_id": "src-" + "0" * 12}
                ),
            ),
        )
    elif fault == "changed_fact":
        row = pair.store
        pair = replace(
            pair,
            store=replace(
                row,
                facts=(
                    row.facts[0].model_copy(update={"statement": "changed"}),
                    *row.facts[1:],
                ),
            ),
        )
    elif fault == "bad_parse":
        pair = replace(pair, reviews=replace(pair.reviews, received=None))
    elif fault == "moved_clock":
        pair = replace(pair, captured=pair.captured + timedelta(seconds=1))
    elif fault == "changed_approval":
        trace = trace.model_copy(update={"approval": "a" * 64})
        grant = replace(grant, trace=trace.key)
    elif fault == "expired":
        later = pair.captured + timedelta(seconds=120)
        reader = replace(
            reader,
            run=replace(
                reader.run,
                worker=replace(
                    w,
                    lease=w.lease.model_copy(
                        update={"until": later + timedelta(seconds=30)}
                    ),
                    bridge=replace(w.bridge, clock=lambda: later),
                ),
            ),
        )
    elif fault == "revoked":
        reader = replace(reader, current=lambda *args: False)
    else:
        a, b, *later_rows = trace.receipts
        if fault == "order":
            a, b = b, a
        elif fault == "retry":
            a = a.model_copy(update={"permit": b.permit})
        elif fault == "expense":
            a = a.model_copy(update={"cost_nano": 1})
        elif fault == "scope":
            a = a.model_copy(update={"scope": b.scope})
        else:
            raise AssertionError
        trace = trace.model_copy(update={"receipts": (a, b, *later_rows)})
        grant = replace(grant, trace=trace.key)
    with pytest.raises((ValueError, PermissionError, JointStop)):
        _assemble(reader, trace, scope, pair, prices, grant)
    assert len(slots) == 8 and len(wires) == 8


@pytest.mark.parametrize("change", ("eligibility", "coverage", "fact", "counts"))
def test_original_permission_cannot_authorize_changed_projection(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    from game_market_intel.research_reports.joint_projection import _fact

    reader, scope, _, _, slots, wires = fixture(monkeypatch, 2)
    pair, quote = asyncio.run(reader.root(scope))
    trace = reader.run.worker.trace()
    grant = approve(scope, pair, quote, trace)
    approved = grant.pin(reader, scope, pair, quote)
    guarded = replace(reader, current=lambda w, h, r, n, pin: pin == approved)
    _assemble(guarded, trace, scope, pair, quote, grant)
    row = pair.reviews
    f, *other = row.facts
    if change == "eligibility":
        row = replace(
            row,
            facts=(
                f.model_copy(update={"model_eligible": not f.model_eligible}),
                *other,
            ),
        )
    elif change == "coverage":
        row = replace(row, limitations=(*row.limitations, "Different coverage."))
    elif change == "counts":
        assert row.received is not None and row.excluded is not None
        row = replace(row, received=row.received + 1, excluded=row.excluded + 1)
    else:
        rewritten = _fact(
            row.source,
            f.kind,
            f.section_id,
            f.locator,
            "Changed.",
            f.model_eligible,
            language=f.language,
            polarity=f.polarity,
        )
        row = replace(row, facts=(rewritten, *other))
    changed = replace(pair, reviews=row)
    with pytest.raises(JointStop):
        _assemble(guarded, trace, scope, changed, quote, grant)
    assert len(slots) == len(wires) == 8


@pytest.mark.parametrize("mapped", (True, False))
def test_quote_must_follow_final_request(
    monkeypatch: pytest.MonkeyPatch, mapped: bool
) -> None:
    if mapped:
        reader, scope, _, slots, wires = mapped_fixture(monkeypatch)
    else:
        reader, scope, _, _, slots, wires = fixture(monkeypatch, 2)
    pair, quote = asyncio.run(reader.root(scope))
    trace = reader.run.worker.trace()
    prefix = trace.receipts[:5]
    *earlier, prices = trace.receipts[5:]
    then = prices.issued - timedelta(seconds=1)
    start = tuple(
        a.model_copy(update={"issued": then, "observed": then})
        for a in (*prefix, *earlier)
    )
    trace = trace.model_copy(update={"receipts": (*start, prices)})
    grants = approve(scope, pair, quote, trace)
    _assemble(reader, trace, scope, pair, quote, grants)
    premature = quote.model_copy(update={"retrieved_at": then})
    with pytest.raises(JointStop):
        _assemble(reader, trace, scope, pair, premature, grants)
    assert len(slots) == len(wires) == (7 if mapped else 8)


def _sealed_lane(reader: Reader, *, retry: bool) -> Reader:
    """Bind the synthetic ledger and clock to an SC149 or SC150 registration."""
    signed = sealed_case()[3].target.continuation
    assert signed and signed.draft and signed.sealed
    w = reader.worker
    packet = w.bridge.registration
    prior = packet.order.opens - timedelta(seconds=1)
    link = signed.model_copy(
        update={
            "allocation": reader.route.allocation.key,
            "until": packet.order.closes,
            "draft": signed.draft.model_copy(update={"completed": prior}),
            "sealed": signed.sealed.model_copy(update={"withdrawn": prior}),
            "lookup_retry": (
                _retry(tuple(uuid4() for _ in range(14))) if retry else None
            ),
        }
    )
    reg = packet.model_copy(update={"continuation": link})
    approval = w.bridge.approval
    approval = replace(approval, scope=replace(approval.scope, seal=reg.seal))
    bridge = replace(w.bridge, registration=reg, approval=approval)
    return replace(
        reader,
        run=replace(reader.run, worker=replace(w, bridge=bridge)),
        route=replace(reader.route, registration=reg.seal),
    )


@pytest.mark.parametrize(("retry", "limit"), ((False, 18), (True, 34)))
def test_price_assembly_and_replay_enforce_the_sealed_lookup_limit(
    monkeypatch: pytest.MonkeyPatch, retry: bool, limit: int
) -> None:
    reader, scope, _, _, slots, wires = fixture(monkeypatch, 2)
    pair, quote = asyncio.run(reader.root(scope))
    reader = _sealed_lane(reader, retry=retry)
    monkeypatch.setattr(Bridge, "current", lambda b: None)
    w = reader.worker
    original = w.trace()
    rows = original.receipts
    assert slots == list(range(42, 50))
    mark = _mark(w.ticket, 1, reader.parent, "collection", 0, "a" * 64, b"fixture")
    for seconds in (18, 18.001, 34, 34.001):
        end = rows[5].issued + timedelta(seconds=seconds)
        worker = replace(w, bridge=replace(w.bridge, clock=lambda: end))
        live = replace(reader, run=replace(reader.run, worker=worker))
        pending = PendingReader(
            worker, live.route, live.parent, worker.lease.until, live.current
        )
        sealed = SealedReader(
            worker,
            live.route,
            mark.model_copy(update={"recorded": end}),
            worker.lease.head,
            worker.lease.until,
            live.current,
        )
        tail = rows[-1].model_copy(update={"observed": end})
        trace = original.model_copy(update={"receipts": (*rows[:-1], tail)})
        captured = replace(pair, captured=end)
        grant = approve(scope, captured, quote, trace)
        args = (trace, scope, captured, quote, grant)
        if seconds > limit:
            for source in (live, pending, sealed):
                with pytest.raises(JointStop, match="internal_contract"):
                    _assemble(source, *args)
        else:
            data = _assemble(live, *args)
            assert _assemble(pending, *args) == _assemble(sealed, *args) == data
    assert len(slots) == len(wires) == 8


def test_reviewed_shared_steam_grant(monkeypatch: pytest.MonkeyPatch) -> None:
    reader, scope, _, _, _, _ = fixture(monkeypatch, 2)
    pair, quote = asyncio.run(reader.root(scope))
    trace = reader.run.worker.trace()
    grants = approve(scope, pair, quote, trace)
    shared = replace(grants, reviews=grants.store)
    data = _assemble(reader, trace, scope, pair, quote, shared)
    assert [o.use_grant_reference for o in data.outcomes if o.requested] == [
        str(shared.store),
        str(shared.store),
        str(shared.price),
    ]
