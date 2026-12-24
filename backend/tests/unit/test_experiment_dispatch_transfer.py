"""SC155 metadata-only continuation, synthetic permits and receipts."""

from dataclasses import dataclass, replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import pytest
import test_experiment_citation_transfer as citation
import test_experiment_pair_operator as prior
from test_experiment_comparison_review import _probe
from test_experiment_reference_planning import _owner
from test_experiment_review_handoff import _grant

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services.experiment_native_capacity import inventory
from game_market_intel.services.experiment_prefix_decision import Decision
from game_market_intel.storage.postgresql import dispatch_history
from tools import experiment_comparison_transfer as comparison_read
from tools import experiment_sealed_transfer as sealed
from tools import experiment_transfer as handoff
from tools.experiment_citation_recovery import CitationRecovery
from tools.experiment_reference_claim import Claim, Unconfirmed, _matches
from tools.experiment_reference_operator import Evidence, endorse, inspect_receipt

pair = prior.pair
candidates = citation.candidates


def _record(d: Decision) -> tuple[object, ...]:
    return (
        d.request,
        d.ticket,
        d.release,
        d.head,
        d.basis,
        d.rights,
        d.carry,
        d.expires,
    )


@dataclass(frozen=True)
class Case:
    packet: Registration
    fresh: Evidence
    prior: Evidence
    unsigned: Evidence
    charged: frozenset[UUID]
    pages: list[UUID]

    def row(self) -> tuple[object, ...]:
        assert self.prior.transfer
        return (
            *_record(self.prior.expected),
            self.prior.transfer.sealed_inventory,
            digest("strategy"),
            digest("trace"),
            self.pages,
        )


@pytest.fixture(scope="module")
def case(candidates: citation.Candidates, pair: prior.Example) -> Case:
    _, unsigned, old, approval = candidates
    link, chain = old.continuation, approval.transfer
    assert link and link.sealed and chain and chain.lookup_retry and old.comparison
    paid = chain.lookup_retry
    charged = frozenset((paid.permit, *(uuid4() for _ in range(21))))
    previous = charged.union(old.comparison.permits)
    closed = paid.model_copy(update={"history": inventory(previous)})
    packet = old.model_copy(
        update={"continuation": link.model_copy(update={"lookup_retry": closed})}
    )
    authority = _grant(
        packet,
        replace(chain, lookup_retry=closed, sealed_inventory=closed.history),
        link.sealed.binding(packet.seal),
    )
    authority.check(packet)
    authority.fields()
    source, _, _, _ = _probe(pair)
    target = source.packet
    next_link = target.continuation
    assert next_link and next_link.sealed
    pages = [uuid4() for _ in range(4)]
    updated = closed.model_copy(
        update={
            "history": inventory(previous.union(pages)),
            "dispatch_retry": packet.seal,
        }
    )
    target = target.model_copy(
        update={"continuation": next_link.model_copy(update={"lookup_retry": updated})}
    )
    transfer = replace(
        chain,
        lookup_retry=updated,
        sealed_inventory=updated.history,
        sealed_study=target.order.rules.study,
        citation_approval=authority.approval,
        history=digest("history155"),
    )
    fresh = _grant(target, transfer, next_link.sealed.binding(target.seal))
    fresh.check(target)
    fresh.fields()
    return Case(target, fresh, authority, unsigned, charged, pages)


def test_empty_transport_keeps_recovery_bound_to_the_same_root(case: Case) -> None:
    packet = case.packet
    assert packet.effective_path(2) == ()
    start = packet.order.opens
    ticket = Ticket(
        ticket=uuid4(),
        lane=2,
        binding=digest("synthetic retained lane"),
        opens=start,
        deadline=start + timedelta(minutes=9),
        stopped=None,
    )
    checked = start + timedelta(seconds=1)
    at = checked + timedelta(seconds=packet.acquisition_seconds)
    item = CitationRecovery(
        case.fresh,
        ticket,
        checked,
        1,
        "handoff",
        digest("independently verified stop"),
        uuid4(),
        at,
        at + timedelta(seconds=60),
    )
    assert item.parameters(packet)["checked"] == checked
    with pytest.raises(PermissionError):
        replace(item, authority=case.prior).parameters(packet)
    with pytest.raises(PermissionError):
        replace(item, observed=at - timedelta(microseconds=1)).parameters(packet)
    with patch.object(Registration, "effective_path", return_value=(54, 55, 56, 57)):
        with pytest.raises((PermissionError, ValueError)):
            item.parameters(packet)


def _connection() -> Mock:
    reader = _owner()
    result = reader.exec_driver_sql.return_value
    result.scalar_one.return_value = "on"
    result.one_or_none.return_value = ("1", "1", "off")
    return reader


def test_only_one_successor_with_exact_independent_receipt(
    case: Case, tmp_path: Path
) -> None:
    link = case.fresh.transfer
    assert link and link.lookup_retry and case.prior.transfer
    assert case.packet.effective_path(2) == ()
    assert case.packet.dispatch_retry == case.prior.expected.seal
    for wrong in (
        None,
        link.comparison_approval,
        case.fresh.approval,
        *link.lookup_retry.pins,
    ):
        with pytest.raises(PermissionError):
            replace(link, citation_approval=wrong).check(case.fresh.expected)
    with pytest.raises(PermissionError):
        replace(case.prior.transfer, citation_approval=case.fresh.approval).check(
            case.prior.expected
        )
    request = Claim(case.packet, case.fresh, digest("operator"), tmp_path)
    # Earlier markers have their own complete on-disk tests. Exercise the
    # new marker on disk and check it binds the exact old approval.
    with patch("tools.experiment_reference_claim._matches", return_value=True):
        old = replace(request, evidence=case.prior)._key()
    marker = tmp_path / (old + ".attempt")
    with patch(
        "tools.experiment_reference_claim._matches",
        side_effect=lambda p, k: p != marker or _matches(p, k),
    ):
        for bad in (None, case.prior.expected.seal, case.fresh.approval):
            if bad:
                marker.write_bytes(bad.encode("ascii"))
            with pytest.raises(Unconfirmed, match="retired"):
                request._key()
        marker.write_bytes(case.prior.approval.encode("ascii"))
        assert (
            request._key()
            == replace(request)._key()
            == digest(["dispatch-retry-once-v1", old])
        )


def test_retired_permits_and_strategy_cross_check(
    case: Case, pair: prior.Example
) -> None:
    link = case.fresh.transfer
    assert link and link.lookup_retry
    reader = _connection()
    row = case.row()
    reader.execute.return_value = prior._row(row)
    args = (reader, pair.prior.expected, case.packet.trial, link.lookup_retry)
    spent = handoff.retired_inventory(*args)
    assert spent.decision == case.prior.expected
    assert spent.scope == digest("strategy") and spent.receipt == digest("trace")
    assert spent.permits == frozenset(case.pages)
    query, params = reader.execute.call_args.args
    assert dispatch_history.CLOSED in str(query)
    assert set(query.compile().params) == params.keys()
    for bad in (
        None,
        (*row[:-1], case.pages[:3]),
        (*row[:-1], [case.pages[0]] * 4),
        (*row[:-1], [link.lookup_retry.permit, *case.pages[1:]]),
        (*row[:9], "0" * 64, *row[10:]),
    ):
        reader.execute.return_value = prior._row(bad)
        with pytest.raises(PermissionError, match="retired"):
            handoff.retired_inventory(*args)


def test_independent_planning_and_conflicts(case: Case) -> None:
    grant = case.fresh
    link, pin = grant.transfer, grant.expected
    assert link
    actor = digest("operator")
    reader = _connection()
    row = (
        pin.ticket,
        link.previous,
        link.history,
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
        reader.reset_mock()
        reader.execute.side_effect = [
            prior._row(link.history),
            prior._row(row if found else None),
            prior._row(pin.basis),
        ]
        with patch.object(sealed, "verify") as verify:
            assert inspect_receipt(reader, grant, actor=actor) is found
            verify.assert_called_once_with(reader, link, pin, grant.trial, found)
        first, second, _ = reader.execute.call_args_list
        assert dispatch_history.HISTORY_QUERY in str(first.args[0])
        assert set(first.args[0].compile().params) == first.args[1].keys()
        query, params = second.args
        assert str(query).count("->>'dispatch_retry'") == 2
        assert set(query.compile().params) == params.keys()
        assert all(
            params[p] for p in ("citation_retry", "comparison_retry", "dispatch_retry")
        )
        _assert_settings(reader, operator=False)
    reader.reset_mock()
    reader.exec_driver_sql.return_value.one_or_none.return_value = ("4", "4", "off")
    with pytest.raises(PermissionError, match="planner"):
        inspect_receipt(reader, grant, actor=actor)
    reader.execute.assert_not_called()
    with pytest.raises(PermissionError, match="mode"):
        handoff.history(reader, link.previous, pin, dispatch_retry=True)


def _assert_settings(c: Mock, *, operator: bool) -> None:
    [sql] = [
        call.args[0]
        for call in c.exec_driver_sql.call_args_list
        if "set_config(" in call.args[0]
    ]
    assert sql.count(",'1',true)") == 2 and "'jit','off',true)" in sql
    assert ("read committed" if operator else "repeatable read") in sql
    assert "timeout" not in sql
    c.commit.assert_not_called()
    c.rollback.assert_not_called()


def test_operator_planner_uses_the_dedicated_write_transaction(case: Case) -> None:
    writer = _connection()
    at = case.packet.order.opens + timedelta(seconds=1)
    writer.exec_driver_sql.return_value.scalar_one.return_value = at
    writer.execute.return_value.scalar_one.return_value = True
    args = (writer, case.packet, case.fresh, case.fresh.expected)
    until = at + timedelta(seconds=7)
    writer.exec_driver_sql.return_value.one_or_none.return_value = None
    with pytest.raises(PermissionError, match="Operator"):
        endorse(*args, observed=at, audit_until=until)
    writer.execute.assert_not_called()
    writer.reset_mock()
    writer.exec_driver_sql.return_value.one_or_none.return_value = ("1", "1", "off")
    endorse(*args, observed=at, audit_until=until)
    writer.execute.assert_called_once()
    assert "gmi.study_sealed_pair(" in str(writer.execute.call_args.args[0])
    _assert_settings(writer, operator=True)


def test_verify_extends_only_the_exact_24_permit_history(
    case: Case, pair: prior.Example
) -> None:
    pin, link = case.fresh.expected, case.fresh.transfer
    assert link and link.lookup_retry and case.prior.transfer
    retry = link.lookup_retry
    assert retry.comparison and retry.observer and retry.observer.citation
    reader = _connection()

    def historical() -> Decision:
        return pair.prior.expected.model_copy(
            update={"ticket": uuid4(), "request": uuid4()}
        )

    paid = historical().model_copy(update={"seal": retry.comparison.prior_seal})
    closed, earlier = historical(), historical()
    linked = replace(
        link,
        observer_approval=paid.key,
        lookup_approval=closed.key,
        sealed_approval=earlier.key,
    )
    original = retry.observer.citation.model_copy(update={"until": paid.expires})
    reviewed = retry.model_copy(
        update={
            "observer": retry.observer.model_copy(update={"citation": original}),
            "history": retry.comparison.history,
            "dispatch_retry": None,
            "citation_retry": None,
            "comparison": None,
        }
    )

    def verify(row: tuple[object, ...]) -> None:
        reader.reset_mock()
        reader.execute.side_effect = [
            prior._row(value)
            for value in (
                pair.previous(),
                row,
                _record(case.unsigned.expected),
                (True,),
                (True,),
            )
        ]
        with (
            patch.object(
                comparison_read, "read", return_value=(*_record(paid), uuid4())
            ) as comparison,
            patch.object(
                sealed,
                "_unsigned",
                return_value=(
                    closed,
                    uuid4(),
                    earlier,
                    uuid4(),
                    reviewed,
                    case.charged,
                ),
            ),
        ):
            sealed.verify(reader, linked, pin, case.packet.trial, True)
        assert comparison.call_args.kwargs == {
            "abandoned": case.unsigned.expected.ticket,
            "retired": case.prior.expected.ticket,
        }
        _, _, old, *_ = reader.execute.call_args_list
        assert case.prior.transfer and case.prior.transfer.lookup_retry
        assert (
            old.args[1]["retry"] == case.prior.transfer.lookup_retry.model_dump_json()
        )

    row = case.row()
    verify(row)
    duplicate = next(k for k in case.charged if k != retry.permit)
    for bad in (
        (*row[:8], digest("other history"), *row[9:]),
        (*row[:4], digest("other basis"), *row[5:]),
        (*row[:-1], [duplicate, *case.pages[1:]]),
        (*row[:-1], [uuid4(), *case.pages[1:]]),
    ):
        with pytest.raises(PermissionError):
            verify(bad)
