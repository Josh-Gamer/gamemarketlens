"""SC153 synthetic comparison review. No production or historical reads."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_comparison_transfer import _book, _new
from test_experiment_progress import Storage
from test_experiment_source_probe import _citation

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    Attempt,
    Trace,
)
from game_market_intel.services.experiment_continuation import Use
from game_market_intel.services.experiment_source_review import Proposal
from game_market_intel.storage.postgresql import observer_retry_catalog
from game_market_intel.storage.postgresql.comparison_resume_catalog import CONTRACT
from tools.experiment_comparison_answers import Paid
from tools.experiment_comparison_review import (
    comparison_authority,
    verify_inspection,
    verify_prefix,
    verify_uses,
)
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds
from tools.experiment_source_review import Review
from tools.experiment_source_timing import SourceObserver

pair = prior.pair


def _uses(
    opens: datetime, until: datetime, originals: tuple[str, ...]
) -> tuple[Use, ...]:
    return tuple(
        Use(
            kind="settled" if slot < 3 else "strategy",
            position=slot,
            original=original,
            permission=digest(["specific use", slot]),
            purposes=(
                "both-arms-blind-adjudication-restricted-display-export-retention-v1"
            ),
            valid_from=opens,
            right_end=until,
            retention_end=until,
            withdrawn=False,
        )
        for slot, original in zip((1, 2, 52, 53), originals, strict=True)
    )


def test_scoped_uses_cover_both_settlements_and_projections() -> None:
    opens = datetime(2026, 12, 23, 7, tzinfo=UTC)
    until = opens + timedelta(hours=9)
    uses = _uses(opens, until, tuple(digest(["material", i]) for i in range(4)))

    def pin(items: tuple[Use, ...], check: str = "approved") -> str:
        return comparison_authority(
            prior_seal=digest("old packet"),
            head=digest("old checkpoint"),
            inspection=digest(check),
            opens=opens,
            until=until,
            uses=items,
        )

    assert pin(uses) == pin(uses) != pin(uses, "other inspection")
    for changed in (uses[1:], uses[::-1], (*uses, uses[0])):
        with pytest.raises(PermissionError):
            pin(changed)
    for i, grant in enumerate(uses):
        for wrong in (
            {"valid_from": opens + timedelta(seconds=1)},
            {"right_end": until - timedelta(seconds=1)},
            {"retention_end": until - timedelta(seconds=1)},
            {"withdrawn": True},
            {"purposes": "unrelated"},
            {"position": float(grant.position)},
            {"permission": uses[i - 1].permission},
            {"original": uses[i - 1].original},
        ):
            with pytest.raises(PermissionError):
                pin((*uses[:i], grant.model_copy(update=wrong), *uses[i + 1 :]))


def _probe(
    pair: prior.Example,
) -> tuple[SourceProbe, Trace, tuple[Use, ...], tuple[Record, ...]]:
    prior_probe = _citation(pair)
    grant = prior_probe.authority
    link = grant.transfer
    assert link and link.lookup_retry
    retry = link.lookup_retry
    observer = retry.observer
    assert observer and observer.citation
    old = prior_probe.packet
    pin, raw, records = _book(old, grant, retry.history)
    observations = raw[21]
    assert isinstance(observations, list)
    trace = Trace(
        version="paired-source-receipts-v1",
        owner=old.order.owner,
        study=old.order.rules.study,
        approval=old.order.approval,
        sample=pin.sample,
        receipts=tuple(
            Attempt(
                call=call,
                permit=permit,
                scope=row[1],
                issued=datetime.fromisoformat(row[2]),
                observed=datetime.fromisoformat(row[3]),
                status=row[4],
                received=row[5],
                complete=row[6],
                cost_nano=row[7],
            )
            for call, permit, row in zip(
                contacts((52, 53)), pin.permits, observations, strict=True
            )
        ),
    )
    assert trace.key == pin.receipt
    opens = old.order.opens + timedelta(days=1)
    uses = _uses(opens, pin.until, (*(r.binding() for r in records), *pin.checksums))
    inspection = digest("comparison check")
    approved = comparison_authority(
        prior_seal=pin.prior_seal,
        head=pin.head,
        inspection=inspection,
        opens=opens,
        until=pin.until,
        uses=uses,
    )
    pin = pin.model_copy(update={"check": inspection, "authority": approved})
    citation = observer.citation.model_copy(update={"until": pin.until})
    next_retry = retry.model_copy(
        update={
            "observer": observer.model_copy(update={"citation": citation}),
            "comparison": pin,
            "history": digest("24 charged including the unknown"),
        }
    )
    packet, authority = _new(pair, grant, next_retry)
    ticket = Ticket(
        lane=2,
        ticket=uuid4(),
        opens=packet.order.opens,
        deadline=min(packet.order.closes, packet.order.opens + timedelta(minutes=9)),
        binding=digest("new task"),
        stopped=None,
    )
    probe = SourceProbe(
        packet,
        authority,
        ticket,
        "strategy",
        digest("new cited collection"),
        2,
        digest("previous worker"),
        ticket.opens + timedelta(seconds=5),
        lookup_lease=True,
        catalog=CONTRACT,
    )
    return probe, trace, uses, tuple(records)


def test_inspection_binds_the_exact_non_content_receipt(pair: prior.Example) -> None:
    probe, trace, _, _ = _probe(pair)
    packet = probe.packet
    pin = packet.comparison
    assert pin
    paid = Paid(
        pin.head,
        pin.ledger,
        pin.collection,
        pin.inputs,
        pin.outputs,
        pin.completed,
        pin.consumed,
    )
    groups = ((52, pin.checksums[0]), (53, pin.checksums[1]))
    metadata: dict[str, Any] = {
        "paid": paid,
        "inspection": pin.check,
        "operations": digest([str(op) for op in pin.operations]),
        "receipt": trace.key,
        "groups": groups,
    }
    verify_inspection(packet, trace, **metadata)
    for key, wrong in (
        ("operations", digest([str(op) for op in reversed(pin.operations)])),
        ("inspection", digest("other inspection")),
        ("receipt", digest("new calls")),
        ("groups", groups[::-1]),
        ("groups", groups[:1]),
        ("groups", (groups[0], groups[0])),
        ("groups", ((52.0, pin.checksums[0]), groups[1])),
        ("groups", ((52, pin.checksums[1]), (53, pin.checksums[0]))),
    ):
        with pytest.raises(PermissionError):
            verify_inspection(packet, trace, **{**metadata, key: wrong})
    alterations: tuple[dict[str, Any], ...] = (
        {"head": digest("different head")},
        {"ledger": digest("different ledger")},
        {"collection": digest("old sample")},
        {"inputs": pin.inputs[::-1]},
        {"outputs": pin.outputs[::-1]},
        {"completed": pin.completed + timedelta(microseconds=1)},
        {"completed": pin.completed.astimezone(timezone(timedelta(hours=8)))},
        {"consumed": float(pin.consumed)},
        {"consumed": pin.consumed + 1},
    )
    for changed in alterations:
        with pytest.raises((PermissionError, ValueError)):
            verify_inspection(
                packet, trace, **{**metadata, "paid": replace(paid, **changed)}
            )
    for altered in (
        trace.model_copy(update={"owner": uuid4()}),
        trace.model_copy(update={"study": packet.order.rules.study}),
        trace.model_copy(update={"sample": packet.targets[1].sample}),
        trace.model_copy(update={"receipts": trace.receipts[::-1]}),
    ):
        with pytest.raises(PermissionError):
            verify_inspection(packet, altered, **metadata)


def test_review_needs_live_specific_rights_and_the_original_charges(
    pair: prior.Example,
) -> None:
    probe, trace, uses, records = _probe(pair)
    packet = probe.packet
    pin = packet.comparison
    assert pin
    checked = packet.order.opens
    metadata: dict[str, Any] = {
        "checked": checked,
        "inspection": pin.check,
        "uses": uses,
        "records": records,
    }
    verify_uses(packet, trace, **metadata)
    verify_uses(packet, trace, **{**metadata, "checked": probe.baseline})
    for field, wrong in (
        ("checked", checked - timedelta(microseconds=1)),
        ("checked", packet.order.closes),
        ("inspection", digest("unrelated")),
        ("uses", uses[:3]),
        ("uses", (uses[0].model_copy(update={"withdrawn": True}), *uses[1:])),
        ("uses", (*uses[:3], uses[3].model_copy(update={"right_end": checked}))),
        ("uses", (*uses[:3], uses[3].model_copy(update={"original": digest("x")}))),
        ("records", records[:1]),
        ("records", records[::-1]),
        ("records", (records[0], records[0])),
        ("records", (*records, records[1])),
    ):
        with pytest.raises(PermissionError):
            verify_uses(packet, trace, **{**metadata, field: wrong})
    reserve, settle = records[0].postings
    wrong_reserve = reserve.model_copy(update={"spent_change": False})
    assert wrong_reserve.spent_change == reserve.spent_change
    for change in (
        {"postings": (wrong_reserve, settle)},
        {"approval": packet.order.approval},
        {"operation": uuid4()},
        {"sample": packet.targets[1].sample},
        {"dispatched": checked},
        {"state": "released"},
        {"consumed": float(records[0].consumed or 0)},
    ):
        altered = (records[0].model_copy(update=change), records[1])
        with pytest.raises(PermissionError):
            verify_uses(packet, trace, **{**metadata, "records": altered})


def test_rebound_signoff_rejects_wrong_root_rights_or_inspection(
    pair: prior.Example,
) -> None:
    probe, trace, _, _ = _probe(pair)
    packet, ticket = probe.packet, probe.ticket
    pin, source = packet.comparison, packet.citation
    assert pin and source
    store = Storage(packet.order, 2, ticket.binding, registration=packet)
    store.ticket = ticket
    store.append("collection", 0, source.proof.encode("ascii"), source.proof)
    journal = store.recover()
    assert journal.references == pin.operations and not journal.steps
    # The policy checks must fail without touching the original material.
    prefix = Mock(spec_set=["pin", "trace"])
    prefix.pin = pin
    prefix.trace = trace
    verified = pin.check

    def check(
        expected: str,
        *,
        inspection: str = verified,
        head: str = journal.head,
        now: datetime = store.now,
    ) -> None:
        with pytest.raises(PermissionError, match=expected):
            verify_prefix(
                packet=packet,
                authority=probe.authority,
                ticket=ticket,
                journal=replace(journal, head=head),
                prefix=prefix,
                checked=now,
                inspection=inspection,
                uses=(),
                records=(),
            )

    check("Not an approved", inspection=digest("other inspection"))
    check("Not an approved", now=ticket.deadline)
    check("Unconfirmed collection", head=digest("other task"))
    check("Missing or repeated comparison permission")
    prefix.pin = pin.model_copy(update={"ticket": uuid4()})
    check("Not an approved")
    prefix.assert_not_called()


def test_probe_matches_the_four_new_calls_only(pair: prior.Example) -> None:
    probe, _, _, _ = _probe(pair)
    observer = SourceObserver(
        0,
        0.319,
        probe.scope,
        lambda _: None,
        lookup_retry=True,
        lookup_lease=True,
        strategy=True,
        reviews_only=True,
    )
    with pytest.raises(PermissionError, match="budget differs"):
        probe.preflight(replace(observer, reviews_only=False), catalog=CONTRACT)
    probe.preflight(observer, catalog=CONTRACT)
    with pytest.raises(PermissionError):
        replace(probe, catalog=observer_retry_catalog.CONTRACT)
    with pytest.raises(PermissionError):
        probe.preflight(replace(observer, lookup_lease=False), catalog=CONTRACT)
    assert probe.positions == 2
    assert fence_lease_seconds(probe=probe, lane=2, count=2, catalog=CONTRACT) == 180
    assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=CONTRACT) == 60
    with pytest.raises(PermissionError):
        fence_lease_seconds(probe=probe, lane=2, count=0, catalog=CONTRACT)

    reader = Mock(spec=Connection)
    reader.in_nested_transaction.return_value = False
    result = reader.execute.return_value.one_or_none
    result.return_value = None
    assert probe.observe(reader) is None
    query, args = reader.execute.call_args.args
    assert set(query.compile().params) == args.keys()
    assert "gmi.evaluation_comparison_tasks" in str(query)
    assert "a.resume_epoch=l.fence AND d.generation=l.fence-1" in str(query)
    assert args["positions"] == 0 and args["before"] == probe.generation
    assert args["cursor"] == digest(
        ["comparison-v1", probe.packet.seal, str(probe.ticket.ticket), probe.head]
    )

    start = probe.baseline + timedelta(seconds=14)
    checked = start + timedelta(seconds=37)
    read = checked + timedelta(seconds=3)
    lease = start + timedelta(seconds=175)
    offer = Proposal(
        prior=probe.head,
        checked=checked,
        scope=digest("source approval"),
        receipt=digest("four calls"),
        review=digest("reviews"),
        proof=digest("proof"),
    )
    inventory = digest("one new projection")
    worker = digest("current worker")
    review = Review(
        probe.authority,
        probe.ticket,
        "strategy",
        uuid4(),
        offer,
        inventory,
        start,
        read,
        lease,
    )
    row = (
        4,
        worker,
        lease,
        *offer.values(),
        inventory,
        checked,
        start,
        [54, 55, 56, 57],
        [54],
        read,
    )
    result.return_value = row
    probe.match(reader, review, 4, worker, lease)
    for index, change in (
        (0, probe.generation),
        (1, probe.worker),
        (2, read + timedelta(seconds=181)),
        (8, digest("original projections only")),
        (11, [52, 53, 54, 55, 56, 57]),
        (11, [54, 55, 56]),
        (12, [52, 53, 54]),
        (13, lease),
    ):
        result.return_value = (*row[:index], change, *row[index + 1 :])
        with pytest.raises(PermissionError):
            probe.match(reader, review, 4, worker, lease)
