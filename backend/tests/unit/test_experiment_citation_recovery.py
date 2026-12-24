"""SC154 synthetic Owner snapshots and the real single-use Operator controller."""

import asyncio
from contextlib import nullcontext
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
import test_experiment_citation_transfer as transfers
from sqlalchemy import Connection
from test_experiment_pair_operator import _row

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from tools import experiment_reference_claim as claims
from tools.database_diagnostics import Role, Trace
from tools.experiment_citation_recovery import CitationRecovery, Reason
from tools.experiment_source_review import Review, cited_proposal

pair = transfers.pair
candidates = transfers.candidates
_ACTOR = digest("synthetic operator")
_SEC = timedelta(seconds=1)


@pytest.fixture(scope="module")
def recovery(candidates: transfers.Candidates) -> CitationRecovery:
    _, _, packet, authority = candidates
    ticket = Ticket(
        ticket=uuid4(),
        lane=2,
        binding=digest("synthetic second ticket"),
        opens=packet.order.opens,
        deadline=packet.order.opens + timedelta(minutes=9),
        stopped=None,
    )
    checked = ticket.opens + _SEC
    observed = checked + packet.acquisition_seconds * _SEC
    return CitationRecovery(
        authority,
        ticket,
        checked,
        3,
        "connection",
        digest("independently confirmed internal disconnect, no outstanding work"),
        uuid4(),
        observed,
        observed + 60 * _SEC,
    )


def _snapshot(
    packet: Registration,
    recovery: CitationRecovery,
    state: str,
) -> tuple[Any, ...]:
    item = packet.citation
    assert item
    value = cited_proposal(packet, recovery.ticket, recovery.checked)
    now = recovery.observed
    epoch = recovery.generation
    arm = (
        recovery.request,
        epoch,
        recovery.reason,
        recovery.evidence,
        _ACTOR,
        now,
    )
    proposed = state == "proposed"
    return (
        *value.values(),
        item.inventory,
        epoch + int(proposed),
        now + 100 * _SEC if proposed else now,
        *(arm if state != "expired" else (None,) * 6),
        *((epoch + 1, now, now) if proposed else (None,) * 3),
        now,
    )


def _reader(packet: Registration, row: object) -> Mock:
    item = packet.citation
    assert item
    closed = (
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.proof,
        item.inventory,
        list(item.checksums),
    )
    reader = Mock(spec=Connection)
    reader.in_transaction.return_value = True
    reader.in_nested_transaction.return_value = False
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    reader.execute.side_effect = [_row(closed), _row(row)]
    return reader


def test_frozen_recovery_authority(
    candidates: transfers.Candidates, recovery: CitationRecovery
) -> None:
    previous, old, packet, _ = candidates
    params = recovery.parameters(packet)
    assert params["checked"] == recovery.checked
    assert params["rights"] == recovery.authority.expected.rights
    assert replace(recovery).key == recovery.key
    assert replace(recovery, request=uuid4()).key != recovery.key
    assert packet.citation
    with pytest.raises(PermissionError):
        replace(recovery, authority=old).parameters(previous)
    for bad in (
        replace(recovery, generation=0),
        replace(recovery, generation=True),
        replace(recovery, reason=cast(Reason, "unknown")),
        replace(recovery, reason=cast(Reason, "permission")),
        replace(recovery, evidence="0" * 64),
        replace(recovery, evidence=packet.citation.inventory),
        replace(recovery, request=UUID(int=0)),
        replace(recovery, request=recovery.ticket.ticket),
        replace(recovery, checked=recovery.checked + timedelta(microseconds=1)),
        replace(recovery, until=recovery.observed),
        replace(recovery, until=recovery.ticket.deadline + _SEC),
        replace(recovery, ticket=recovery.ticket.model_copy(update={"lane": 1})),
        replace(
            recovery,
            ticket=recovery.ticket.model_copy(update={"stopped": recovery.observed}),
        ),
    ):
        with pytest.raises((ValueError, PermissionError)):
            bad.parameters(packet)


def test_only_exact_unsigned_predecessor_is_eligible(
    candidates: transfers.Candidates, recovery: CitationRecovery
) -> None:
    packet = candidates[2]
    expired = _snapshot(packet, recovery, "expired")
    reader = _reader(packet, expired)
    assert not recovery.inspect(reader, packet, _ACTOR)
    query, args = reader.execute.call_args.args
    assert set(query.compile().params) == args.keys()
    assert args["expired"] == recovery.observed
    for name in (
        "evaluation_source_calls",
        "evaluation_source_plan",
        "evaluation_source_endorsements",
        "evaluation_entries",
        "evaluation_positions",
        "evaluation_comparison_tasks",
        "evaluation_projections",
        "source_turns",
    ):
        assert "NOT EXISTS (SELECT FROM gmi." + name in str(query)
    assert "NOT EXISTS (SELECT FROM pg_catalog.pg_locks" in str(query)
    for state in ("armed", "proposed"):
        snapshot = _snapshot(packet, recovery, state)
        assert recovery.status(_reader(packet, snapshot), packet, _ACTOR) == state
    armed = _snapshot(packet, recovery, "armed")
    proposed = _snapshot(packet, recovery, "proposed")
    for changed in (
        None,
        (*expired[:5], digest("wrong material"), *expired[6:]),
        (*expired[:6], recovery.generation + 1, *expired[7:]),
        (*expired[:7], recovery.observed + _SEC, *expired[8:]),
        (*expired[:-1], recovery.until),
        (*expired[:-1], recovery.ticket.deadline),
        (*expired[:8], recovery.request, *expired[9:]),
        (*armed[:8], uuid4(), *armed[9:]),
        (*armed[:11], digest("different evidence"), *armed[12:]),
        (*armed[:12], digest("other actor"), *armed[13:]),
        (*armed[:13], recovery.until, *armed[14:]),
        (*proposed[:14], recovery.generation, *proposed[15:]),
        (*proposed[:15], recovery.observed - _SEC, *proposed[16:]),
    ):
        with pytest.raises(PermissionError):
            recovery.inspect(_reader(packet, changed), packet, _ACTOR)


def test_existing_signature_is_only_read_back(
    candidates: transfers.Candidates, recovery: CitationRecovery, tmp_path: Path
) -> None:
    packet, grant = candidates[2:]
    item = packet.citation
    assert item
    proposal = cited_proposal(packet, recovery.ticket, recovery.checked)
    signed = Review(
        grant,
        recovery.ticket,
        "collection",
        uuid4(),
        proposal,
        item.inventory,
        recovery.checked,
        recovery.checked + _SEC,
        recovery.observed,
    )
    row = (
        *proposal.values(),
        item.inventory,
        item.inventory,
        signed.request,
        _ACTOR,
        True,
        True,
        True,
    )
    reader = _reader(packet, row)
    assert recovery.status(reader, packet, _ACTOR, signed=signed) == "endorsed"
    for call in reader.execute.call_args_list:
        assert "gmi.study_" not in str(call.args[0])
    with pytest.raises(PermissionError):
        recovery.status(
            _reader(packet, row),
            packet,
            _ACTOR,
            signed=replace(signed, request=uuid4()),
        )
    claim = claims.Claim(packet, grant, _ACTOR, tmp_path, recovery)
    old = replace(claim, source=signed)
    new = replace(
        old,
        source=replace(
            signed, expected=cited_proposal(packet, recovery.ticket, recovery.observed)
        ),
    )
    assert len({old._key(), claim._key(), new._key()}) == 3
    assert (
        claim._key() == replace(claim, source=replace(recovery, request=uuid4()))._key()
    )


@pytest.mark.parametrize("fault", ["ok", "lost", "absent", "revoked", "unknown"])
def test_recovery_journal_is_single_use_even_after_restart(
    candidates: transfers.Candidates,
    recovery: CitationRecovery,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    packet, authority = candidates[2:]
    transfer = authority.transfer
    assert transfer
    claim = claims.Claim(packet, authority, _ACTOR, tmp_path, recovery)
    approval = claims.Observation(
        authority.expected,
        recovery.observed,
        recovery.until,
        recovery.key,
        transfer,
        transfer.sealed_inventory,
    )
    before = _snapshot(packet, recovery, "expired")
    after = _snapshot(packet, recovery, "armed") if fault in ("lost", "ok") else before
    snapshots = iter([before, None if fault == "unknown" else after, after])
    owner = Mock(side_effect=lambda: nullcontext(_reader(packet, next(snapshots))))
    monkeypatch.setattr(
        claims,
        "_identity",
        Mock(side_effect=[(i, recovery.observed) for i in (1, 2, 3, 4)]),
    )
    monkeypatch.setattr(claims, "inspect_receipt", Mock(return_value=True))
    writer = Mock(spec=Connection)
    writer.execute.return_value = _row(True)
    writer.exec_driver_sql.return_value.scalar_one.return_value = recovery.observed
    operator = Mock(return_value=nullcontext(writer))
    current = Mock()
    review = Mock(return_value=approval)
    if fault in ("lost", "absent", "unknown"):
        writer.commit.side_effect = ConnectionError("synthetic private details")
    if fault == "revoked":
        current.side_effect = [None, None, None, PermissionError("revoked")]

    def settle() -> claims.Receipt:
        return asyncio.run(
            replace(claim, source=replace(recovery)).settle(
                owner=owner,
                operator=operator,
                current=current,
                review=review,
                trace=Trace(Role.OPERATOR, 15),
            )
        )

    if fault in ("lost", "ok"):
        result = settle()
        assert result.result == ("reconciled" if fault == "lost" else "committed")
        assert settle().result == "existing"
    else:
        with pytest.raises(claims.Unconfirmed) as denied:
            settle()
        assert "synthetic private details" not in str(denied.value.diagnostic)
        with pytest.raises(claims.Unconfirmed, match="Prior attempt"):
            settle()
    writer.execute.assert_called_once()
    query, params = writer.execute.call_args.args
    assert set(query.compile().params) == params.keys()
    assert "gmi.study_recover_citation(" in str(query)
    assert params["request"] == recovery.request
    assert params["epoch"] == recovery.generation
    assert params["evidence"] == recovery.evidence
    assert writer.commit.call_count == (0 if fault == "revoked" else 1)
    assert owner.call_count == 3
    review.assert_called_once()
    operator.assert_called_once()
    marker = tmp_path / (claim._key() + ".attempt")
    assert marker.read_bytes() == recovery.key.encode("ascii")
