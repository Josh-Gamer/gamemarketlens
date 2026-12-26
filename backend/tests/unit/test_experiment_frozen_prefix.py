"""SC161. Synthetic history charges five prior calls but credits four controls."""

from datetime import timedelta
from uuid import uuid4, uuid5

import pytest
import test_experiment_third_review as paid
from test_experiment_carry import following
from test_experiment_progress import Storage

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.core import wire
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import output_caps
from game_market_intel.research_reports.quality_pair.experiment_frozen_prefix import (
    FrozenTransfer,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
)
from game_market_intel.services.experiment_carry import Suffix
from game_market_intel.services.experiment_panel_projection import _same_history

pair = paid.pair
candidates = paid.candidates
case = paid.case
probe = paid.probe
review = paid.review


@pytest.fixture(scope="module")
def frozen(review: paid.Review) -> FrozenTransfer:
    old, _, _ = review
    ticket = uuid4()
    return FrozenTransfer.model_validate(
        dict(
            version="frozen-comparison-v1",
            protocol=SEGMENT_REVIEW,
            study=uuid4(),
            sample=uuid4(),
            ticket=ticket,
            seal=digest("closed control study"),
            head=digest("closed control head"),
            ledger=digest("closed control ledger"),
            authority=digest("control permission"),
            inventory=digest("control inventory"),
            signature=digest("control signature"),
            collection=digest("original collection"),
            strategy=digest("original strategy"),
            inputs=digest("control inputs"),
            checksum=digest("control checksum"),
            controls=tuple(digest(["control", i]) for i in range(4, 8)),
            operations=tuple(uuid5(ticket, f"control-v1/{i}") for i in range(4, 8)),
            failed=uuid4(),
            requests=tuple(digest(["request", i]) for i in range(4, 9)),
            responses=tuple(digest(["response", i]) for i in range(4, 9)),
            amounts=(15000,) * 5,
            history_expiry=old.order.opens + timedelta(minutes=5),
            completed=old.order.opens - timedelta(minutes=2),
            withdrawn=old.order.opens - timedelta(minutes=1),
        )
    )


def test_r2_keeps_each_historical_charge_and_failure(
    review: paid.Review, frozen: FrozenTransfer
) -> None:
    source, _, _ = review
    old = source.model_copy(update={"frozen": frozen})
    prior = old.continuation
    assert prior and prior.lookup_retry and prior.review and prior.recheck
    retry = prior.lookup_retry
    assert retry.observer and retry.observer.citation and retry.comparison
    end = old.order.closes + timedelta(hours=2)
    citation = retry.observer.citation.model_copy(update={"until": end})
    observer = retry.observer.model_copy(update={"citation": citation})
    prefix = retry.comparison.model_copy(update={"until": end})
    updated = retry.model_copy(update={"observer": observer, "comparison": prefix})
    link = prior.model_copy(
        update={"ticket": uuid4(), "until": end, "lookup_retry": updated}
    )
    order = old.order.model_copy(update={"closes": end})
    new = old.model_copy(update={"order": order, "continuation": link})
    assert _same_history(old, new) and not _same_history(old, old)
    for change in (
        {"failed": uuid4()},
        {"responses": frozen.responses[::-1]},
        {"ledger": digest("other ledger")},
        {"amounts": (15001, 14999, 15000, 15000, 15000)},
    ):
        changed = new.model_copy(update={"frozen": frozen.model_copy(update=change)})
        assert changed.comparison_debit == old.comparison_debit
        assert not _same_history(old, changed)
    for transfer in (
        {"review": prior.review.model_copy(update={"failed": uuid4()})},
        {"recheck": prior.recheck.model_copy(update={"ledger": digest("other")})},
        {"lookup_retry": retry},
    ):
        assert not _same_history(
            old,
            new.model_copy(update={"continuation": link.model_copy(update=transfer)}),
        )


def _inventory(reg: Registration) -> Storage:
    store = Storage(reg.order, 2, digest("new comparison"), registration=reg)
    end = min(store.ticket.deadline, store.now + timedelta(minutes=9))
    store.ticket = store.ticket.model_copy(update={"deadline": end})
    third = reg.third
    assert third
    store.append("collection", 0, third.root.encode(), third.root)
    proof = third.strategy_proof
    store.append("strategy", 2, proof.encode(), proof)
    store.append("inventory", 3, b"inventory", digest("approved inventory"))
    return store


def test_transfer_rejects_rebinding_or_aliasing(frozen: FrozenTransfer) -> None:
    for change in (
        {"protocol": digest("other protocol")},
        {"ticket": uuid4()},
        {"failed": frozen.operations[-1]},
        {"responses": frozen.requests},
        {"withdrawn": frozen.completed},
    ):
        with pytest.raises(ValueError, match="Invalid frozen comparison"):
            FrozenTransfer.model_validate({**frozen.model_dump(), **change})


def test_only_inputs_credit_the_controls(
    review: paid.Review, frozen: FrozenTransfer
) -> None:
    old, _, _ = review
    legacy = _inventory(old)
    refs = old.second_prefix
    assert len(refs) == 3 and legacy.ticket.execution_references(old) == refs
    assert legacy.recover().prefix == refs and b'"frozen":' not in old.pack()
    reg = old.model_copy(update={"frozen": frozen})
    assert Registration.model_validate_json(reg.pack()) == reg
    assert reg.comparison_debit == old.comparison_debit + sum(frozen.amounts)
    store = _inventory(reg)
    controls = (*refs, *frozen.operations)
    assert store.ticket.execution_references(reg) == controls
    stale = store.ticket.model_copy(update={"ticket": frozen.ticket})
    with pytest.raises(ValueError, match="frozen comparison identity"):
        stale.execution_references(reg)
    pending = store.recover()
    assert pending.checkpoints[-1].seq == pending.position == 3
    assert pending.prefix == refs and not pending.steps
    store.append("inputs", 7, b"verified", frozen.inputs)
    ready = store.recover()
    assert ready.checkpoints[-1].seq == 4 and ready.position == 7
    assert ready.prefix == controls and not ready.steps
    assert ready.review_protocol == SEGMENT_REVIEW


def test_first_new_row_must_be_a_fresh_eighth_request(
    review: paid.Review, frozen: FrozenTransfer
) -> None:
    reg = review[0].model_copy(update={"frozen": frozen})
    store = _inventory(reg)
    suffix = Suffix(reg, (), (), {}, None)
    row = following(suffix, 2, 8)
    store.rows.append(row)
    with pytest.raises(ValueError, match="Missing custody record"):
        store.recover()
    store.rows.clear()
    store.append("inputs", 7, b"verified", frozen.inputs)
    packet = wire("synthetic", "{}", paid.Synthetic, output_caps()[7])
    raw = Request.research(packet, row.operation, 8).model_dump_json().encode()
    store.append("request", 8, raw, row.pin)
    reservation = row.model_copy(
        update=dict(
            request=store.entries[-1].checksum,
            dispatched=None,
            response=None,
            state=None,
            consumed=None,
            evidence=None,
            bill=None,
            postings=row.postings[:1],
        )
    )
    store.rows.append(reservation)
    (step,) = store.recover().steps
    assert step.state == "reserved" and step.ledger.slot == 8
    skipped = following(suffix, 2, 9)
    for invalid in (
        skipped,
        skipped.model_copy(update={"slot": 8}),
        reservation.model_copy(update={"operation": frozen.failed}),
        reservation.model_copy(update={"operation": frozen.operations[0]}),
        row.model_copy(update={"response": frozen.responses[-1]}),
    ):
        store.rows[0] = invalid
        with pytest.raises(ValueError, match="Wrong study, position or reused"):
            store.recover()
