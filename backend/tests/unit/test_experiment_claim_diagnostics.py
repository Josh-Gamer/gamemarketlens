"""Synthetic claim boundaries, acknowledgement loss and body-free evidence."""

import asyncio
from contextlib import nullcontext
from pathlib import Path
from time import monotonic
from unittest.mock import Mock
from uuid import uuid4

import psycopg
import pytest
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.exc import DBAPIError
from test_experiment_prefix_decision import _case, _decision

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from tools import experiment_reference_claim as claims
from tools.database_diagnostics import Role, Trace
from tools.experiment_reference_claim import ClaimDiagnostics
from tools.experiment_reference_operator import Evidence

PRIVATE = "synthetic_private_content"


def test_external_timing_and_wrapped_error_have_only_allowed_labels() -> None:
    diag = ClaimDiagnostics()
    for label in (
        "operator_prewarm",
        "operator_reuse",
        "operator_handoff",
        "eligibility_first",
        "eligibility_second",
        "lease_wait",
        "lease_final",
        "observation",
        "snapshot",
        "source",
        "worker",
        "audit",
    ):
        diag.record(label, monotonic(), remaining=35.125)
        assert f"stage={label} ok elapsed_ms=" in diag.safe()
    failure = RuntimeError(PRIVATE)
    failure.__cause__ = DBAPIError(
        PRIVATE, (PRIVATE,), psycopg.errors.TransactionTimeout(PRIVATE)
    )
    diag.record("operator_reuse", monotonic(), remaining=-0.25, error=failure)
    diag.record("lease_final", monotonic(), error=type(PRIVATE, (Exception,), {})())
    with pytest.raises(ValueError) as refused:
        diag.record(PRIVATE, monotonic())
    safe = diag.safe()
    assert "first_error=operator_reuse" in safe
    assert "type=driver SQLSTATE=25P04 cause=transaction_timeout" in safe
    assert "type=other SQLSTATE=- cause=unknown" in safe
    assert "remaining_ms=35125" in safe and "remaining_ms=-250" in safe
    assert PRIVATE not in safe + str(refused.value)


def test_only_the_scoped_execute_counts_as_a_write_attempt() -> None:
    engine = create_engine("sqlite://")
    first, second = ClaimDiagnostics(), ClaimDiagnostics()
    try:
        with engine.connect() as conn:
            with pytest.raises(PermissionError), first.endorsement(conn):
                conn.exec_driver_sql("SELECT 1")
                raise PermissionError(PRIVATE)
            with second.endorsement(conn):
                conn.execute(text("SELECT 1"))
        assert "write_attempted=no" in first.safe()
        assert "write_attempted=yes" in second.safe()
        assert PRIVATE not in first.safe()
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("fault", "first", "readback"),
    [
        ("review", "review", "not_checked"),
        ("operator", "operator_session", "not_checked"),
        ("send", "send_current", "absent"),
        ("rollback", "endorsement", "unknown"),
        ("revoked", "commit_current", "absent"),
        ("lease_timeout", "lease_final", "absent"),
        ("lease_disconnected", "lease_final", "absent"),
        ("lost", "commit", "matched"),
        ("absent", "commit", "absent"),
        ("unavailable", "receipt", "unknown"),
        ("success", "-", "matched"),
    ],
)
def test_first_fault_survives_cleanup_and_independent_readback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    first: str,
    readback: str,
) -> None:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    packet = case[2].suffix.target
    prior = case[2].prior
    evidence = Evidence(pin, pin.key, packet.trial)
    claim = claims.Claim(packet, evidence, digest("operator"), tmp_path)
    final_check = Mock()
    if fault == "lease_timeout":
        final_check.side_effect = TimeoutError(PRIVATE)
    elif fault == "lease_disconnected":
        final_check.side_effect = ConnectionResetError(PRIVATE)
    diag = ClaimDiagnostics()
    review = Mock(return_value=claims.Observation(pin, prior.now, prior.until))
    current = Mock()
    writer = Mock(spec=Connection)
    writer.in_transaction.return_value = True
    writer.exec_driver_sql.return_value.scalar_one.return_value = prior.now
    writer.execute.return_value.scalar_one.return_value = True
    operator = Mock(return_value=nullcontext(writer))
    owner = Mock(side_effect=lambda: nullcontext(Mock(spec=Connection)))
    identities = Mock(side_effect=[(i, prior.now) for i in (1, 2, 3)])
    monkeypatch.setattr(claims, "_identity", identities)
    outcome: bool | Exception = fault in ("success", "lost")
    if fault == "review":
        review.side_effect = TimeoutError(PRIVATE)
    elif fault == "operator":
        operator.side_effect = ConnectionError(PRIVATE)
    elif fault == "send":
        current.side_effect = [None, None, TimeoutError(PRIVATE)]
    elif fault == "revoked":
        current.side_effect = [None, None, None, PermissionError(PRIVATE)]
    elif fault == "rollback":
        writer.execute.side_effect = DBAPIError(
            PRIVATE, None, psycopg.errors.InsufficientPrivilege(PRIVATE)
        )
        writer.rollback.side_effect = ConnectionError(PRIVATE)
        outcome = RuntimeError(PRIVATE)
    elif fault in ("lost", "absent"):
        writer.commit.side_effect = ConnectionResetError(PRIVATE)
    elif fault == "unavailable":
        outcome = TimeoutError(PRIVATE)
    monkeypatch.setattr(claims, "inspect_receipt", Mock(side_effect=[False, outcome]))
    attempt = claim.settle(
        owner=owner,
        operator=operator,
        review=review,
        current=current,
        trace=Trace(Role.OPERATOR, 15),
        final_check=final_check,
        diagnostics=diag,
    )
    if fault in ("success", "lost"):
        receipt = asyncio.run(attempt)
        assert receipt.result == ("committed" if fault == "success" else "reconciled")
    else:
        with pytest.raises(claims.Unconfirmed) as refused:
            asyncio.run(attempt)
        assert refused.value.diagnostic == diag.safe()
        assert PRIVATE not in str(refused.value)
    safe = diag.safe()
    assert PRIVATE not in safe and pin.key not in safe
    assert f"first_error={first} " in safe
    assert f"baseline=absent readback={readback}" in safe
    assert owner.call_count == (1 if readback == "not_checked" else 2)
    assert writer.execute.call_count == int(fault not in ("review", "operator", "send"))
    assert writer.commit.call_count == int(
        fault in ("success", "lost", "absent", "unavailable")
    )
    if fault.startswith("lease_"):
        final_check.assert_called_once_with()
        writer.rollback.assert_called_once_with()
        assert "commit=no" in safe
        assert len(list(tmp_path.glob("*.attempt"))) == 1
    elif fault == "rollback":
        assert "stage=endorsement type=driver SQLSTATE=42501" in safe
        assert "stage=writer_rollback type=transport" in safe
        assert "stage=receipt type=runtime" in safe
    if fault in ("review", "operator", "send"):
        assert "write_attempted=no commit=no" in safe
    if fault in ("success", "unavailable"):
        assert "commit=acknowledged" in safe
    if fault in ("absent", "lost"):
        assert "commit=attempted" in safe
