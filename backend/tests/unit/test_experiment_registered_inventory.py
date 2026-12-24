"""SC155/156/158/159. Synthetic registration and historical inventory checks."""

from dataclasses import dataclass, replace
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_experiment_lookup_operator as lookup
import test_experiment_pair_operator as prior
from test_experiment_comparison_transfer import _book, _new
from test_experiment_dispatch_transfer import _connection, _record
from test_experiment_observer_retry import _expired, _observer
from test_experiment_review_handoff import _grant
from test_experiment_source_probe import _citation

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    ComparisonPrefix,
    LookupRetry,
    Registration,
)
from game_market_intel.services.experiment_native_capacity import inventory
from tools import experiment_sealed_transfer as sealed
from tools.experiment_reference_operator import Evidence

pair = prior.pair
ACTOR = digest("independent operator")
type Packets = tuple[Registration, Registration, Registration, Registration]


@dataclass(frozen=True)
class Chain:
    packets: Packets
    prefix: ComparisonPrefix
    withdrawn: Registration
    retired: Registration
    registered: Registration | None
    operator: Registration | None
    sealing: Registration | None
    current: Registration
    evidence: Evidence
    permits: frozenset[UUID]
    rows: dict[str, Mock]

    def reader(self, *, before: bool = False, **overrides: object) -> Mock:
        reader = _connection()
        rows = {**self.rows, **{k: prior._row(v) for k, v in overrides.items()}}
        closed = ["abandoned", "retired", "registered", "operator", "sealing"]
        if before:
            steps = ["root", *closed]
        else:
            steps = ["history", "receipt", "root", *reversed(closed)]
        steps.extend(("paid", "ledger", "marker", "unsigned", "interruption"))
        if not before:
            steps.extend(("inherited", "basis"))
        reader.execute.side_effect = [rows[step] for step in steps if step in rows]
        return reader

    def read(
        self, reader: Mock, *, before: bool = False
    ) -> tuple[LookupRetry, frozenset[UUID]]:
        if before:
            return sealed.comparison_inventory(
                reader,
                *self.packets,
                self.prefix,
                withdrawn=self.withdrawn,
                retired=self.retired,
                registered=self.registered,
                operator=self.operator,
                sealing=self.sealing,
            )
        return sealed.registered_comparison_inventory(
            reader,
            *self.packets,
            self.prefix,
            withdrawn=self.withdrawn,
            retired=self.retired,
            registered=self.registered,
            operator=self.operator,
            sealing=self.sealing,
            current=self.current,
            evidence=self.evidence,
            actor=ACTOR,
        )


@pytest.fixture(scope="module", params=(155, 156, 158, 159), ids=lambda n: f"sc{n}")
def chain(request: pytest.FixtureRequest, pair: prior.Example) -> Chain:
    books = pair.study[1].sealed_books
    assert books
    previous, interrupted = books.registration, pair.study[3].target
    gap = lookup._interruption(pair, tuple(uuid4() for _ in range(6)))
    reader = _connection()
    reader.execute.side_effect = [prior._row(pair.previous()), prior._row(gap)]
    base, charged = sealed.retry_inventory(
        reader, previous, interrupted, digest("risk")
    )
    expired, approval = lookup._successor(pair, base)
    eight = tuple(uuid4() for _ in range(8))
    raw = _observer(base, (*charged, *eight), expired.seal, expired.targets[1].sample)
    observer, template = raw.observer, _citation(pair).packet.citation
    assert observer and template
    citation = template.model_copy(
        update={"proof": observer.proposal, "check": digest("target inspection")}
    )
    quoted = raw.model_copy(
        update={"observer": observer.model_copy(update={"citation": citation})}
    )
    unsigned = (
        *_expired(expired, approval, quoted, eight),
        approval.expected.rights,
        citation.prior,
        citation.checked,
        citation.scope,
        citation.receipt,
        citation.review,
        citation.inventory,
        list(citation.checksums),
        citation.cutoff,
        citation.checked,
    )
    paid, original = lookup._successor(pair, quoted, lookup_approval=approval.approval)
    prefix, paid_row, ledger = _book(paid, original, quoted.history)
    historical = prefix.model_copy(
        update={"authority": digest("inspection only"), "until": paid.order.closes}
    )
    permits = charged.union(eight, prefix.permits)
    item = citation.model_copy(update={"until": prefix.until})
    retry = quoted.model_copy(
        update={
            "comparison": prefix,
            "observer": observer.model_copy(update={"citation": item}),
            "history": inventory(permits),
        }
    )
    withdrawn, first = _new(pair, original, retry)

    def successor(old: Evidence, terms: LookupRetry) -> tuple[Registration, Evidence]:
        assert first.transfer and first.transfer.lookup_retry
        packet, _ = _new(pair, original, first.transfer.lookup_retry)
        link = packet.continuation
        assert link and link.sealed and old.transfer
        packet = packet.model_copy(
            update={"continuation": link.model_copy(update={"lookup_retry": terms})}
        )
        transfer = replace(
            old.transfer,
            sealed_study=packet.order.rules.study,
            sealed_inventory=terms.history,
            lookup_retry=terms,
            history=digest(["chain", packet.seal]),
            comparison_approval=first.approval,
            citation_approval=(
                old.transfer.citation_approval or old.approval
                if terms.dispatch_retry
                else None
            ),
            registered_approval=(
                old.transfer.registered_approval or old.approval
                if terms.registered_retry
                else None
            ),
            operator_approval=(
                old.transfer.operator_approval or old.approval
                if terms.operator_retry
                else None
            ),
            seal_approval=old.approval if terms.seal_retry else None,
        )
        return packet, _grant(packet, transfer, link.sealed.binding(packet.seal))

    retry = retry.model_copy(update={"citation_retry": withdrawn.seal})
    retired, second = successor(first, retry)
    pages = [uuid4() for _ in range(4)]
    retired_row = (
        *_record(second.expected),
        retry.history,
        digest("strategy"),
        digest("trace"),
        pages,
    )
    permits = permits.union(pages)
    retry = retry.model_copy(
        update={
            "dispatch_retry": retired.seal,
            "history": inventory(permits),
            "comparison": prefix.model_copy(update={"authority": digest("fresh term")}),
        }
    )
    current, grant = successor(second, retry)
    registered = None
    stopped = _record(grant.expected)
    if request.param >= 156:
        registered = current
        retry = retry.model_copy(update={"registered_retry": registered.seal})
        current, grant = successor(grant, retry)
    operator = None
    latest = _record(grant.expected)
    if request.param >= 158:
        operator = current
        retry = retry.model_copy(update={"operator_retry": operator.seal})
        current, grant = successor(grant, retry)
    sealing = None
    signed = _record(grant.expected)
    if request.param == 159:
        sealing = current
        retry = retry.model_copy(update={"seal_retry": sealing.seal})
        current, grant = successor(grant, retry)
    pin, chain_link = grant.expected, grant.transfer
    assert chain_link
    receipt = (
        pin.ticket,
        chain_link.previous,
        chain_link.history,
        pin.request,
        pin.basis,
        pin.rights,
        pin.carry,
        ACTOR,
        pin.expires,
        pin.head,
        True,
        True,
    )
    charges = Mock()
    charges.scalars.return_value = [r.model_dump(mode="json") for r in ledger]
    rows = {
        "history": prior._row(chain_link.history),
        "receipt": prior._row(receipt),
        "root": prior._row(pair.previous()),
        "retired": prior._row(retired_row),
        "abandoned": prior._row(_record(first.expected)),
        "paid": prior._row(paid_row),
        "ledger": charges,
        "marker": prior._row((True,)),
        "unsigned": prior._row(unsigned),
        "interruption": prior._row(gap),
        "inherited": prior._row((True,)),
        "basis": prior._row(pin.basis),
    }
    if registered:
        rows["registered"] = prior._row(stopped)
    if operator:
        rows["operator"] = prior._row(latest)
    if sealing:
        rows["sealing"] = prior._row(signed)
    return Chain(
        (previous, interrupted, expired, paid),
        historical,
        withdrawn,
        retired,
        registered,
        operator,
        sealing,
        current,
        grant,
        permits,
        rows,
    )


def test_registered_matches_prelink_with_no_extra_permit(chain: Chain) -> None:
    before = chain.reader(before=True)
    expected = chain.read(before, before=True)
    historical, permits = expected
    assert len(permits) == 28 and permits == chain.permits
    assert historical.history == inventory(permits)
    assert historical.comparison == chain.prefix != chain.current.comparison
    assert historical.observer and historical.observer.citation
    assert historical.observer.citation.until == chain.prefix.until
    reader = chain.reader()
    assert chain.read(reader) == expected
    for audit, live in ((before, False), (reader, True)):
        calls = [call.args for call in audit.execute.call_args_list]
        for query, args in calls:
            assert set(query.compile().params) == args.keys()
        ((sql, params),) = [(q, a) for q, a in calls if "prefix" in a]
        assert "x.ticket IS DISTINCT FROM CAST(:destination AS uuid)" in str(sql)
        destination = chain.evidence.expected.ticket if live else None
        assert params["destination"] == destination
        assert params["fresh"] == (chain.current.seal if live else None)
        if live:
            assert chain.current.comparison
            assert chain.evidence.transfer and chain.evidence.transfer.lookup_retry
            retry = chain.evidence.transfer.lookup_retry
            assert params["retry"] == retry.model_dump_json()
            assert params["prefix"] == chain.current.comparison.model_dump_json()
            query, bounds = calls[-1]
            assert "n.withdrawn IS NULL AND r.stopped IS NULL" in str(query)
            assert "clock_timestamp()<n.deadline" in str(query)
            assert bounds["expires"] == chain.evidence.expected.expires
        else:
            assert params["retry"] is None
            assert params["prefix"] == chain.prefix.model_dump_json()
        if chain.registered:
            assert chain.registered.continuation
            assert params["registered"] == chain.registered.continuation.ticket
        else:
            assert params["registered"] is None
        if chain.operator:
            assert chain.operator.continuation
            assert params["operator_ticket"] == chain.operator.continuation.ticket
        else:
            assert params["operator_ticket"] is None
        if chain.sealing:
            assert chain.sealing.continuation
            assert params["seal_ticket"] == chain.sealing.continuation.ticket
            assert historical.seal_retry == chain.sealing.seal
        else:
            assert params["seal_ticket"] is None
            assert historical.seal_retry is None
        applicable = len(chain.rows)
        assert len(calls) == (applicable if live else applicable - 4)


def test_foreign_approval_prior_or_changed_contents_are_rejected(chain: Chain) -> None:
    grant = chain.evidence
    assert grant.transfer
    wrong_link = replace(grant.transfer, citation_approval=digest("old"))
    for wrong in (
        replace(grant, transfer=None),
        replace(grant, approval=digest("wrong approval")),
        replace(grant, transfer=wrong_link),
        replace(grant, expected=grant.expected.model_copy(update={"ticket": uuid4()})),
    ):
        with pytest.raises(PermissionError):
            replace(chain, evidence=wrong).read(chain.reader())
    for field in ("outputs", "checksums", "operations", "inputs"):
        prefix = chain.prefix.model_copy(
            update={field: getattr(chain.prefix, field)[::-1]}
        )
        reader = chain.reader()
        with pytest.raises(PermissionError, match="Different registered comparison"):
            replace(chain, prefix=prefix).read(reader)
        reader.execute.assert_not_called()
    for bad in (
        replace(chain, retired=chain.withdrawn),
        replace(chain, withdrawn=chain.retired),
        replace(chain, registered=None if chain.registered else chain.current),
        replace(chain, operator=None if chain.operator else chain.current),
        replace(chain, sealing=None if chain.sealing else chain.current),
    ):
        with pytest.raises(PermissionError):
            bad.read(chain.reader())


def test_no_implicit_exclusions_or_late_approval(chain: Chain) -> None:
    # A competing draft excludes the result. The registered path may exempt
    # only the exact committed destination after proving the current decision.
    for before in (False, True):
        with pytest.raises(PermissionError, match="No exact closed comparison"):
            chain.read(chain.reader(before=before, paid=None), before=before)
    for stage in ("history", "receipt", "retired", "abandoned", "inherited", "basis"):
        with pytest.raises(PermissionError):
            invalid = replace(chain, rows={**chain.rows, stage: prior._row(None)})
            invalid.read(invalid.reader())
    if chain.registered:
        with pytest.raises(PermissionError, match="stopped registration"):
            chain.read(chain.reader(registered=None))
    if chain.operator:
        with pytest.raises(PermissionError, match="stopped registration"):
            chain.read(chain.reader(operator=None))
        with pytest.raises(PermissionError):
            replace(chain, operator=chain.registered).read(chain.reader())
        assert chain.evidence.transfer
        changed = replace(chain.evidence.transfer, operator_approval=digest("another"))
        wrong = replace(chain.evidence, transfer=changed)
        with pytest.raises(PermissionError, match="operator predecessor approval"):
            replace(chain, evidence=wrong).read(chain.reader())
    if chain.sealing:
        with pytest.raises(PermissionError, match="stopped registration"):
            chain.read(chain.reader(sealing=None))
        with pytest.raises(PermissionError):
            replace(chain, sealing=chain.operator).read(chain.reader())
        assert chain.evidence.transfer
        changed = replace(chain.evidence.transfer, seal_approval=digest("another"))
        wrong = replace(chain.evidence, transfer=changed)
        with pytest.raises(PermissionError, match="signed predecessor approval"):
            replace(chain, evidence=wrong).read(chain.reader())
    row = chain.rows["retired"].one_or_none.return_value
    for bad in (
        (*row[:8], inventory(chain.permits), *row[9:]),
        (*row[:5], digest("rights"), *row[6:]),
        (*row[:-1], [uuid4(), *row[-1][1:]]),
    ):
        with pytest.raises(PermissionError):
            chain.read(chain.reader(retired=bad))
    confirmed = chain.rows["receipt"].one_or_none.return_value
    with pytest.raises(PermissionError, match="Conflicting transfer"):
        altered = (*confirmed[:7], digest("actor"), *confirmed[8:])
        chain.read(chain.reader(receipt=altered))


def test_stopped_receipt_precedes_the_original_four_pages(
    chain: Chain, pair: prior.Example
) -> None:
    reader = _connection()
    link = chain.evidence.transfer
    assert link and link.lookup_retry
    old = pair.prior.expected
    args = reader, old, chain.current.trial, link.lookup_retry
    if not chain.registered:
        with pytest.raises(PermissionError, match="Missing stopped registration"):
            sealed.registered_inventory(*args)
        reader.execute.assert_not_called()
        return
    prior_rows: list[Mock] = []
    if chain.sealing:
        prior_rows.append(chain.rows["sealing"])
        reader.execute.side_effect = prior_rows
        signed = sealed.seal_inventory(*args)
        assert signed.seal == chain.sealing.seal
        assert signed.key == link.seal_approval
        query, args_used = reader.execute.call_args.args
        assert args_used["retry"] == link.lookup_retry.model_dump_json()
        assert "link159.operator_retry AND NOT link159.seal_retry" in str(query)
        assert "endorsement159.prior=strategy159.prior" in str(query)
        assert "endorsement159.accepted_tx<>strategy159.issued_tx" in str(query)
        assert "endorsement159.approved<second159.deadline" in str(query)
        reader.reset_mock()
    else:
        with pytest.raises(PermissionError, match="mode"):
            sealed.seal_inventory(*args)
        reader.execute.assert_not_called()
    prior_retry = link.lookup_retry.model_copy(update={"seal_retry": None})
    if chain.operator:
        prior_rows.append(chain.rows["operator"])
        reader.execute.side_effect = prior_rows
        latest = sealed.operator_inventory(*args)
        assert latest.seal == chain.operator.seal
        assert latest.key == link.operator_approval
        query, args_used = reader.execute.call_args.args
        assert args_used["retry"] == prior_retry.model_dump_json()
        assert "link158.registered_retry AND NOT link158.operator_retry" in str(query)
        reader.reset_mock()
    else:
        with pytest.raises(PermissionError, match="mode"):
            sealed.operator_inventory(*args)
        reader.execute.assert_not_called()
    prior_rows.append(chain.rows["registered"])
    reader.execute.side_effect = prior_rows
    decision = sealed.registered_inventory(*args)
    assert decision.seal == chain.registered.seal
    assert decision.key == link.registered_approval
    reader.reset_mock()
    reader.execute.side_effect = [*prior_rows, chain.rows["retired"]]
    pages = sealed.retired_inventory(*args)
    assert pages.decision.seal == chain.retired.seal
    assert len(reader.execute.call_args_list) == len(prior_rows) + 1
    first, second = reader.execute.call_args_list[-2:]
    original = prior_retry.model_copy(update={"operator_retry": None})
    assert first.args[1]["retry"] == original.model_dump_json()
    older = original.model_copy(update={"registered_retry": None})
    assert second.args[1]["retry"] == older.model_dump_json()
    reader.execute.side_effect = [prior._row(None)]
    with pytest.raises(PermissionError, match="stopped registration"):
        sealed.retired_inventory(*args)
