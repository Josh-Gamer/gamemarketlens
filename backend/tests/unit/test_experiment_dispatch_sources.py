"""SC155. Signed review citations with synthetic projections and no live calls."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from test_experiment_native_capacity import contacts, proposal, report
from test_experiment_native_strategy import record
from test_experiment_supplement import acquire

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services.experiment_fresh_plan import ScreeningBasis
from game_market_intel.services.experiment_native_strategy import Result
from game_market_intel.services.experiment_prefix_decision import (
    SourceReview,
    interrupted_inventory,
)
from game_market_intel.services.experiment_supplement import capture


def test_cite_four_closed_reviews_without_reissuing_a_permit() -> None:
    data, initial, _ = acquire()
    allocation, (first, second) = proposal()
    study, sample, approval = uuid4(), uuid4(), digest("prior authority")
    target = second.plan.target
    assert target.notice
    binding = target.notice.binding(
        second.plan.owner, study, approval, sample, target.title, target.steam
    )
    notice = target.notice.model_copy(update={"subject": binding})
    old = second.plan.model_copy(
        update={
            "run": uuid4(),
            "study": study,
            "approval": approval,
            "target": target.model_copy(update={"sample": sample, "notice": notice}),
        }
    )
    cutoff = initial.rules.cutoff
    rows = tuple(
        row.model_copy(update={"permit": uuid4()}) for row in initial.trace.receipts
    )
    first_two, last_four = rows[:2], rows[2:]
    past = old.opens - timedelta(seconds=1)
    inherited = initial.trace.model_copy(
        update={
            "owner": old.owner,
            "study": uuid4(),
            "sample": uuid4(),
            "receipts": tuple(
                row.model_copy(update={"issued": past, "observed": past})
                for row in first_two
            ),
        }
    )
    prefix = tuple(uuid4() for _ in range(22))
    paid = tuple(row.permit for row in inherited.receipts)
    lane = allocation.lanes[1].model_copy(
        update={
            "plan": old.key,
            "comparison_receipt": inherited.key,
            "reused_at": cutoff,
            "issued": 24,
            "prior": contacts(0, 24, 3),
            "normal_ceiling": 28,
            "inventory_key": cap.inventory(frozenset((*prefix, *paid))),
        }
    )
    original = allocation.model_copy(update={"lanes": (allocation.lanes[0], lane)})
    basis = ScreeningBasis(
        method=initial.rules.method,
        permission=initial.rules.permission,
        criteria=initial.rules.criteria,
        target_features=initial.rules.target_features,
        captured=old.opens,
        entries=initial.directory.entries,
        facts=initial.review.assessments,
        through=old.closes,
    )
    fresh = Mock(previous=(digest("previous"),))
    fresh.data.generated = cutoff
    fresh.data.key = digest("original strategy scope")
    fresh.sources.order = original
    fresh.sources.live = (first, replace(second, plan=old))
    packet = fresh.registration
    packet.third = None
    packet.citation.cutoff = cutoff
    screening = basis.resolve(fresh, initial.review.reviewed)
    app = screening.directory.entries[0].steam
    trace = initial.trace.model_copy(
        update={
            "owner": old.owner,
            "study": old.study,
            "sample": old.target.sample,
            "approval": old.approval,
            "receipts": tuple(
                row.model_copy(
                    update={
                        "scope": cap.binding(
                            original, lane, app, row.call, screening.reviewed
                        )
                    }
                )
                for row in last_four
            ),
        }
    )
    prior = replace(record(screening, trace, initial.checked), inherited=inherited)
    saved = cap.SealedSources(
        allocation=original.key,
        plan=old,
        report=prior,
        sealed=prior.checked + timedelta(seconds=1),
        collection=fresh.data.key,
    )
    keys = frozenset((*prefix, *paid, *(row.permit for row in trace.receipts)))
    now = old.opens + timedelta(minutes=1)
    current = second.plan.model_copy(update={"opens": now})
    second = replace(
        second,
        plan=current,
        prior=contacts(0, 28, 3),
        permits=keys,
        generated=cutoff,
    )
    held = lane.model_copy(
        update={
            "plan": current.key,
            "prior": second.prior,
            "issued": 28,
            "retained": saved,
            "inventory_key": cap.inventory(keys),
        }
    )
    order = allocation.model_copy(
        update={
            "lanes": (allocation.lanes[0], held),
            "prior_permits": cap.inventory(keys | first.permits),
            "maximum": contacts(7, 86, 6),
        }
    )
    live = (first, second)
    source = SourceReview(order, live, order.ledger)
    retry = Mock(
        comparison=Mock(
            receipt=inherited.key,
            permits=paid,
            history=cap.inventory(frozenset(prefix)),
        ),
        permit=prefix[13],
        identities=frozenset((*paid, prefix[13])),
        dispatch_retry=digest("closed registration"),
        history=cap.inventory(keys),
    )
    retry.observer.citation = packet.citation
    packet.comparison = retry.comparison
    packet.dispatch_retry = retry.dispatch_retry
    packet.acquisition_seconds = 180
    packet.effective_path.return_value = ()
    assert interrupted_inventory(source, retry) == retry.history
    assert not held.remaining() and len(lane.remaining()) == 4
    with pytest.raises(PermissionError, match="cannot issue"):
        cap.binding(order, held, app, last_four[0].call, screening.reviewed)
    cap.budget(
        order,
        (first, replace(second, generated=None)),
        approved=order.key,
        ledger=order.ledger,
    )

    fresh.sources = source
    fresh.data.key = digest("current strategy scope")
    renewed = basis.model_copy(
        update={
            "captured": now,
            "facts": tuple(
                x.model_copy(update={"expires": x.expires + timedelta(hours=1)})
                for x in basis.facts
            ),
        }
    )
    selected = renewed.resolve(fresh, now)
    cited = replace(record(selected, trace, now), inherited=inherited)
    earlier = report(order, first.plan, 0)
    spent = cap.before_strategy(
        order,
        live,
        (earlier, cited),
        lane=2,
        approved=order.key,
        ledger=order.ledger,
        at=now,
    )
    assert spent == cap.amounts(order.lanes[0].remaining())
    assert cited.receipt == prior.receipt and cited.reviewed != prior.reviewed
    assert cited.evidence == (*inherited.receipts, *trace.receipts)

    store, reviews = data.resolve(
        expected=data.key, deadline=old.closes, synthetic=True
    )
    left, right = (o for o in data.outcomes if o.requested)
    assert left.binding_reference
    assert left.use_grant_reference and right.use_grant_reference
    item = capture(
        prior,
        old,
        group=1,
        descriptor=data.descriptor,
        run=data.run,
        manifest=UUID(left.binding_reference),
        store_grant=UUID(left.use_grant_reference),
        reviews_grant=UUID(right.use_grant_reference),
        store=store,
        reviews=reviews,
        generated=data.generated,
        at=prior.checked,
        registration=packet,
        synthetic=True,
    )
    result = Result((earlier, cited), Mock(reports=(item,), proof=trace.key, at=now))
    result.verify_acquisitions(current, packet, saved, synthetic=True)
    packet.third = Mock(checked=now, receipt=digest("different receipt"))
    with pytest.raises(PermissionError, match="Unbound sealed review projection"):
        result.verify_acquisitions(current, packet, saved, synthetic=True)
    packet.third = None

    retry.dispatch_retry = None
    with pytest.raises(PermissionError):
        interrupted_inventory(source, retry)
    retry.dispatch_retry = packet.dispatch_retry
    with pytest.raises(PermissionError):
        changed = replace(second, permits=keys.difference({last_four[0].permit}))
        interrupted_inventory(replace(source, live=(first, changed)), retry)
    with pytest.raises(PermissionError):
        saved.confirm(replace(cited, inherited=None), (app,))
    with pytest.raises(PermissionError):
        swapped = replace(cited, trace=trace.model_copy(update={"sample": uuid4()}))
        saved.confirm(swapped, (app,))
    with pytest.raises(PermissionError):
        stale = saved.model_copy(
            update={"sealed": last_four[0].issued + timedelta(seconds=180)}
        )
        result.verify_acquisitions(current, packet, stale, synthetic=True)
    with pytest.raises(PermissionError):
        altered = renewed.model_copy(update={"through": now})
        altered.resolve(fresh, now)
    with pytest.raises(PermissionError):
        renewed.resolve(fresh, current.closes)
    packet.effective_path.return_value = (54,)
    with pytest.raises(PermissionError):
        result.verify_acquisitions(current, packet, saved, synthetic=True)
