"""SC153 independent transfer. Synthetic receipts, no private material."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4, uuid5

import pytest
import test_experiment_lookup_operator as lookup
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_accounting import balances, first
from test_experiment_observer_retry import _expired, _observer
from test_experiment_review_handoff import _grant

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    LookupRetry,
    ProjectionCitation,
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_native_capacity import inventory
from tools.experiment_reference_claim import Claim, Unconfirmed
from tools.experiment_reference_operator import Evidence, inspect_receipt
from tools.experiment_transfer import comparison_inventory, retry_inventory

pair = prior.pair


def _record(packet: Registration, ticket: UUID, slot: int) -> Record:
    hold = charges()[slot - 1]
    reserve, settle = first().postings
    at = packet.order.opens + timedelta(seconds=slot)
    held = balances(hold, 0, 1)
    return first().model_copy(
        update={
            "study": packet.order.rules.study,
            "owner": packet.order.owner,
            "approval": packet.order.approval,
            "sample": packet.targets[1].sample,
            "operation": uuid5(ticket, f"control-v1/{slot}"),
            "slot": slot,
            "request": digest(["request", slot]),
            "response": digest(["response", slot]),
            "issued": at,
            "dispatched": at,
            "postings": (
                reserve.model_copy(
                    update={
                        "account_day": at.date(),
                        "held_change": hold,
                        "balances": held,
                    }
                ),
                settle.model_copy(
                    update={
                        "account_day": at.date(),
                        "held_change": -hold,
                        "prior": held,
                    }
                ),
            ),
        }
    )


def _book(
    packet: Registration, grant: Evidence, history: str
) -> tuple[ComparisonPrefix, tuple[object, ...], list[Record]]:
    t, p, order = uuid4(), grant.expected, packet.order
    rows = [_record(packet, t, slot) for slot in (1, 2)]
    head = digest("seventh entry")
    end = order.opens + timedelta(seconds=4)
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=order.owner,
        study=order.rules.study,
        approval=order.approval,
        sample=packet.targets[1].sample,
        receipts=tuple(
            Attempt(
                call=call,
                permit=uuid4(),
                scope=digest(["binding", i]),
                issued=end + timedelta(seconds=i),
                observed=end + timedelta(seconds=i + 1),
                status=200,
                received=100,
                complete=True,
                cost_nano=0,
            )
            for i, call in enumerate(contacts((52, 53)))
        ),
    )
    prefix = ComparisonPrefix(
        version="comparison-prefix-v1",
        prior_seal=packet.seal,
        ticket=t,
        sample=trace.sample,
        authority=digest("new comparison use"),
        history=history,
        operations=(rows[0].operation, rows[1].operation),
        permits=(trace.receipts[0].permit, trace.receipts[1].permit),
        checksums=(digest("history"), digest("comparison store")),
        head=head,
        ledger=digest([packet.seal, head, [r.binding() for r in rows]]),
        collection=digest("rebound collection"),
        inputs=(digest(["request", 1]), digest(["request", 2])),
        outputs=(digest("first"), digest("second")),
        receipt=trace.key,
        check=digest("independent inspection"),
        completed=end,
        consumed=30000,
        until=order.closes + timedelta(days=1),
    )
    raw = [
        [
            str(r.permit),
            r.scope,
            r.issued.isoformat(),
            r.observed.isoformat() if r.observed else None,
            r.status,
            r.received,
            r.complete,
            r.cost_nano,
        ]
        for r in trace.receipts
    ]
    row = (
        p.request,
        p.ticket,
        p.release,
        p.head,
        p.basis,
        p.rights,
        p.carry,
        p.expires,
        trace.study,
        trace.approval,
        trace.sample,
        t,
        end + timedelta(seconds=200),
        head,
        end,
        *prefix.inputs,
        list(map(str, prefix.operations)),
        prefix.consumed,
        list(map(str, prefix.permits)),
        list(prefix.checksums),
        raw,
    )
    return prefix, row, rows


def _new(
    example: prior.Example, original: Evidence, retry: LookupRetry
) -> tuple[Registration, Evidence]:
    link, prefix = original.transfer, retry.comparison
    assert link and prefix and link.lookup_retry
    base, _ = lookup._successor(
        example, link.lookup_retry, lookup_approval=link.lookup_approval
    )
    order = base.order.model_copy(
        update={
            "opens": base.order.opens + timedelta(days=1),
            "closes": prefix.until,
            "approval": digest("comparison study"),
        }
    )
    budget = base.budget.after_research(prefix.consumed).model_copy(
        update={"scope": order.key, "approval": order.approval}
    )
    assert base.continuation and base.continuation.sealed
    packet = base.model_copy(
        update={
            "order": order,
            "scope": order.key,
            "budget": budget,
            "continuation": base.continuation.model_copy(
                update={"lookup_retry": retry, "until": prefix.until}
            ),
        }
    )
    chain = replace(
        link,
        sealed_study=order.rules.study,
        lookup_retry=retry,
        sealed_inventory=retry.history,
        observer_approval=original.approval,
        history=digest("comparison history"),
    )
    grant = _grant(packet, chain, base.continuation.sealed.binding(packet.seal))
    grant.check(packet)
    grant.fields()
    return packet, grant


def test_comparison_history_and_restart_identity(
    pair: prior.Example, tmp_path: Path
) -> None:
    reader = Mock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    books = pair.study[1].sealed_books
    assert books
    previous, interrupted = books.registration, pair.study[3].target
    gap = lookup._interruption(pair, tuple(uuid4() for _ in range(6)))
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(gap)]
    base, charged = retry_inventory(reader, previous, interrupted, digest("risk"))
    expired, approval = lookup._successor(pair, base)
    eight = tuple(uuid4() for _ in range(8))
    raw = _observer(base, (*charged, *eight), expired.seal, expired.targets[1].sample)
    observer = raw.observer
    assert observer
    item = ProjectionCitation(
        version="closed-projection-v1",
        prior=digest("old bound"),
        checked=expired.order.opens - timedelta(minutes=4),
        cutoff=expired.order.opens - timedelta(minutes=5),
        scope=digest("original scope"),
        receipt=digest("original calls"),
        review=digest("original check"),
        proof=observer.proposal,
        check=digest("separate inspection"),
        inventory=digest("first three projections"),
        checksums=(digest("store1"), digest("reviews1"), digest("price1")),
        until=expired.order.closes,
    )
    cited = observer.model_copy(update={"citation": item})
    registered = raw.model_copy(update={"observer": cited})
    paid, original = lookup._successor(
        pair, registered, lookup_approval=approval.approval
    )
    closed = (
        *_expired(expired, approval, registered, eight),
        approval.expected.rights,
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.inventory,
        list(item.checksums),
        item.cutoff,
        item.checked,
    )
    prefix, row, ledger = _book(paid, original, registered.history)
    packets = previous, interrupted, expired, paid

    def supply(
        *before: object,
        metadata: object = row,
        records: list[Record] = ledger,
        marker: object = (True,),
        unknown: object = gap,
        after: tuple[object, ...] = (),
    ) -> None:
        reader.reset_mock()
        charges = Mock()
        charges.scalars.return_value = [r.model_dump(mode="json") for r in records]
        reader.execute.side_effect = [
            *(prior._row(r) for r in before),
            prior._row(pair.previous()),
            prior._row(metadata),
            charges,
            prior._row(marker),
            prior._row(closed),
            prior._row(unknown),
            *(prior._row(r) for r in after),
        ]

    reader.exec_driver_sql.return_value.scalar_one.return_value = "off"
    supply()
    with pytest.raises(PermissionError, match="read-only"):
        comparison_inventory(reader, *packets, prefix)
    reader.execute.assert_not_called()
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    retry, permits = comparison_inventory(reader, *packets, prefix)
    assert permits == charged.union(eight, prefix.permits)
    assert retry.history == inventory(permits) and len(permits) == 24
    assert retry.comparison == prefix and retry.permit == base.permit
    assert retry.observer and retry.observer.citation
    assert retry.observer.citation.until == prefix.until != item.until
    query, params = reader.execute.call_args_list[1].args
    assert params["destination"] is None and "repeatable read" in str(query)
    assert "ARRAY[52,53]" in str(query) and "ARRAY[1,2,3,4,5,6,7]" in str(query)
    assert "accepted_tx<>mark.issued_tx" in str(query)
    assert "charges.spent" in str(query) and ".content" not in str(query)
    for bad in (
        None,
        (*row[:11], uuid4(), *row[12:]),
        (*row[:13], digest("other journal"), *row[14:]),
        (*row[:15], *prefix.inputs[::-1], *row[17:]),
        (*row[:18], prefix.consumed + 1, *row[19:]),
        (*row[:20], list(prefix.checksums[::-1]), row[21]),
        (*row[:21], []),
    ):
        supply(metadata=bad)
        with pytest.raises(PermissionError):
            comparison_inventory(reader, *packets, prefix)
    for records in (ledger[:1], ledger[::-1], [*ledger, ledger[-1]]):
        supply(records=records)
        with pytest.raises(PermissionError):
            comparison_inventory(reader, *packets, prefix)
    for field in ("receipt", "history", "ledger"):
        supply()
        with pytest.raises(PermissionError):
            comparison_inventory(
                reader, *packets, prefix.model_copy(update={field: digest(field)})
            )
    supply(marker=(False,))
    with pytest.raises(PermissionError):
        comparison_inventory(reader, *packets, prefix)
    supply(unknown=(*gap[:-1], uuid4()))
    with pytest.raises(PermissionError):
        comparison_inventory(reader, *packets, prefix)

    packet, grant = _new(pair, original, retry)
    pin, chain = grant.expected, grant.transfer
    assert chain and original.transfer and packet.effective_path(2) == (54, 55, 56, 57)
    assert packet.budget.research + prefix.consumed == paid.budget.research
    for other in (None, approval.approval, prefix.authority, pin.key):
        with pytest.raises(PermissionError):
            replace(chain, observer_approval=other).check(pin)
    with pytest.raises(PermissionError):
        replace(original.transfer, observer_approval=pin.key).check(original.expected)
    actor = digest("actor")
    confirmed = (
        pin.ticket,
        chain.previous,
        chain.history,
        pin.request,
        pin.basis,
        pin.rights,
        pin.carry,
        actor,
        pin.expires,
        pin.head,
        True,
        True,
    )
    for found in (False, True):
        supply(
            chain.history,
            confirmed if found else None,
            after=((True,) if found else None, pin.basis),
        )
        assert inspect_receipt(reader, grant, actor=actor) is found
        for call in reader.execute.call_args_list:
            query, params = call.args
            assert set(query.compile().params) == params.keys()
        query, params = reader.execute.call_args_list[1].args
        assert params["comparison_retry"]
        assert str(query).count("->>'comparison_retry'") == 2
        _, active = reader.execute.call_args_list[3].args
        _, historical = reader.execute.call_args_list[6].args
        assert active["fresh"] == packet.seal
        assert active["retry"] == retry.model_dump_json()
        assert historical["fresh"] == paid.seal
        assert historical["retry"] == registered.model_dump_json()

    key = digest(["transfer-once-v1", str(pin.owner), str(chain.previous)])
    for phase, ticket, receipt in (
        ("recheck", chain.recheck_of, chain.prior_approval),
        ("resume", chain.resume_of, chain.recheck_approval),
        ("revisit", chain.revisit_of, chain.resume_approval),
        ("inherit", chain.rebound_of, chain.signed_approval),
        ("review", chain.review_of, chain.rebound_approval),
        ("verified", chain.recovery_of, chain.review_approval),
        ("scoped", chain.scoped_of, chain.recovery_approval),
        ("sealed-pair", chain.sealed_of, chain.scoped_approval),
    ):
        assert receipt
        (tmp_path / (key + ".attempt")).write_bytes(receipt.encode("ascii"))
        key = digest([phase + "-once-v1", key, str(ticket)])
    for phase, receipt in (
        ("lookup", chain.sealed_approval),
        ("observer", chain.lookup_approval),
    ):
        assert receipt
        (tmp_path / (key + ".attempt")).write_bytes(receipt.encode("ascii"))
        key = digest([phase + "-retry-once-v1", key])
    claim = Claim(packet, grant, actor, tmp_path)
    assert Claim(paid, original, actor, tmp_path)._key() == key
    with pytest.raises(Unconfirmed):
        claim._key()
    mark = tmp_path / (key + ".attempt")
    mark.write_bytes(approval.approval.encode("ascii"))
    with pytest.raises(Unconfirmed):
        claim._key()
    mark.write_bytes(original.approval.encode("ascii"))
    assert (
        claim._key()
        == replace(claim)._key()
        == digest(["comparison-retry-once-v1", key])
    )
