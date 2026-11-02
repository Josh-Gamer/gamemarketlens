"""Phase snapshot rejects mismatched custody without changing execution authority."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.product_phase_snapshot import capture_phase

if TYPE_CHECKING:
    from test_owned_product_phase import case
else:
    from tests.unit.test_owned_product_phase import case


@pytest.mark.parametrize("buffer", [False, True])
def test_phase_snapshot_preserves_plan_fees_and_fence_in_one_read(buffer: bool) -> None:
    _service, claim, work, state, _commands, _after = case(2)
    plan = work.strategy.read_automatic_plan_bytes.return_value
    attempt = work.daily_products.read.return_value
    checkpoint = state[0].model_dump_json().encode()
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = (
        plan,
        attempt.window.day,
        3,
        attempt.model_dump(mode="json"),
        memoryview(checkpoint) if buffer else checkpoint,
    )
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        actual = capture_phase(session, claim.context)
    assert actual.plan == plan
    assert actual.attempt == attempt
    assert actual.checkpoint == checkpoint
    assert session.execute.call_count == 1
    assert session.execute.call_args.args[1] == {
        "owner": claim.context.owner_user_id,
        "request": claim.context.attempt_id,
    }


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "plan_empty",
        "plan_oversize",
        "revision_missing",
        "revision_bool",
        "attempt_missing",
        "owner",
        "request",
        "request_hash",
        "day",
        "checkpoint_empty",
        "checkpoint_oversize",
    ],
)
def test_snapshot_never_substitutes_missing_or_mismatched_custody(fault: str) -> None:
    _service, claim, work, state, _commands, _after = case()
    attempt = work.daily_products.read.return_value
    raw = attempt.model_dump(mode="json")
    row = [
        work.strategy.read_automatic_plan_bytes.return_value,
        attempt.window.day,
        1,
        raw,
        state[0].model_dump_json().encode(),
    ]
    if fault == "plan_empty":
        row[0] = b""
    elif fault == "plan_oversize":
        row[0] = b"x" * 65537
    elif fault == "revision_missing":
        row[2] = None
    elif fault == "revision_bool":
        row[2] = True
    elif fault == "attempt_missing":
        row[3] = {}
    elif fault == "owner":
        raw["owner_user_id"] = str(UUID(int=99))
    elif fault == "request":
        raw["attempt_id"] = str(UUID(int=99))
    elif fault == "request_hash":
        raw["request_sha256"] = "f" * 64
    elif fault == "day":
        row[1] = attempt.window.day + timedelta(days=1)
    elif fault == "checkpoint_empty":
        row[4] = b""
    elif fault == "checkpoint_oversize":
        row[4] = b"x" * 16385
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = (
        None if fault == "missing" else tuple(row)
    )
    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        with pytest.raises(PersistenceValidationError):
            capture_phase(session, claim.context)


def test_snapshot_without_worker_cannot_read_saved_custody() -> None:
    _service, claim, _work, _state, _commands, _after = case()
    session = MagicMock()
    with pytest.raises(PersistenceValidationError):
        capture_phase(session, claim.context)
    session.execute.assert_not_called()
