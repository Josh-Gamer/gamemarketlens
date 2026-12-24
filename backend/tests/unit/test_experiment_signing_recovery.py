"""SC158. Exercise the signing handoff after two independent metadata checks.

Only synthetic SQL rows, the already verified prefix and the in-memory decision
are supplied here. No assertion about the historical transport failure.
"""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import psycopg
import pytest
import test_experiment_dispatch_probe as dispatch
import test_experiment_prepared_operator as prepared
import test_experiment_registered_admission as admission
from sqlalchemy import Connection
from test_experiment_dispatch_transfer import _connection

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.claim_graph import Link
from game_market_intel.research_reports.quality_pair.experiment_inventory import POLICY
from game_market_intel.services.experiment_evidence import Review
from game_market_intel.services.experiment_reference_inventory import Item, Schedule
from game_market_intel.services.experiment_witness import Receipt
from game_market_intel.storage.postgresql import (
    operator_recovery_catalog,
    registered_recovery_catalog,
    seal_recovery_catalog,
)
from tools import experiment_draft_review as drafts
from tools import experiment_reference_claim as claims
from tools import experiment_source_review as sources
from tools.experiment_review_window import Pending
from tools.experiment_source_probe import SourceProbe

clock = prepared.clock
pair = admission.pair
candidates = admission.candidates
case = admission.case
probe = admission.probe

_ACTOR = digest("synthetic Operator")


def _draft(p: SourceProbe) -> drafts.Endorsement:
    t, packet, pin = p.ticket, p.packet, p.authority.expected
    item = Item(
        identifier=digest("item"),
        record=digest("record"),
        permission=digest("permission"),
        until=pin.expires,
    )
    schedule = Schedule(
        version="paired-complete-uses-v2",
        decision=pin.key,
        sources=digest("sources"),
        collection=digest("root"),
        strategy=digest("comparison"),
        items=(item,),
    )
    review = Review(
        version="paired-placement-review-v1",
        policy=POLICY,
        batch=packet.scope,
        sample=packet.targets[1].key,
        head=digest("third answer"),
        upstream=digest("upstream"),
        links=(Link(unit_id="unit", relation="observation", depends_on=()),),
    )
    receipt = Receipt(
        version="paired-reviewed-inventory-v2",
        registration=packet.seal,
        ticket=t.ticket,
        root=schedule.collection,
        review=review,
        approval=digest("decision"),
        frozen=p.baseline,
        proof=digest("proof"),
        checksum=digest("inventory"),
        schedule=schedule,
    )
    return drafts.Endorsement(
        p.authority, t, uuid4(), receipt, p.baseline + timedelta(seconds=60)
    )


@dataclass(frozen=True)
class Prepared:
    probe: SourceProbe
    vote: sources.Review | drafts.Endorsement
    history: tuple[object, ...] = ()
    live: tuple[object, ...] = ()
    rebuild: Mock | None = None

    @property
    def start(self) -> datetime:
        v = self.vote
        return v.observed if isinstance(v, sources.Review) else v.receipt.frozen

    def snapshot(
        self, c: Mock, saved: dict[str, object], at: datetime, *, changed: bool
    ) -> None:
        """A new Owner view. Only committed Operator parameters can supply an ACK."""
        v = self.vote
        rows = c.execute.return_value.one_or_none
        if isinstance(v, drafts.Endorsement):
            bounds = (v.ticket.opens, v.ticket.deadline)
            if not saved:
                rows.return_value = (*bounds, None, not changed)
                return
            raw = saved["document"]
            assert isinstance(raw, bytes)
            sealed = Receipt.read(raw, sha256(raw).hexdigest())
            rows.return_value = (
                *bounds,
                saved["task"],
                saved["request"],
                saved["prior"],
                sealed.proof,
                sealed.checksum,
                saved["pin"],
                _ACTOR,
                True,
                True,
                True,
            )
            return
        ack = (saved["request"], _ACTOR, True, True, True) if saved else (None,) * 5
        live: tuple[object, ...] = (*self.live[:-1], at)
        if changed:
            live = (99, *live[1:])
        rows.side_effect = [
            self.history,
            (*v.expected.values(), v.projections, v.projections, *ack),
            live,
        ]

    def unsigned(self, c: Connection, at: datetime) -> None:
        """Confirm the same live proposal without rebuilding the underlying material."""
        v, p = self.vote, self.probe
        if isinstance(v, drafts.Endorsement):
            Pending(at, v.until, None).require(
                draft=True, deadline=p.ticket.deadline, lookup_lease=False
            )
            assert not drafts.inspect(c, p.packet, v, approved=v.key, actor=_ACTOR)
        else:
            assert not sources.inspect(c, p.packet, v, _ACTOR)
            epoch, agent, lease = self.live[:3]
            assert isinstance(epoch, int) and isinstance(agent, str)
            assert isinstance(lease, datetime)
            Pending(at, lease, v.first).require(
                draft=False,
                deadline=v.until,
                lookup_lease=p.lookup_lease,
                acquisition_seconds=p.packet.acquisition_seconds,
            )
            p.match(c, v, epoch, agent, lease)


def _prepare(probe: SourceProbe, phase: str, *, seal: bool = False) -> Prepared:
    previous = admission._successor(probe, registered_recovery_catalog.CONTRACT)
    p = admission._successor(previous, operator_recovery_catalog.CONTRACT)
    if seal:
        p = admission._successor(p, seal_recovery_catalog.CONTRACT)
        assert p.packet.seal_retry and p.catalog == seal_recovery_catalog.CONTRACT
    assert p.packet.effective_path(2) == ()
    if phase == "draft":
        return Prepared(p, _draft(p))
    reader = _connection()
    rows = reader.execute.return_value.one_or_none
    if phase == "strategy":
        replay, live, historical = dispatch._data(p)
        rows.side_effect = (live, historical)
        vote, *_ = p.retained_review(
            reader, request=uuid4(), until=p.ticket.deadline, rebuild=replay
        )
        return Prepared(p, vote, historical, live, replay)
    root = replace(
        p,
        phase="collection",
        generation=0,
        head=p.ticket.binding,
        worker=None,
        retained_scope=None,
        retained_receipt=None,
    )
    item = p.packet.citation
    assert item and phase == "collection"
    checked = p.baseline + timedelta(seconds=10)
    original = (
        item.prior,
        item.checked,
        item.scope,
        item.receipt,
        item.review,
        item.proof,
        item.inventory,
        list(item.checksums),
    )
    offer: tuple[object, ...] = (
        1,
        digest("worker"),
        checked + timedelta(seconds=177),
        checked,
        *original[2:7],
        checked,
        checked,
        [],
        [],
        checked + timedelta(seconds=2),
    )
    rows.side_effect = (original, offer)
    vote, *_ = root.cited_review(reader, request=uuid4(), until=p.ticket.deadline)
    return Prepared(root, vote, original, offer)


@pytest.mark.parametrize("seal", [False, True])
@pytest.mark.parametrize("phase", ["collection", "strategy", "draft"])
@pytest.mark.parametrize(
    "fault", ["recover", "lost_ack", "changed", "expired", "revoked", "unknown_write"]
)
def test_probe_loss_after_review(
    probe: SourceProbe,
    clock: prepared.Clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    phase: str,
    fault: str,
    seal: bool,
) -> None:
    data = _prepare(probe, phase, seal=seal)
    p, vote = data.probe, data.vote
    auth = p.authority
    assert auth.transfer
    claim = claims.Claim(p.packet, auth, _ACTOR, tmp_path, vote)
    marker = tmp_path / (claim._key() + ".attempt")
    # Prefix history has separate tests. Leave source/draft inspection, signing,
    # transaction fencing and the committed independent readback intact.
    monkeypatch.setattr(claims, "inspect_receipt", Mock(return_value=True))
    channels = prepared.Recovery(clock)
    old, fresh = channels.old, channels.fresh
    channels.failure = prepared.disconnect(
        psycopg.errors.IdleSessionTimeout(prepared.PRIVATE)
    )
    readers: list[Mock] = []
    saved: dict[str, object] = {}
    origin = clock.now

    def now() -> datetime:
        return data.start + timedelta(seconds=clock.now - origin)

    @contextmanager
    def owner() -> Iterator[Connection]:
        c = _connection()
        readers.append(c)
        c.exec_driver_sql.return_value.one.return_value = (
            len(readers),
            now(),
            True,
            digest("Owner"),
            "on",
            "repeatable read",
            True,
            True,
        )
        data.snapshot(c, saved, now(), changed=fault == "changed" and bool(old.closed))
        if saved:
            assert fresh.closed == 1
        yield c

    def check() -> None:
        with owner() as reader:
            try:
                data.unsigned(reader, now())
            finally:
                reader.rollback()

    def inspect() -> claims.Observation:
        for phase_name in ("eligibility_first", "eligibility_second"):
            with old.diag.step(phase_name):
                clock.now += 1
                check()
        assert not marker.exists() and not old.c.exec_driver_sql.called
        until = now() + timedelta(seconds=10) if fault == "expired" else vote.until
        return claims.Observation(
            auth.expected,
            now(),
            until,
            vote.key,
            auth.transfer,
            auth.transfer.sealed_inventory if auth.transfer else None,
        )

    review = Mock(side_effect=inspect)

    def reconcile() -> bool:
        assert channels.check() and not marker.exists()
        review.assert_called_once_with()
        check()
        return True

    channels.reconcile.side_effect = reconcile
    writer = fresh.c
    row = writer.exec_driver_sql.return_value
    row.one.side_effect = lambda: (
        100,
        now(),
        True,
        _ACTOR,
        "off",
        "read committed",
        True,
        True,
    )
    row.one_or_none.return_value = ("1", "1", "off")
    row.scalar_one.side_effect = now
    writer.execute.return_value.scalar_one_or_none.return_value = True
    if fault == "unknown_write":
        writer.execute.side_effect = channels.failure

    def current() -> None:
        if fault == "revoked" and fresh.resumed:
            raise PermissionError(prepared.PRIVATE)

    def commit() -> None:
        assert marker.read_bytes() == vote.key.encode("ascii") and not saved
        saved.update(writer.execute.call_args.args[1])
        if fault == "lost_ack":
            raise ConnectionError(prepared.PRIVATE)

    writer.commit.side_effect = commit
    final = Mock(side_effect=check)

    def run() -> claims.Receipt:
        return asyncio.run(
            replace(claim).settle(
                owner=owner,
                operator=lambda: channels.writer.transaction(
                    reconcile=channels.reconcile, replace=channels.replace
                ),
                review=review,
                current=current,
                trace=old.trace,
                diagnostics=old.diag,
                final_check=final,
            )
        )

    if fault in ("recover", "lost_ack"):
        result = run()
        assert result.result == ("committed" if fault == "recover" else "reconciled")
        assert result.approval == vote.key and result.verified == now()
        assert "readback=matched" in old.diag.safe()
        assert run().result == "existing"
        final.assert_called_once_with()
        writer.commit.assert_called_once_with()
        assert saved["request"] == vote.request and saved["task"] == p.ticket.ticket
        assert marker.read_bytes() == vote.key.encode("ascii")
    else:
        with pytest.raises(claims.Unconfirmed):
            run()
        final.assert_not_called()
        writer.commit.assert_not_called()
        assert not saved
        if fault == "unknown_write":
            assert marker.exists() and "readback=absent" in old.diag.safe()
            with pytest.raises(claims.Unconfirmed, match="Prior attempt"):
                run()
        else:
            assert not marker.exists()
            assert "write_attempted=no commit=no" in old.diag.safe()
            stage = {
                "changed": "operator_reconcile",
                "expired": "operator_approval",
                "revoked": "operator_current",
            }[fault]
            assert f"stage={stage} type=permission" in old.diag.safe()
    channels.reject_replay()
    review.assert_called_once_with()
    if data.rebuild:
        data.rebuild.verify.assert_called_once()
    channels.reconcile.assert_called_once_with()
    old.c.execute.assert_not_called()
    old.c.commit.assert_not_called()
    assert (
        channels.replace.call_count
        == fresh.issued
        == fresh.closed
        == int(fault != "changed")
    )
    if fault in ("recover", "lost_ack", "unknown_write"):
        writer.execute.assert_called_once()
        name = "study_endorse" if phase == "draft" else "study_endorse_sources"
        sql, params = writer.execute.call_args.args
        assert f"gmi.{name}(" in str(sql)
        if phase != "draft":
            assert params["kind"] == phase
    else:
        writer.execute.assert_not_called()
    for reader in readers:
        reader.rollback.assert_called_once()
        reader.commit.assert_not_called()
    safe = old.diag.safe()
    assert safe.startswith("first_error=operator_probe ")
    assert safe.count("stage=eligibility_") == 2
    assert "SQLSTATE=57P05" in safe and prepared.PRIVATE not in safe
