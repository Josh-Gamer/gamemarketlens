"""Worker storage cannot turn failed commits or stale leases into dispatch rights."""

from __future__ import annotations

from datetime import datetime, timedelta
from types import TracebackType
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.services.product_job_claim import ProductJobClaim
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import product_job_worker as module

if TYPE_CHECKING:
    from test_product_job_claim import WORKER, receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_product_job_claim import WORKER, receipt
    from tests.unit.test_strategy_core import NOW


def store(
    monkeypatch: pytest.MonkeyPatch, values: list[object]
) -> tuple[
    module.PostgresqlProductJobWorkerStore, Mock, MagicMock, MagicMock, Mock, list[bool]
]:
    connection = MagicMock(spec=Connection)
    connection.scalar.side_effect = values
    transaction = MagicMock()
    transaction.__enter__.return_value = connection
    engine = Mock(spec=Engine)
    engine.begin.return_value = transaction
    catalog = Mock()
    monkeypatch.setattr(module, "admit_product_job_catalog", catalog)
    committed: list[bool] = []

    def finish(
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        committed.append(kind is None)
        return False

    transaction.__exit__.side_effect = finish

    def clock() -> datetime:
        assert committed == [True]
        return NOW

    return (
        module.PostgresqlProductJobWorkerStore(cast(Engine, engine), clock=clock),
        engine,
        connection,
        transaction,
        catalog,
        committed,
    )


def test_claim_commits_before_exposing_bound_execution_input(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, engine, connection, _, catalog, committed = store(
        monkeypatch, [receipt(), NOW]
    )
    claim = service.claim(WORKER)
    assert isinstance(claim, ProductJobClaim) and claim.lease.worker_id == WORKER
    assert committed == [True]
    catalog.assert_called_once_with(connection)
    engine.begin.assert_called_once()
    assert connection.scalar.call_args_list[0].args[1] == {"worker": WORKER}
    assert "private" not in repr(service).lower()


@pytest.mark.parametrize("operation", ["claim", "renew", "reconcile", "reject"])
def test_unknown_commit_yields_no_authority_or_automatic_retry(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    response = (
        receipt()
        if operation == "claim"
        else claim.lease.model_dump(mode="json")
        if operation == "renew"
        else None
        if operation == "reject"
        else 0
    )
    service, engine, _, transaction, _, _ = store(monkeypatch, [response, NOW])
    transaction.__exit__.side_effect = SQLAlchemyError("PRIVATE-COMMIT-DETAIL")
    with pytest.raises(PersistenceError) as caught:
        if operation == "claim":
            service.claim(WORKER)
        elif operation == "renew":
            service.renew(claim)
        elif operation == "reject":
            service.reject_unstarted(claim, "plan_changed")
        else:
            service.reconcile()
    assert "PRIVATE-COMMIT-DETAIL" not in str(caught.value)
    assert caught.value.__cause__ is None
    engine.begin.assert_called_once()


@pytest.mark.parametrize("change", [{"worker_id": str(UUID(int=88))}, {"extra": "x"}])
def test_invalid_private_receipt_rolls_back_before_return(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, object]
) -> None:
    service, _, _, _, _, committed = store(monkeypatch, [receipt() | change, NOW])
    with pytest.raises(PersistenceValidationError):
        service.claim(WORKER)
    assert committed == [False]


def test_empty_queue_commits_bounded_maintenance_without_creating_authority(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, connection, _, _, committed = store(monkeypatch, [None])
    assert service.claim(WORKER) is None
    assert committed == [True]
    connection.scalar.assert_called_once()


def test_lease_expired_during_commit_is_not_a_dispatch_permit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, _, _, _, committed = store(monkeypatch, [receipt(), NOW])
    service._clock = lambda: NOW + timedelta(seconds=30)
    with pytest.raises(ValueError, match="claim is unavailable"):
        service.claim(WORKER)
    assert committed == [True]


def test_null_renewal_preserves_uncertainty_instead_of_claiming_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, connection, _, _, committed = store(monkeypatch, [None])
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    assert service.renew(claim) is None
    assert committed == [True]
    assert connection.scalar.call_args.args[1] == {
        "owner": claim.lease.owner_user_id,
        "request": claim.lease.request_id,
        "worker": WORKER,
        "fence": claim.lease.fence,
    }


def test_renewal_cannot_change_fence(monkeypatch: pytest.MonkeyPatch) -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    value = claim.lease.model_dump(mode="json") | {"fence": 2}
    service, _, _, _, _, committed = store(monkeypatch, [value, NOW])
    with pytest.raises(PersistenceValidationError):
        service.renew(claim)
    assert committed == [False]


@pytest.mark.parametrize("value", [-1, 101, True, None, "0"])
def test_recovery_count_is_strict_and_bounded(
    monkeypatch: pytest.MonkeyPatch, value: object
) -> None:
    service, _, _, _, _, committed = store(monkeypatch, [value])
    with pytest.raises(PersistenceValidationError):
        service.reconcile()
    assert committed == [False]


def test_recovery_commits_only_its_bounded_batch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, connection, _, _, committed = store(monkeypatch, [2])
    assert service.reconcile() == 2
    assert committed == [True]
    connection.scalar.assert_called_once()


@pytest.mark.parametrize("count", [0, 2])
def test_committed_orphan_changes_wake_recovery_only_after_commit(
    monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    _, engine, _, _, _, committed = store(monkeypatch, [count])
    notifications: list[bool] = []

    def notify() -> None:
        assert committed == [True]
        notifications.append(True)

    service = module.PostgresqlProductJobWorkerStore(
        cast(Engine, engine), on_change=notify
    )
    assert service.reconcile() == count
    assert notifications == ([True] if count else [])


def test_unknown_orphan_commit_does_not_notify_or_repeat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, engine, _, transaction, _, _ = store(monkeypatch, [2])
    transaction.__exit__.side_effect = SQLAlchemyError("Synthetic lost commit.")
    notify = Mock()
    service = module.PostgresqlProductJobWorkerStore(
        cast(Engine, engine), on_change=notify
    )
    with pytest.raises(PersistenceError):
        service.reconcile()
    notify.assert_not_called()
    engine.begin.assert_called_once()


def test_incompatible_catalog_prevents_all_job_sql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, _, connection, _, catalog, committed = store(monkeypatch, [receipt()])
    catalog.side_effect = ValueError("PRIVATE-CATALOG")
    with pytest.raises(PersistenceValidationError):
        service.claim(WORKER)
    connection.scalar.assert_not_called()
    assert committed == [False]


def rejected_status(**changes: object) -> dict[str, object]:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    return (
        dict(
            request_id=str(claim.context.attempt_id),
            kind="report",
            state="failed",
            phase=None,
            revision=3,
            accepted_at=NOW.isoformat(),
            wait_deadline=(NOW + timedelta(minutes=15)).isoformat(),
            execution_started_at=None,
            execution_deadline=None,
            closed_at=NOW.isoformat(),
            cancellation_requested_at=None,
            report_id=None,
        )
        | changes
    )


@pytest.mark.parametrize("state", ["failed", "expired", "awaiting_auth"])
def test_unused_rejection_commits_exact_status(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    value = rejected_status(
        state=state, closed_at=None if state == "awaiting_auth" else NOW.isoformat()
    )
    service, _, connection, _, _, committed = store(monkeypatch, [value])
    result = service.reject_unstarted(claim, "plan_changed")
    assert result is not None and result.state == state
    assert result.execution_started_at is None
    assert committed == [True]
    assert connection.scalar.call_args.args[1] == {
        "owner": claim.context.owner_user_id,
        "request": claim.context.attempt_id,
        "worker": WORKER,
        "fence": claim.lease.fence,
        "reason": "plan_changed",
    }


@pytest.mark.parametrize(
    "change",
    [
        {"request_id": str(UUID(int=999))},
        {"kind": "translation"},
        {"state": "completed"},
        {"state": "recovering", "closed_at": None},
        {
            "execution_started_at": NOW.isoformat(),
            "execution_deadline": (NOW + timedelta(minutes=30)).isoformat(),
        },
        {"report_id": "report-123456abcdef"},
        {"credential_digest": "PRIVATE"},
        {"cancellation_requested_at": NOW.isoformat()},
    ],
)
def test_rejection_cannot_publish_changed_or_started_status(
    monkeypatch: pytest.MonkeyPatch, change: dict[str, object]
) -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    service, _, _, _, _, committed = store(monkeypatch, [rejected_status(**change)])
    with pytest.raises(PersistenceValidationError):
        service.reject_unstarted(claim, "failed")
    assert committed == [False]


def test_unused_rejection_does_not_close_a_stale_or_started_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    claim = ProductJobClaim.decode(receipt(), worker=WORKER, now=NOW)
    service, _, connection, _, _, committed = store(monkeypatch, [None])
    assert service.reject_unstarted(claim, "failed") is None
    assert committed == [True]
    connection.scalar.assert_called_once()


def test_zero_worker_identity_refuses_before_opening_transaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, engine, _, _, _, committed = store(monkeypatch, [])
    with pytest.raises(PersistenceValidationError):
        service.claim(UUID(int=0))
    engine.begin.assert_not_called()
    assert committed == []
