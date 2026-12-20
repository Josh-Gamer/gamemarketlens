"""One write at most, even on process restart and lost acknowledgements."""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from psycopg.pq import TransactionStatus
from sqlalchemy import Connection
from test_experiment_prefix_decision import _case, _decision

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools.database_diagnostics import Role, Trace
from tools.experiment_reference_claim import Claim, Observation, Receipt, Unconfirmed
from tools.experiment_reference_operator import Evidence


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
def test_claim_preserves_originals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    cur = case[2]
    packet = cur.suffix.target
    t = cur.prior.now
    evidence = Evidence(pin, pin.key, packet.trial)
    actor = digest("operator")
    seen: list[str] = []
    saved = False
    readers = []
    calls = 0
    op = Mock(spec=Connection)
    op.in_transaction.return_value = True
    op.execute.return_value.scalar_one.return_value = True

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
        row.one_or_none.return_value = (
            (
                pin.ticket,
                pin.origin,
                *pin.operations,
                pin.request,
                pin.basis,
                pin.rights,
                pin.carry,
                actor if mode != "conflict" else digest("other"),
                pin.expires,
                pin.head,
                True,
                True,
            )
            if saved and mode != "missing"
            else None
        )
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
            if op.exec_driver_sql.call_count >= 4:
                raise PermissionError("sensitive exception")
        if op.execute.called and mode == "revoke":
            raise PermissionError("sensitive exception")

    def run() -> Receipt:
        prior = t - timedelta(seconds=1) if mode == "stale" else t
        grant = Observation(pin, prior, t if mode == "expired" else cur.prior.until)
        return asyncio.run(
            Claim(packet, evidence, actor, tmp_path).settle(
                owner=owner,
                operator=writer,
                review=lambda: grant,
                current=check,
                trace=Trace(Role.OPERATOR, 15),
            )
        )

    if mode in {"success", "lost", "cancelled"}:
        proof = run()
        assert proof.approval == pin.key and proof.verified == t
        assert proof.result == ("committed" if mode == "success" else "reconciled")
        assert proof.diagnostic and "sensitive" not in proof.diagnostic
        assert seen == ["read", "closed", "read"] and calls == 4
        calls = 0
        assert run().result == "existing" and calls == 0
    elif mode == "stale":
        with pytest.raises(PermissionError, match="predates"):
            run()
    else:
        with pytest.raises(Unconfirmed) as error:
            run()
        assert "sensitive" not in str(error.value)
        if mode in {"revoke", "uncommitted", "missing"}:
            with pytest.raises(Unconfirmed, match="Prior attempt"):
                run()
    files = list(tmp_path.iterdir())
    refused = {"dirty", "stale", "expired", "autocommit", "idle", "nested"}
    if mode in refused:
        assert not files
        op.execute.assert_not_called()
    else:
        assert len(files) == 1 and files[0].read_bytes() == evidence.approval.encode()
        op.execute.assert_called_once()
    if mode in {"revoke", "clock_revoke"}:
        op.rollback.assert_called_once()
    assert op.commit.call_count == int(mode not in refused | {"revoke", "clock_revoke"})
    for reader in readers:
        reader.rollback.assert_called_once()
        reader.commit.assert_not_called()
