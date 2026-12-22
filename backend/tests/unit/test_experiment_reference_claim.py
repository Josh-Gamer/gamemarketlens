"""One write at most, even on process restart and lost acknowledgements."""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4, uuid5

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from test_experiment_prefix_decision import _case, _decision

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services.experiment_source_review import Proposal
from tools.database_diagnostics import Role, Trace
from tools.experiment_reference_claim import Claim, Observation, Receipt, Unconfirmed
from tools.experiment_reference_operator import Evidence
from tools.experiment_source_review import Review
from tools.experiment_transfer import Transfer


@pytest.mark.parametrize(
    "mode",
    [
        "success",
        "lost",
        "cancelled",
        "uncommitted",
        "revoke",
        "missing",
        "dirty",
        "stale",
        "duplicate",
        "conflict",
        "expired",
        "autocommit",
        "idle",
        "nested",
        "clock_revoke",
    ],
)
@pytest.mark.parametrize(
    "phase",
    [
        "prefix",
        "transfer",
        "recheck",
        "resume",
        "revisit",
        "rebound",
        "cited",
        "fresh",
        "comparison",
    ],
)
def test_claim_preserves_originals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, phase: str
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    cur = case[2]
    packet = cur.suffix.target
    t = cur.prior.now
    link = Transfer(uuid4(), digest("history")) if phase == "transfer" else None
    previous = None
    rechecked = None
    resumed = None
    signed = None
    if phase in ("recheck", "resume", "revisit", "rebound"):
        assert packet.continuation
        prior = uuid4()
        draft = SettledDraft(
            version="settled-draft-v1",
            previous=prior,
            operation=uuid5(prior, "control-v1/3"),
            completed=packet.order.opens - timedelta(seconds=1),
            seal=digest("sealed"),
            head=digest("last"),
            ledger=digest("debit"),
            response_hash=digest("answer"),
            root=digest("root"),
            strategy_proof=digest("strategy"),
            trace=digest("trace"),
            consumed=1,
        )
        intent = packet.continuation.model_copy(
            update={"acquisition_seconds": 180, "draft": draft}
        )
        packet = packet.model_copy(update={"continuation": intent})
        pin = pin.model_copy(update={"seal": packet.seal})
        link = Transfer(prior, digest("renewed"), True, uuid4(), digest("earlier"))
        base = digest(["transfer-once-v1", str(pin.owner), str(prior)])
        previous = tmp_path / (base + ".attempt")
        evidence = Evidence(pin, pin.key, packet.trial, link)
        probe = Claim(packet, evidence, digest("operator"), tmp_path)
        for wrong in (None, digest("other")):
            if wrong:
                previous.write_bytes(wrong.encode())
            with pytest.raises(Unconfirmed, match="original transfer"):
                probe._key()
        previous.write_bytes(digest("earlier").encode())
        assert probe._key() != base
        if phase in ("resume", "revisit", "rebound"):
            second = probe._key()
            rechecked = tmp_path / (second + ".attempt")
            link = replace(link, resume_of=uuid4(), recheck_approval=digest("second"))
            evidence = Evidence(pin, pin.key, packet.trial, link)
            probe = replace(probe, evidence=evidence)
            for wrong in (None, digest("earlier"), pin.key):
                if wrong:
                    rechecked.write_bytes(wrong.encode())
                with pytest.raises(Unconfirmed, match="interrupted recheck"):
                    probe._key()
            rechecked.write_bytes(digest("second").encode())
            assert probe._key() not in (base, second)
            if phase in ("revisit", "rebound"):
                third = probe._key()
                resumed = tmp_path / (third + ".attempt")
                link = replace(
                    link, revisit_of=uuid4(), resume_approval=digest("third")
                )
                probe = replace(
                    probe, evidence=Evidence(pin, pin.key, packet.trial, link)
                )
                with pytest.raises(Unconfirmed, match="interrupted resume"):
                    probe._key()
                resumed.write_bytes(digest("third").encode())
                assert probe._key() not in (base, second, third)
                for duplicate in (
                    link.previous,
                    link.recheck_of,
                    link.resume_of,
                    pin.ticket,
                ):
                    with pytest.raises(PermissionError):
                        replace(link, revisit_of=duplicate).check(pin)
                if phase == "rebound":
                    fourth = probe._key()
                    signed = tmp_path / (fourth + ".attempt")
                    link = replace(
                        link, rebound_of=uuid4(), signed_approval=digest("signed")
                    )
                    probe = replace(
                        probe, evidence=Evidence(pin, pin.key, packet.trial, link)
                    )
                    for wrong in (None, digest("third"), pin.key):
                        if wrong:
                            signed.write_bytes(wrong.encode())
                        with pytest.raises(Unconfirmed, match="signed predecessor"):
                            probe._key()
                    signed.write_bytes(digest("signed").encode())
                    assert probe._key() not in (base, second, third, fourth)
                    with pytest.raises(PermissionError):
                        replace(link, rebound_of=link.revisit_of).check(pin)
                    with pytest.raises(PermissionError):
                        replace(link, signed_approval=pin.key).check(pin)
        changed = pin.model_copy(update={"request": uuid4()})
        revised = Evidence(changed, changed.key, packet.trial, link)
        assert replace(probe, evidence=revised)._key() == probe._key()
    evidence = Evidence(pin, pin.key, packet.trial, link)
    actor = digest("operator")
    source = None
    if phase in ("cited", "fresh", "comparison"):
        cited = phase == "cited"
        ticket = Ticket(
            ticket=pin.ticket if cited else uuid4(),
            binding=pin.head if cited else digest("fresh"),
            lane=1 if cited else 2,
            opens=packet.order.opens,
            deadline=packet.order.opens + timedelta(hours=1),
            stopped=None,
        )
        proposal = Proposal(
            prior=ticket.binding if phase == "fresh" else digest("strategy"),
            checked=t,
            scope=digest("scope"),
            receipt=digest("receipt"),
            review=digest("review"),
            proof=digest("proof"),
        )
        source = Review(
            evidence,
            ticket,
            "collection" if phase == "fresh" else "strategy",
            uuid4(),
            proposal,
            digest("inventory"),
            t,
            t,
            t + timedelta(seconds=60),
        )
    expected = source.key if source else pin.key
    seen: list[str] = []
    saved = False
    readers = []
    calls = 0
    op = Mock(spec=Connection)
    op.in_transaction.return_value = True
    op.execute.return_value.scalar_one.return_value = True
    op.execute.return_value.scalar_one_or_none.return_value = True

    def identity(c: Mock, reader: bool, pid: int) -> None:
        raw = c.connection.driver_connection
        raw.autocommit = not reader and mode == "autocommit"
        raw.info.transaction_status = (
            TransactionStatus.IDLE
            if not reader and mode == "idle"
            else TransactionStatus.INTRANS
        )
        c.in_nested_transaction.return_value = not reader and mode == "nested"
        row = c.exec_driver_sql.return_value
        row.scalar_one.return_value = "on" if reader else t
        row.one.return_value = (
            pid,
            t,
            True,
            digest("owner") if reader else actor,
            "on" if reader else "off",
            "repeatable read" if reader else "read committed",
            True,
            True,
        )

    identity(op, False, 2)

    @contextmanager
    def owner() -> Iterator[Connection]:
        nonlocal readers
        c = Mock(spec=Connection)
        readers.append(c)
        seen.append("read")
        c.in_transaction.return_value = True
        identity(c, True, 1 if len(readers) == 1 or mode == "duplicate" else 3)
        row = c.execute.return_value
        row.scalar_one_or_none.return_value = (
            pin.basis if mode != "dirty" else digest("wrong")
        )
        prefix: tuple[object, ...] | None = (
            (
                pin.ticket,
                pin.origin,
                *pin.operations,
                pin.request,
                pin.basis,
                pin.rights,
                pin.carry,
                actor if mode != "conflict" or source else digest("other"),
                pin.expires,
                pin.head,
                True,
                True,
            )
            if source or (saved and mode != "missing")
            else None
        )
        if link:
            row.scalar_one_or_none.side_effect = [
                pin.basis if mode != "dirty" else digest("wrong"),
                link.history,
            ]
            if prefix:
                prefix = (pin.ticket, link.previous, link.history, *prefix[4:])
        if source:
            ack = (
                (
                    source.request,
                    actor if mode != "conflict" else digest("other"),
                    True,
                    True,
                    True,
                )
                if saved and mode != "missing"
                else (None, None, None, None, True)
            )
            result = (
                *source.expected.values(),
                source.projections,
                source.projections,
                *ack,
            )
            row.one_or_none.side_effect = [prefix, result]
        else:
            row.one_or_none.return_value = prefix
        yield c

    def commit() -> None:
        nonlocal saved
        if mode == "uncommitted":
            raise OSError("sensitive exception")
        saved = True
        if mode == "lost":
            raise ConnectionError("sensitive exception")
        if mode == "cancelled":
            raise asyncio.CancelledError("sensitive exception")

    @contextmanager
    def writer() -> Iterator[Connection]:
        op.commit.side_effect = commit
        try:
            yield op
        finally:
            seen.append("closed")

    def check() -> None:
        nonlocal calls
        calls += 1
        if mode == "clock_revoke" and op.execute.called:
            if op.exec_driver_sql.call_count >= (3 if source else 4):
                raise PermissionError("sensitive exception")
        if op.execute.called and mode == "revoke":
            raise PermissionError("sensitive exception")

    def run() -> Receipt:
        prior = t - timedelta(seconds=1) if mode == "stale" else t
        if source:
            until = t if mode == "expired" else source.until
            grant = Observation(pin, prior, until, expected)
        else:
            grant = Observation(
                pin, prior, t if mode == "expired" else cur.prior.until, transfer=link
            )
        return asyncio.run(
            Claim(packet, evidence, actor, tmp_path, source).settle(
                owner=owner,
                operator=writer,
                review=lambda: grant,
                current=check,
                trace=Trace(Role.OPERATOR, 15),
            )
        )

    if mode in {"success", "lost", "cancelled"}:
        proof = run()
        assert proof.approval == expected and proof.verified == t
        assert proof.result == ("committed" if mode == "success" else "reconciled")
        assert proof.diagnostic and "sensitive" not in proof.diagnostic
        assert seen == ["read", "closed", "read"] and calls == 4
        calls = 0
        assert run().result == "existing" and calls == 0
        if previous is not None:
            marks = list(tmp_path.iterdir())
            history = (previous, rechecked, resumed, signed)
            assert len(marks) == 1 + sum(path is not None for path in history)
            for suspect in marks:
                saved_key = suspect.read_bytes()
                suspect.write_bytes(digest("wrong").encode())
                with pytest.raises(Unconfirmed):
                    run()
                suspect.write_bytes(saved_key)
            assert run().result == "existing" and calls == 0
        if source:
            original = source
            shift = timedelta(seconds=1)
            for source in (
                replace(original, until=original.until - shift),
                replace(original, observed=original.observed + shift),
                replace(original, first=original.first - shift),
                replace(
                    original,
                    ticket=original.ticket.model_copy(
                        update={"deadline": original.ticket.deadline - shift}
                    ),
                ),
            ):
                with pytest.raises((Unconfirmed, PermissionError)):
                    run()
            source = original
            marker = next(tmp_path.iterdir())
            marker.write_bytes(digest("wrong").encode())
            with pytest.raises(Unconfirmed):
                run()
            marker.unlink()
            with pytest.raises(Unconfirmed):
                run()
            marker.write_bytes(expected.encode())
            assert calls == 0
    elif mode == "stale" and source is None:
        with pytest.raises(PermissionError, match="predates"):
            run()
    else:
        with pytest.raises(Unconfirmed) as error:
            run()
        assert "sensitive" not in str(error.value)
        if mode in {"revoke", "uncommitted", "missing"}:
            with pytest.raises(Unconfirmed, match="Prior attempt"):
                run()
    if previous is not None:
        assert previous.read_bytes() == digest("earlier").encode()
    if rechecked is not None:
        assert rechecked.read_bytes() == digest("second").encode()
    if resumed is not None:
        assert resumed.read_bytes() == digest("third").encode()
    if signed is not None:
        assert signed.read_bytes() == digest("signed").encode()
    markers = (previous, rechecked, resumed, signed)
    files = [p for p in tmp_path.iterdir() if p not in markers]
    refused = {"dirty", "stale", "expired", "autocommit", "idle", "nested"}
    if mode in refused:
        assert not files
        op.execute.assert_not_called()
    else:
        assert len(files) == 1 and files[0].read_bytes() == expected.encode()
        op.execute.assert_called_once()
        if link:
            call, values = op.execute.call_args.args
            action = "study_retain" if link.settled else "study_transfer"
            assert f"gmi.{action}(" in str(call)
            assert values["previous"] == link.previous
            assert values["history"] == link.history
    if mode in {"revoke", "clock_revoke"}:
        op.rollback.assert_called_once()
    assert op.commit.call_count == int(mode not in refused | {"revoke", "clock_revoke"})
    for reader in readers:
        reader.rollback.assert_called_once()
        reader.commit.assert_not_called()
