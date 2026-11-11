"""Committed lookup capabilities and strict fee readback without old credentials."""

from __future__ import annotations

from datetime import datetime, timedelta
from time import monotonic
from types import TracebackType
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.source_scheduling import SourceWork
from game_market_intel.storage.persistence_errors import (
    PersistenceError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import official_web_wait_store as module
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_wait_fee_store import (
    PostgresqlOfficialWebWaitFeeStore,
)

if TYPE_CHECKING:
    from test_official_web_wait_completion import Store
else:
    from tests.unit.test_official_web_wait_completion import Store


def fixture(
    monkeypatch: pytest.MonkeyPatch, values: list[object]
) -> tuple[
    Store,
    module.PostgresqlOfficialWebWaitStore,
    Mock,
    MagicMock,
    MagicMock,
    Mock,
    list[bool],
]:
    sample = Store()
    connection = MagicMock(spec=Connection)
    connection.scalar.side_effect = values
    transaction = MagicMock()
    transaction.__enter__.return_value = connection
    engine = Mock(spec=Engine)
    engine.begin.return_value = transaction
    catalog = Mock()
    monkeypatch.setattr(module, "admit_supported_web_wait_catalog", catalog)
    committed: list[bool] = []

    def finish(
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        committed.append(kind is None)
        return False

    transaction.__exit__.side_effect = finish
    store = module.PostgresqlOfficialWebWaitStore(
        cast(Engine, engine), clock=lambda: sample.now
    )
    return sample, store, engine, connection, transaction, catalog, committed


def test_claim_returns_only_after_acknowledged_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample, store, engine, connection, _, catalog, committed = fixture(monkeypatch, [])
    connection.scalar.side_effect = [canonical(sample.claim), sample.now]

    def after_commit() -> datetime:
        assert committed == [True]
        return sample.now

    store._clock = after_commit
    assert store.claim(sample.claim.lookup.worker_id) == sample.claim
    engine.begin.assert_called_once()
    catalog.assert_called_once_with(connection)
    assert all(
        "app.password" not in str(call) and "app.product_job" not in str(call)
        for call in connection.execute.call_args_list
    )


@pytest.mark.parametrize(
    "fault", ["commit", "foreign", "expired", "catalog", "malformed"]
)
def test_invalid_or_uncertain_claim_never_yields_authority(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    sample, store, engine, connection, transaction, catalog, committed = fixture(
        monkeypatch, []
    )
    connection.scalar.side_effect = [canonical(sample.claim), sample.now]
    worker = sample.claim.lookup.worker_id
    if fault == "commit":
        transaction.__exit__.side_effect = SQLAlchemyError("PRIVATE-DETAIL")
    elif fault == "foreign":
        worker = UUID(int=882)
    elif fault == "expired":
        store._clock = lambda: sample.now + timedelta(seconds=121)
    elif fault == "catalog":
        catalog.side_effect = ValueError("PRIVATE-DETAIL")
    else:
        connection.scalar.side_effect = [b"{}", sample.now]
    with pytest.raises((PersistenceError, ValueError)) as caught:
        store.claim(worker)
    assert "PRIVATE-DETAIL" not in str(caught.value)
    engine.begin.assert_called_once()
    if fault in {"foreign", "catalog", "malformed"}:
        assert committed == [False]
    if fault == "expired":
        assert committed == [True]


@pytest.mark.parametrize("value", [True, None, -1, 101, "0"])
def test_invalid_recovery_count_rolls_back(
    monkeypatch: pytest.MonkeyPatch, value: object
) -> None:
    _, store, _, _, _, _, committed = fixture(monkeypatch, [value])
    with pytest.raises(PersistenceValidationError):
        store.reconcile()
    assert committed == [False]


def test_recovery_wakes_product_only_after_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, store, _, _, transaction, _, committed = fixture(monkeypatch, [2, 2])
    notifications: list[bool] = []

    def changed() -> None:
        assert committed == [True]
        notifications.append(True)

    store._changed = changed
    assert store.reconcile() == 2 and notifications == [True]
    transaction.__exit__.side_effect = SQLAlchemyError("lost acknowledgement")
    with pytest.raises(PersistenceError):
        store.reconcile()
    assert notifications == [True]


def test_unconfirmed_source_dispatch_does_not_return_permit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample, store, engine, _, transaction, _, _ = fixture(
        monkeypatch, [{"outcome": "authorized"}]
    )
    claim = sample.claim
    work = SourceWork(
        owner=claim.wait.owner_user_id,
        request=claim.lookup.lookup_id,
        operation=claim.lookup.lookup_id,
        provider="tavily",
        purpose="report",
        step="official-web-logs",
        service_seconds=10,
        deadline=monotonic() + 10,
    )
    transaction.__exit__.side_effect = SQLAlchemyError("lost source acknowledgement")
    with pytest.raises(PersistenceError):
        store.source_command(claim, work, "dispatch")
    engine.begin.assert_called_once()


def test_acknowledgement_preserves_wait_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    sample, store, _, connection, _, _, committed = fixture(monkeypatch, [])
    claim = sample.claim
    data = claim.wait.model_dump()
    data["lookups"][-1].update(finished_at=sample.now, outcome="missing")
    from game_market_intel.research_reports.official_web_accounting_wait import (
        OfficialWebAccountingWait,
    )

    result = OfficialWebAccountingWait.model_validate(data)
    connection.scalar.side_effect = [canonical(result)]
    assert store.finish(claim, "missing") == result
    assert committed == [True]


def budget_row(sample: Store) -> dict[str, Any]:
    return dict(
        journal=canonical(sample.journal),
        attempt=sample.attempt.model_dump(mode="json"),
        revision=sample.revision,
        pending_money=False,
    )


def test_fee_read_and_post_keep_actual_unknown_and_owner_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample, store, _, connection, _, _, committed = fixture(monkeypatch, [])
    row = budget_row(sample)
    connection.execute.return_value.mappings.return_value.one_or_none.return_value = row
    fees = PostgresqlOfficialWebWaitFeeStore(store)
    before = fees.read(sample.claim, sample.operation)
    journal = sample.journal.verify_credits(sample.verification.evidence, sample.now)
    connection.scalar.side_effect = [canonical(journal)]
    after = fees.post(
        sample.claim, before.state, journal, action="credits", now=sample.now
    )
    assert committed == [True, True]
    assert after.journal.actual_usd_nano is None and not after.attempt.successful_report
    assert after.product_revision == sample.revision + 1
    query, parameters = connection.scalar.call_args.args
    assert "complete_official_web_wait_credits" in str(query)
    assert parameters["o"] == sample.claim.wait.owner_user_id
    assert parameters["l"] == sample.claim.lookup.lookup_id
    assert parameters["w"] == sample.claim.lookup.worker_id
    assert all(
        "app.password" not in str(call) and "app.product_job" not in str(call)
        for call in connection.execute.call_args_list
    )


@pytest.mark.parametrize(
    "fault",
    [
        "pending_missing",
        "pending_null",
        "pending_number",
        "revision_missing",
        "revision_boolean",
        "attempt_missing",
        "journal_noncanonical",
        "row_missing",
    ],
)
def test_missing_fee_fields_are_not_silent_zero(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    sample, store, _, connection, _, _, committed = fixture(monkeypatch, [])
    row = budget_row(sample)
    if fault == "pending_missing":
        del row["pending_money"]
    elif fault == "pending_null":
        row["pending_money"] = None
    elif fault == "pending_number":
        row["pending_money"] = 0
    elif fault == "revision_missing":
        del row["revision"]
    elif fault == "revision_boolean":
        row["revision"] = True
    elif fault == "attempt_missing":
        del row["attempt"]
    elif fault == "journal_noncanonical":
        row["journal"] += b" "
    connection.execute.return_value.mappings.return_value.one_or_none.return_value = (
        None if fault == "row_missing" else row
    )
    error_type = (
        ResearchCostUnavailable if fault == "journal_noncanonical" else PersistenceError
    )
    with pytest.raises(error_type):
        PostgresqlOfficialWebWaitFeeStore(store).read(sample.claim, sample.operation)
    assert committed == [False]
