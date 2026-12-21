"""A transferred ticket must inherit every attempt without buying capacity."""

from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from test_experiment_native_capacity import LEDGER, PRIOR, contacts, proposal, report

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_release import (
    ReleaseNotice,
)
from game_market_intel.services import experiment_native_capacity as cap
from game_market_intel.services.experiment_capabilities import Plan
from game_market_intel.services.experiment_prefix_decision import SourceReview
from tools.experiment_transfer_inventory import allocation


def _new(prior: Plan, study: UUID) -> Plan:
    subject = prior.target
    approval = digest(str(study))
    sample = uuid4()
    assert subject.notice
    notice = subject.notice.model_copy(
        update={
            "subject": ReleaseNotice.binding(
                prior.owner, study, approval, sample, subject.title, subject.steam
            )
        }
    )
    return prior.model_copy(
        update={
            "approval": approval,
            "study": study,
            "run": uuid4(),
            "opens": prior.closes + timedelta(minutes=1),
            "closes": prior.closes + timedelta(hours=1),
            "target": subject.model_copy(update={"sample": sample, "notice": notice}),
        }
    )


@pytest.mark.parametrize(
    "fault",
    ["none", "lost", "repeat", "past", "quota", "low", "binding", "stale", "account"],
)
def test_transferred_reserve_preserves_exposure(fault: str) -> None:
    order, states = proposal()
    states = (states[0], replace(states[1], generated=None))
    receipt = report(order, states[0].plan, 0)
    study = uuid4()
    plans = tuple(_new(s.plan, study) for s in states)
    original = order.key
    rows = receipt.trace.receipts
    if fault == "lost":
        rows = rows[:-1]
    elif fault == "repeat":
        rows = (*rows[:-1], rows[-1].model_copy(update={"permit": rows[0].permit}))
    elif fault == "past":
        rows = (*rows[:-1], rows[-1].model_copy(update={"permit": min(PRIOR)}))
    elif fault == "quota":
        order = order.model_copy(update={"maximum": contacts(7, 78, 6)})
    elif fault == "binding":
        rows = (*rows[:-1], rows[-1].model_copy(update={"scope": digest("other")}))
    elif fault == "stale":
        plans = (states[0].plan, plans[-1])
    elif fault == "account":
        plans = (plans[0].model_copy(update={"owner": uuid4()}), plans[-1])
    elif fault == "low":
        order = order.model_copy(
            update={"reserve": order.reserve.model_copy(update={"store": 1})}
        )
        original = order.key
        receipt = report(order, states[0].plan, 0)
        rows = receipt.trace.receipts
    trace = receipt.trace.model_copy(update={"receipts": rows})

    def run() -> SourceReview:
        return allocation(
            SourceReview(order, states, LEDGER),
            replace(receipt, trace=trace, receipt=trace.key),
            plans,
            approved=original,
            closure=digest("closed"),
            permission=digest("one replacement"),
        )

    if fault != "none":
        with pytest.raises((ValueError, PermissionError)):
            run()
        return
    after = run()
    assert after == run()
    assert after.order.maximum == order.maximum
    assert after.order.normal == order.normal
    assert after.order.reserve == cap.Requests(store=4, reviews=16, itad=6)
    first, second = after.order.lanes
    assert first.prior == contacts(7, 26, 3)
    assert first.issued == 44 and second.issued == 0
    assert after.live[0].permits == PRIOR.union(r.permit for r in rows)
    assert first.normal_ceiling == 32 and second.normal_ceiling == 14
    assert len(first.calls()) == 6 and len(second.calls()) == 14
    assert original == order.key and states[0].permits == PRIOR


def test_sealed_strategy_is_not_another_acquisition_or_recovery_debit() -> None:
    order, states = proposal()
    states = (states[0], replace(states[1], generated=None))
    receipt = report(order, states[0].plan, 0)
    study = uuid4()
    plans = tuple(_new(s.plan, study) for s in states)
    a = allocation(
        SourceReview(order, states, LEDGER),
        receipt,
        plans,
        approved=order.key,
        closure=digest("third paid and withdrawn"),
        permission=digest("continue at four"),
        sealed=receipt.checked + timedelta(seconds=1),
    )
    restored = cap.Allocation.model_validate_json(a.order.model_dump_json())
    assert restored == a.order and restored.reserve == order.reserve
    first, second = restored.lanes
    assert first.prior == contacts(7, 26, 3)
    assert first.issued == 44 and first.normal_ceiling == 26
    assert not first.remaining() and len(second.remaining()) == 14
    assert restored.normal == cap.Requests(store=2, reviews=8, itad=4)
    with pytest.raises(PermissionError, match="cannot issue"):
        cap.binding(restored, first, plans[0].target.steam, first.calls()[0], None)

    at = plans[0].opens + timedelta(seconds=1)
    rules = receipt.rules.model_copy(
        update={"plan": plans[0].key, "until": plans[0].closes}
    )
    directory = receipt.directory.model_copy(update={"rules": rules.key})
    review = receipt.review.model_copy(
        update={
            "directory": directory.key,
            "reviewed": at,
            "assessments": tuple(
                row.model_copy(update={"expires": rules.until})
                for row in receipt.review.assessments
            ),
        }
    )
    checked = replace(
        receipt,
        rules=rules,
        directory=directory,
        review=review,
        approved_method=rules.key,
        current_method=rules.key,
        reviewed=review.key,
        checked=at,
    )

    def read(confirmation: cap.Report, source: cap.Allocation = restored) -> None:
        bound = cap.before_strategy(
            source,
            a.live,
            (confirmation,),
            lane=1,
            approved=source.key,
            ledger=a.ledger,
            at=at,
        )
        assert bound.contacts.total == 0

    read(checked)
    assert first.retained
    for bad in (
        first.retained.model_copy(update={"allocation": digest("wrong")}),
        first.retained.model_copy(update={"sealed": at}),
        first.retained.model_copy(update={"plan": plans[0]}),
    ):
        changed = first.model_copy(update={"retained": bad})
        with pytest.raises((ValueError, PermissionError)):
            read(checked, restored.model_copy(update={"lanes": (changed, second)}))
    wrong = review.assessments[0].model_copy(update={"evidence": digest("other")})
    mutated = review.model_copy(update={"assessments": (wrong,)})
    with pytest.raises(PermissionError, match="Changed screening"):
        read(replace(checked, review=mutated, reviewed=mutated.key))
    with pytest.raises(PermissionError):
        read(receipt)
