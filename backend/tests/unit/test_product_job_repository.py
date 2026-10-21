"""Task queries are owned metadata; acceptance never implies a provider call."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from game_market_intel.product_job_commands import (
    StoredProductCommand,
    TranslationJobCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.product_jobs import (
    ProductJobAccepted,
    ProductJobRejected,
    PublicProductJob,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.persistence_errors import (
    PersistenceConflictError,
    PersistenceUnavailableError,
    PersistenceValidationError,
)
from game_market_intel.storage.postgresql import product_job_repository as module
from game_market_intel.storage.postgresql.product_queue_catalog import CONTRACT

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_product_jobs import NOW, OWNER, REQUEST, snapshot
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_product_jobs import NOW, OWNER, REQUEST, snapshot


type Fixture = tuple[module.PostgresqlProductJobRepository, MagicMock, MagicMock]


@pytest.fixture
def repository(monkeypatch: pytest.MonkeyPatch) -> Fixture:
    session = MagicMock(spec=Session)
    active = MagicMock()
    monkeypatch.setattr(module, "admit_product_transaction", lambda _s: CONTRACT)
    monkeypatch.setattr(module, "require_transaction_authorization", MagicMock())
    return (
        module.PostgresqlProductJobRepository(session, OWNER, active),
        session,
        active,
    )


def translation() -> tuple[
    ProductExecutionContext, StoredProductCommand, ProductJobQuote
]:
    context = ProductExecutionContext(OWNER, REQUEST, "b" * 64)
    stored = StoredProductCommand(
        command=TranslationJobCommand(
            report_id="report-123456abcdef", original_sha256="a" * 64, language="zh-CN"
        )
    )
    quote = ProductJobQuote(
        owner_user_id=OWNER,
        request_id=REQUEST,
        request_sha256=context.request_sha256,
        quoted_at=NOW,
        kind="translation",
        stages=compile(policy(), translate=True).stages[-1:],
        execution_seconds=1800,
    )
    return context, stored, quote


@pytest.mark.parametrize("method", ["read", "cancel", "reauthorize"])
def test_owner_command_returns_only_exact_status_without_committing(
    repository: Fixture,
    method: str,
) -> None:
    repo, session, active = repository
    raw = snapshot(state="recovering", cancellation_requested_at=NOW).public_status()
    session.scalar.return_value = raw
    job = getattr(repo, method)(REQUEST)
    assert isinstance(job, PublicProductJob)
    assert job.state == "recovering" and not job.terminal
    assert job.model_dump(mode="json") == raw
    assert session.scalar.call_args.args[1] == {"owner": OWNER, "request": REQUEST}
    active.assert_called_once_with()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()
    assert str(OWNER) not in repr(repo)


@pytest.mark.parametrize("method", ["read", "cancel", "reauthorize"])
def test_foreign_or_absent_task_has_no_status(repository: Fixture, method: str) -> None:
    repo, session, _ = repository
    session.scalar.return_value = None
    assert getattr(repo, method)(REQUEST) is None


@pytest.mark.parametrize(
    "change",
    [
        {"request_id": str(UUID(int=99))},
        {"credential_digest": "private-value"},
        {"state": "stopped"},
        {"state": "completed", "closed_at": NOW.isoformat()},
        {"state": "queued", "closed_at": NOW.isoformat()},
        {"execution_started_at": NOW.isoformat()},
        {"phase": "extraction"},
        {"revision": True},
    ],
)
def test_invalid_or_private_database_status_is_not_published(
    repository: Fixture,
    change: dict[str, object],
) -> None:
    repo, session, _ = repository
    session.scalar.return_value = snapshot().public_status() | change
    with pytest.raises((PersistenceValidationError, PersistenceConflictError)) as error:
        repo.read(REQUEST)
    assert "private-value" not in str(error.value)
    assert session.begin_nested.return_value.__exit__.call_args.args[0] is not None


def test_polling_keeps_descending_owned_cursor_and_rejects_duplicates(
    repository: Fixture,
) -> None:
    repo, session, _ = repository
    newest = snapshot().public_status()
    older = snapshot(
        request_id=UUID(int=3), accepted_at=NOW - timedelta(minutes=1)
    ).public_status()
    session.scalar.return_value = [newest, older]
    before = (NOW + timedelta(seconds=1), UUID(int=10))
    jobs = repo.list(limit=2, before=before)
    assert tuple(job.request_id for job in jobs) == (REQUEST, UUID(int=3))
    assert session.scalar.call_args.args[1] == {
        "owner": OWNER,
        "limit": 2,
        "before": before[0],
        "request": before[1],
    }
    invalid_pages: tuple[object, ...] = (
        [older, newest],
        [newest, newest],
        [newest] * 3,
        {},
    )
    for invalid in invalid_pages:
        session.scalar.return_value = invalid
        with pytest.raises(PersistenceValidationError):
            repo.list(limit=2)
    session.scalar.return_value = [newest]
    with pytest.raises(PersistenceValidationError):
        repo.list(before=(NOW, REQUEST))


@pytest.mark.parametrize("limit", [True, 0, 51])
def test_list_rejects_unbounded_or_boolean_page_size_before_sql(
    repository: Fixture, limit: int
) -> None:
    repo, session, _ = repository
    with pytest.raises(PersistenceValidationError):
        repo.list(limit=limit)
    session.scalar.assert_not_called()


@pytest.mark.parametrize("guard", ["catalog", "active"])
def test_incompatible_or_closed_transaction_cannot_query_jobs(
    repository: Fixture,
    monkeypatch: pytest.MonkeyPatch,
    guard: str,
) -> None:
    repo, session, active = repository
    if guard == "catalog":
        monkeypatch.setattr(module, "admit_product_transaction", lambda _s: "old")
    else:
        active.side_effect = PersistenceValidationError()
    with pytest.raises(PersistenceValidationError):
        repo.read(REQUEST)
    session.scalar.assert_not_called()


def test_connection_failure_never_discloses_parameters(repository: Fixture) -> None:
    repo, session, _ = repository
    session.scalar.side_effect = OperationalError(
        "SELECT", {"secret": "private-value"}, RuntimeError("private-value")
    )
    with pytest.raises(PersistenceUnavailableError) as error:
        repo.read(REQUEST)
    assert "private-value" not in str(error.value)


@pytest.mark.parametrize("reason", ["queue_full", "daily_risk", "closed", "owner_busy"])
def test_refused_requests_cannot_be_presented_as_accepted(
    repository: Fixture, reason: str
) -> None:
    repo, session, _ = repository
    context, stored, quote = translation()
    session.scalar.return_value = {"accepted": False, "reason": reason}
    result = repo.admit(context, stored, quote)
    assert isinstance(result, ProductJobRejected) and result.reason == reason
    assert not result.accepted
    session.commit.assert_not_called()
    params = session.scalar.call_args.args[1]
    assert params["command"] == stored.encoded()
    assert params["owner"] == context.owner_user_id
    assert params["request"] == context.attempt_id


def test_replay_preserves_terminal_state_and_does_not_reissue_input(
    repository: Fixture,
) -> None:
    repo, session, _ = repository
    context, stored, quote = translation()
    raw = snapshot(
        kind="translation",
        state="partial",
        execution_started_at=NOW,
        execution_deadline=NOW + timedelta(seconds=2580),
        closed_at=NOW + timedelta(seconds=3),
        report_id="report-123456abcdef",
    ).public_status()
    session.scalar.return_value = {"accepted": True, "replayed": True, "job": raw}
    result = repo.admit(context, stored, quote)
    assert isinstance(result, ProductJobAccepted)
    assert result.replayed and result.job.state == "partial"
    assert result.job.model_dump(mode="json") == raw
    session.scalar.return_value = {"accepted": True, "replayed": False, "job": raw}
    with pytest.raises(PersistenceConflictError):
        repo.admit(context, stored, quote)


@pytest.mark.parametrize(
    "raw",
    [
        {"accepted": 1},
        {"accepted": False, "reason": "unknown"},
        {"accepted": False, "reason": "queue_full", "job": {}},
        None,
    ],
)
def test_malformed_admission_does_not_become_a_success_response(
    repository: Fixture, raw: object
) -> None:
    repo, session, _ = repository
    session.scalar.return_value = raw
    with pytest.raises(PersistenceValidationError):
        repo.admit(*translation())


def test_admission_rejects_a_foreign_binding_before_sql(repository: Fixture) -> None:
    _, session, _ = repository
    repo = module.PostgresqlProductJobRepository(session, UUID(int=999), lambda: None)
    with pytest.raises(PersistenceValidationError):
        repo.admit(*translation())
    session.scalar.assert_not_called()


@pytest.mark.parametrize(
    "outcome",
    [
        "available",
        "queue_full",
        "closed",
        "owner_busy",
        "replay",
        "new",
        "foreign",
        "malformed",
    ],
)
def test_preflight_never_creates_an_acceptance_or_publishes_unbound_status(
    repository: Fixture, outcome: str
) -> None:
    repo, session, _ = repository
    context, _, _ = translation()
    if outcome == "available":
        raw = None
    elif outcome in {"queue_full", "closed", "owner_busy"}:
        raw = {"accepted": False, "reason": outcome}
    elif outcome == "malformed":
        raw = {"accepted": False, "reason": "unknown"}
    else:
        job = snapshot().public_status()
        if outcome == "foreign":
            job["request_id"] = str(UUID(int=987))
        raw = {"accepted": True, "replayed": outcome != "new", "job": job}
    session.scalar.return_value = raw
    if outcome in {"new", "foreign", "malformed"}:
        with pytest.raises((PersistenceValidationError, PersistenceConflictError)):
            repo.preflight(context)
    else:
        result = repo.preflight(context)
        if outcome == "available":
            assert result is None
        elif outcome == "replay":
            assert isinstance(result, ProductJobAccepted) and result.replayed
        else:
            assert isinstance(result, ProductJobRejected) and not result.accepted
            assert result.reason == outcome
    assert session.scalar.call_args.args[1] == {
        "owner": context.owner_user_id,
        "request": context.attempt_id,
        "hash": context.request_sha256,
    }
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


@pytest.mark.parametrize("guard", ["owner", "catalog", "authorization"])
def test_preflight_keeps_owner_catalog_and_fresh_authorization_guards(
    repository: Fixture, monkeypatch: pytest.MonkeyPatch, guard: str
) -> None:
    repo, session, _ = repository
    if guard == "owner":
        repo = module.PostgresqlProductJobRepository(
            session, UUID(int=999), lambda: None
        )
    elif guard == "catalog":
        monkeypatch.setattr(module, "admit_product_transaction", lambda _s: "old")
    else:
        monkeypatch.setattr(
            module,
            "require_transaction_authorization",
            MagicMock(side_effect=PersistenceValidationError()),
        )
    with pytest.raises(PersistenceValidationError):
        repo.preflight(translation()[0])
    session.scalar.assert_not_called()
