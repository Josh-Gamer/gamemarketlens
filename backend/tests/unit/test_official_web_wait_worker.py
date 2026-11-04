"""A database response, failed commit or stale lease never implies dispatch rights."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from time import monotonic
from types import TracebackType
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.source_scheduling import SourceWork
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql.official_web_wait_worker import (
    PostgresqlOfficialWebWaitStore,
)

if TYPE_CHECKING:
    from test_official_web_wait_claim import WORKER, claim_data
else:
    from tests.unit.test_official_web_wait_claim import WORKER, claim_data


def original() -> WebAccountingClaim:
    return WebAccountingClaim.model_validate(claim_data())


def store(
    values: list[object],
) -> tuple[
    PostgresqlOfficialWebWaitStore, Mock, MagicMock, MagicMock, Mock, list[bool]
]:
    connection = MagicMock(spec=Connection)
    connection.scalar.side_effect = values
    transaction = MagicMock()
    transaction.__enter__.return_value = connection
    engine = Mock(spec=Engine)
    engine.begin.return_value = transaction
    catalog = Mock()
    committed: list[bool] = []

    def finish(
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        committed.append(kind is None)
        return False

    transaction.__exit__.side_effect = finish
    value = PostgresqlOfficialWebWaitStore(
        cast(Engine, engine),
        admit_catalog=catalog,
        clock=lambda: original().lookup.claimed_at,
    )
    return value, engine, connection, transaction, catalog, committed


def ended(claim: WebAccountingClaim, outcome: str = "missing") -> bytes:
    value = claim.wait.model_dump()
    value["lookups"][-1].update(
        finished_at=claim.lookup.claimed_at + timedelta(seconds=1), outcome=outcome
    )
    return OfficialWebAccountingWait.model_validate(value).model_dump_json().encode()


def test_claim_returns_only_after_committing_and_rechecking_the_finite_lease() -> None:
    claim = original()
    service, engine, connection, _, catalog, commits = store(
        [claim.model_dump_json().encode(), claim.lookup.claimed_at]
    )

    def clock() -> datetime:
        assert commits == [True]
        return claim.lookup.claimed_at

    service._clock = clock
    assert service.claim(WORKER) == claim
    engine.begin.assert_called_once()
    catalog.assert_called_once_with(connection)
    assert connection.scalar.call_args_list[0].args[1] == {"worker": WORKER}
    assert repr(service) == "PostgresqlOfficialWebWaitStore()"


@pytest.mark.parametrize("operation", ["claim", "check", "finish", "reconcile", "next"])
def test_lost_commit_never_retries_or_returns_a_success(operation: str) -> None:
    claim = original()
    responses: dict[str, list[object]] = {
        "claim": [claim.model_dump_json().encode(), claim.lookup.claimed_at],
        "check": [True],
        "finish": [ended(claim)],
        "reconcile": [1],
        "next": [claim.lookup.claimed_at],
    }
    service, engine, _, transaction, _, _ = store(responses[operation])
    transaction.__exit__.side_effect = SQLAlchemyError("SECRET-COMMIT-DETAIL")
    notify = Mock()
    service._on_change = notify
    with pytest.raises(PersistenceError) as caught:
        if operation == "claim":
            service.claim(WORKER)
        elif operation == "check":
            service.check(claim)
        elif operation == "finish":
            service.finish(claim, "missing")
        elif operation == "reconcile":
            service.reconcile()
        else:
            service.next_lookup_at()
    assert "SECRET" not in str(caught.value)
    assert caught.value.__cause__ is None
    engine.begin.assert_called_once()
    notify.assert_not_called()


def test_claim_expiring_during_commit_cannot_start_a_lookup() -> None:
    claim = original()
    service, _, _, _, _, commits = store(
        [claim.model_dump_json().encode(), claim.lookup.claimed_at]
    )
    service._clock = lambda: claim.lookup.lease_expires_at
    with pytest.raises(ValueError):
        service.claim(WORKER)
    assert commits == [True]


def test_foreign_worker_receipt_rolls_back() -> None:
    claim = original()
    service, _, _, _, _, commits = store(
        [claim.model_dump_json().encode(), claim.lookup.claimed_at]
    )
    with pytest.raises(PersistenceValidationError):
        service.claim(UUID(int=999))
    assert commits == [False]


def test_zero_worker_rejected_before_any_transaction() -> None:
    service, engine, _, _, _, _ = store([])
    with pytest.raises(PersistenceValidationError):
        service.claim(UUID(int=0))
    engine.begin.assert_not_called()


@pytest.mark.parametrize(
    "raw",
    [b"{}", b"", "{}", b"x" * 600_001],
    ids=["wrong-shape", "empty", "wrong-type", "oversized"],
)
def test_invalid_or_oversized_claim_receipt_rolls_back(raw: object) -> None:
    service, _, _, _, _, commits = store([raw])
    with pytest.raises(PersistenceValidationError):
        service.claim(WORKER)
    assert commits == [False]


def test_empty_claim_does_not_invent_a_read_or_worker() -> None:
    service, _, connection, _, _, commits = store([None])
    assert service.claim(WORKER) is None
    assert commits == [True]
    connection.scalar.assert_called_once()


def test_catalog_mismatch_stops_before_any_claim_sql() -> None:
    service, _, connection, _, catalog, commits = store([])
    catalog.side_effect = ValueError("WRONG-CATALOG")
    with pytest.raises(PersistenceValidationError):
        service.claim(WORKER)
    connection.scalar.assert_not_called()
    assert commits == [False]


@pytest.mark.parametrize("value", [None, False, 1, "true"])
def test_dispatch_check_needs_an_explicit_true(value: object) -> None:
    service, _, _, _, _, commits = store([value])
    with pytest.raises(PersistenceValidationError):
        service.check(original())
    assert commits == [False]


def test_acknowledgement_preserves_the_exact_wait_and_lookup() -> None:
    claim = original()
    service, _, connection, _, _, commits = store([ended(claim)])
    result = service.finish(claim, "missing")
    assert result.lookups[-1].outcome == "missing"
    assert result.context == claim.wait.context
    assert commits == [True]
    params = connection.scalar.call_args.args[1]
    assert params["lookup"] == claim.lookup.lookup_id
    assert params["worker"] == WORKER
    assert params["owner"] == claim.wait.owner_user_id
    assert not any(
        "password" in str(call) or "product_job_worker" in str(call)
        for call in connection.execute.call_args_list
    )


def test_acknowledgement_cannot_change_missing_to_unavailable() -> None:
    service, _, _, _, _, commits = store([ended(original(), "unavailable")])
    with pytest.raises(PersistenceValidationError):
        service.finish(original(), "missing")
    assert commits == [False]


@pytest.mark.parametrize("value", [-1, 101, True, None, "0"])
def test_recovery_missing_or_invalid_count_is_never_zero(value: object) -> None:
    service, _, _, _, _, commits = store([value])
    with pytest.raises(PersistenceValidationError):
        service.reconcile()
    assert commits == [False]


def test_recovery_notifies_only_after_acknowledged_changes() -> None:
    service, _, _, _, _, commits = store([1])
    calls = []

    def notify() -> None:
        assert commits == [True]
        calls.append(True)

    service._on_change = notify
    assert service.reconcile() == 1
    assert calls == [True]


@pytest.mark.parametrize(
    "value", [False, "now", original().lookup.claimed_at.replace(tzinfo=None)]
)
def test_next_lookup_rejects_unknown_or_naive_time(value: object) -> None:
    service, _, _, _, _, commits = store([value])
    with pytest.raises(PersistenceValidationError):
        service.next_lookup_at()
    assert commits == [False], "Invalid next-lookup time must roll back."


def work() -> SourceWork:
    claim = original()
    return SourceWork(
        owner=claim.wait.owner_user_id,
        request=claim.lookup.lookup_id,
        operation=claim.lookup.lookup_id,
        provider="tavily",
        purpose="report",
        step="official-web-logs",
        deadline=monotonic() + 100,
        service_seconds=10.0,
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("owner", UUID(int=988)),
        ("request", UUID(int=987)),
        ("operation", UUID(int=986)),
        ("provider", "steam"),
        ("purpose", "search"),
        ("step", "official-web-search"),
        ("service_seconds", 30.0),
        ("deadline", -1.0),
    ],
)
def test_source_command_cannot_expand_its_lookup_scope(
    field: str, value: object
) -> None:
    service, engine, _, _, _, _ = store([])
    # Deliberately malformed imported values must reach runtime validation.
    values: dict[str, Any] = {field: value}
    with pytest.raises((PersistenceValidationError, ValueError)):
        service.source_command(original(), replace(work(), **values), "enter")
    engine.begin.assert_not_called()


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        {},
        {"outcome": "running"},
        {"outcome": "authorized", "remaining_ms": 1},
    ],
)
def test_dispatch_requires_exact_committed_authorization(value: object) -> None:
    service, _, _, _, _, commits = store([value])
    with pytest.raises(PersistenceValidationError):
        service.source_command(original(), work(), "dispatch")
    assert commits == [False]


def test_lookup_source_uses_fixed_sql_and_lost_commit_cannot_dispatch() -> None:
    service, engine, connection, transaction, _, _ = store([{"outcome": "authorized"}])
    transaction.__exit__.side_effect = SQLAlchemyError("SECRET-SOURCE-COMMIT")
    with pytest.raises(PersistenceError) as caught:
        service.source_command(original(), work(), "dispatch")
    assert "SECRET" not in str(caught.value)
    engine.begin.assert_called_once()
    args = connection.scalar.call_args
    assert (
        str(args.args[0]) == "SELECT gmi.official_web_wait_source_command("
        ":owner,:lookup,:worker,:action,:remaining)"
    )
    assert set(args.args[1]) == {"owner", "lookup", "worker", "action", "remaining"}
    assert not any(
        "product_job_worker" in str(call) or "password" in str(call)
        for call in connection.execute.call_args_list
    )


def test_expired_lookup_can_clean_its_source_but_cannot_dispatch() -> None:
    claim = original()
    service, engine, _, _, _, commits = store([{"outcome": "closed"}])
    service._clock = lambda: claim.lookup.lease_expires_at
    with pytest.raises(ValueError):
        service.source_command(claim, work(), "dispatch")
    engine.begin.assert_not_called()
    assert service.source_command(claim, work(), "cancel").outcome == "closed"
    assert commits == [True]
