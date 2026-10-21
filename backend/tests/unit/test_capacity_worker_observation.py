"""Observation retains scheduling semantics, bounds and private-input omission."""

import asyncio
import json
from contextvars import ContextVar
from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import pytest
from psycopg.errors import LockNotAvailable
from sqlalchemy.exc import DBAPIError

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_product_job_worker import BffProductJobWorker
from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from tools.verification.capacity_worker_observation import (
    observe_product_renewals,
    observe_workers,
)


def test_context_result_and_original_executor_are_preserved() -> None:
    context = ContextVar("worker_observation_test", default="missing")
    output: list[tuple[list[dict[str, object]], int]] = []
    original = getattr(common, "run_in_threadpool")

    def operation(value: str) -> tuple[str, str]:
        return context.get(), value

    async def run() -> None:
        context.set("synthetic-context")
        with observe_workers(lambda rows, dropped: output.append((rows, dropped))):
            result = await common.await_worker(partial(operation, "PRIVATE-INPUT"))
            assert result == ("synthetic-context", "PRIVATE-INPUT")

    asyncio.run(run())
    assert getattr(common, "run_in_threadpool") is original
    rows, dropped = output[0]
    assert len(rows) == 1 and dropped == 0
    assert rows[0]["outcome"] == "returned"
    assert "PRIVATE-INPUT" not in json.dumps(rows)
    assert "synthetic-context" not in json.dumps(rows)
    assert set(rows[0]) == {
        "operation",
        "request",
        "submitted",
        "started",
        "ended",
        "scheduling_seconds",
        "execution_seconds",
        "outcome",
    }
    assert 0 <= float(str(rows[0]["submitted"])) <= float(str(rows[0]["started"]))
    assert float(str(rows[0]["ended"])) >= float(str(rows[0]["started"]))


def test_exception_and_bounded_overflow_are_preserved() -> None:
    output: list[tuple[list[dict[str, object]], int]] = []
    failure = ValueError("PRIVATE-ERROR")

    def operation() -> None:
        raise failure

    async def run() -> None:
        with observe_workers(
            lambda rows, dropped: output.append((rows, dropped)), limit=1
        ):
            for _ in range(2):
                with pytest.raises(ValueError) as error:
                    await common.await_worker(operation)
                assert error.value is failure

    asyncio.run(run())
    rows, dropped = output[0]
    assert len(rows) == 1 and dropped == 1
    assert rows[0]["outcome"] == "raised"
    assert "PRIVATE-ERROR" not in json.dumps(rows)


@pytest.mark.parametrize("limit", [0, -1, 8193, True])
def test_invalid_bound_never_changes_executor(limit: int) -> None:
    original = getattr(common, "run_in_threadpool")
    with pytest.raises(ValueError, match="limit"):
        with observe_workers(lambda *_args: None, limit=limit):
            pytest.fail("Invalid observer must not start.")
    assert getattr(common, "run_in_threadpool") is original


@pytest.mark.parametrize(
    "case", ["renewed", "refused", "unavailable", "cancelled", "lock_timeout"]
)
def test_renewal_observation_preserves_result_failure_and_identity(case: str) -> None:
    if TYPE_CHECKING:
        from test_product_job_start import prepared
    else:
        from tests.unit.test_product_job_start import prepared

    claim, _plan = prepared()
    worker = object.__new__(BffProductJobWorker)
    rows: list[dict[str, object]] = []
    failure = (
        asyncio.CancelledError("PRIVATE-ERROR")
        if case == "cancelled"
        else PersistenceUnavailableError()
    )
    failing = case in {"unavailable", "cancelled", "lock_timeout"}
    if case == "lock_timeout":
        failure.__cause__ = DBAPIError(
            "PRIVATE-SQL",
            {"private": "PRIVATE-PARAMETER"},
            LockNotAvailable("PRIVATE-ERROR"),
            False,
        )
    original = Mock(
        return_value=claim.lease if case == "renewed" else None,
        side_effect=failure if failing else None,
    )

    def record(event: str, **fields: object) -> None:
        rows.append(dict(event=event, **fields))

    unpatched = BffProductJobWorker._renew
    with patch.object(BffProductJobWorker, "_renew", original):
        with observe_product_renewals(record):
            if failing:
                with pytest.raises(type(failure)) as caught:
                    worker._renew(claim)
                assert caught.value is failure
            else:
                result = worker._renew(claim)
                assert result is (claim.lease if case == "renewed" else None)
        assert BffProductJobWorker._renew is original
    assert BffProductJobWorker._renew is unpatched
    original.assert_called_once_with(worker, claim)
    assert [row["event"] for row in rows] == [
        "product_renewal_begin",
        "product_renewal_end",
    ]
    assert all(row["request_id"] == str(claim.lease.request_id) for row in rows)
    assert all(row["fence"] == claim.lease.fence for row in rows)
    assert rows[1]["outcome"] == ("raised" if failing else case)
    assert float(str(rows[1]["elapsed"])) >= 0
    if failing:
        assert rows[1]["category"] == type(failure).__name__
        assert rows[1]["database_failure"] == (
            "lock_unavailable" if case == "lock_timeout" else "unclassified"
        )
        assert "expires_at" not in rows[1]
    else:
        assert rows[1]["expires_at"] == (
            claim.lease.expires_at.isoformat() if case == "renewed" else None
        )
    text = json.dumps(rows)
    assert all(
        value not in text
        for value in ("PRIVATE-ERROR", "PRIVATE-SQL", "PRIVATE-PARAMETER")
    )
    assert claim.authorization.credential_digest.hex() not in text
    assert str(claim.authorization.session) not in text
