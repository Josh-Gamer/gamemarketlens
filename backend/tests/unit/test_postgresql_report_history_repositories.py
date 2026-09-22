"""Repository query boundaries, canonical corruption and UoW lifetime."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Final, cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.dialects.postgresql.base import PGDialect
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
    validate_active_report,
)
from game_market_intel.storage.persistence_errors import (
    PersistenceNotFoundError,
    PersistenceUnavailableError,
    PersistenceUnitOfWorkStateError,
)
from game_market_intel.storage.postgresql.report_history_repositories import (
    PostgresqlAutomaticReportRepository,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportIntegrityError,
    AutomaticReportOwnerUnavailableError,
)
from tools.verification.postgresql_foundation import _report_fixture, _report_request

_OPERATION: Final = "research_report_igdb_game_profile_run"
_REPORT_ID = "report-0123456789ab"
_NOW = datetime(2026, 9, 10, tzinfo=UTC)


@pytest.mark.parametrize("terminal", ["commit", "rollback", "body_exception"])
def test_report_property_and_saved_reference_share_uow_lifetime(terminal: str) -> None:
    session = MagicMock(spec=Session)
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], MagicMock(return_value=session))
    )
    uow = PostgresqlAuthenticatedPersistenceUnitOfWork(factory, owner_user_id=uuid4())
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = uow.automatic_reports
    with uow:
        repository = uow.automatic_reports
        assert isinstance(repository, PostgresqlAutomaticReportRepository)
        assert repository._session is session
        session.execute.return_value.mappings.return_value = []
        session.execute.return_value.scalar_one.return_value = None
        assert repository.list_active() == ()
        if terminal != "body_exception":
            getattr(uow, terminal)()
            with pytest.raises(PersistenceUnitOfWorkStateError):
                _ = uow.automatic_reports
            with pytest.raises(PersistenceUnitOfWorkStateError):
                repository.list_active()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        _ = uow.automatic_reports
    with pytest.raises(PersistenceUnitOfWorkStateError):
        repository.list_active()
    assert uow._automatic_reports is None
    session.close.assert_called_once()
    assert not hasattr(repository, "session")
    assert not hasattr(repository, "commit")


def test_report_references_clear_on_entry_failure() -> None:
    session = MagicMock(spec=Session)
    session.begin.side_effect = OperationalError(
        "private statement", {"private": "value"}, RuntimeError("private connection")
    )
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], MagicMock(return_value=session))
    )
    uow = PostgresqlAuthenticatedPersistenceUnitOfWork(factory, owner_user_id=uuid4())
    with pytest.raises(PersistenceUnavailableError):
        uow.__enter__()
    assert uow._automatic_reports is None
    session.rollback.assert_called_once()
    session.close.assert_called_once()


@pytest.mark.parametrize("method", ["list_active", "read_active"])
def test_read_is_one_owner_filtered_left_join_with_bounded_candidates(
    method: str,
) -> None:
    owner = uuid4()
    session = MagicMock(spec=Session)
    session.execute.return_value.mappings.return_value = []
    session.execute.return_value.scalar_one.return_value = None
    repository = PostgresqlAutomaticReportRepository(
        session, owner_user_id=owner, assert_active=lambda: None
    )
    if method == "list_active":
        assert repository.list_active() == ()
    else:
        with pytest.raises(PersistenceNotFoundError):
            repository.read_active(_REPORT_ID)
    assert session.execute.call_count == 2
    assert str(session.execute.call_args_list[0].args[0]) == (
        "SELECT to_regprocedure('gmi.password_business_guard(uuid)')"
    )
    dialect = cast(Callable[[], PGDialect], PGDialect)()
    statement = session.execute.call_args.args[0].compile(dialect=dialect)
    sql = str(statement)
    assert "LEFT OUTER JOIN" in sql
    assert "LIMIT" in sql
    assert sql.count("owner_user_id =") >= 3
    assert owner in statement.params.values()
    assert (6 if method == "list_active" else 1) in statement.params.values()
    session.commit.assert_not_called()
    session.rollback.assert_not_called()
    session.close.assert_not_called()


@pytest.mark.parametrize("method", ["publish", "delete"])
def test_both_mutations_lock_owner_before_any_report_access(method: str) -> None:
    owner = uuid4()
    session = MagicMock(spec=Session)
    session.execute.return_value.scalar_one.side_effect = [None, False]
    repository = PostgresqlAutomaticReportRepository(
        session, owner_user_id=owner, assert_active=lambda: None
    )
    with pytest.raises(AutomaticReportOwnerUnavailableError):
        if method == "publish":
            repository.stage_publication(
                prepare_automatic_report_publication(
                    _report_request(_OPERATION, _REPORT_ID)
                ),
                _NOW,
            )
        else:
            repository.stage_user_delete(_REPORT_ID, _NOW)
    assert session.execute.call_count == 2
    assert str(session.execute.call_args_list[0].args[0]) == (
        "SELECT to_regprocedure('gmi.password_business_guard(uuid)')"
    )
    statement, params = session.execute.call_args.args
    assert str(statement) == ("SELECT gmi.lock_automatic_report_owner(:owner_user_id)")
    assert params == {"owner_user_id": owner}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("owner_user_id", uuid4()),
        ("report_id", "report-ffffffffffff"),
        ("report_family", "wikidata_game_profile"),
        ("operation", "research_report_wikidata_game_profile_run"),
        ("saved_at", datetime(2026, 8, 2)),
        ("generated_at", datetime(2026, 8, 2, tzinfo=UTC)),
        ("research_object_id", "game-ffffffffffff"),
        ("research_object_title", "different private title"),
        ("research_object_metadata", {"private": "corrupt"}),
        ("source_summary", []),
        ("section_status_summary", {"private": "corrupt"}),
        ("provider_summary", {"private": "corrupt"}),
        ("safe_operation_metadata", {"private": "corrupt"}),
        ("scope_sha256", "f" * 64),
        ("metadata_version", 1),
        ("lineage_version", 1),
        ("root_report_id", "report-ffffffffffff"),
        ("parent_report_id", "report-ffffffffffff"),
        ("generation_number", 1),
        ("parent_snapshot", {"private": "corrupt"}),
        ("regeneration_descriptor", {"private": "corrupt"}),
        ("retention_metadata", {"retention_limit": 6}),
        ("lifecycle_state", "user_deleted"),
        ("retired_at", _NOW),
        ("retirement_reason", "user_deleted"),
        ("public_schema_version", "invalid"),
        ("report_contract_version", "invalid"),
        ("outer_schema_version", "invalid"),
    ],
)
def test_relational_projection_corruption_fails_closed(
    field: str,
    value: Any,
) -> None:
    owner = uuid4()
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    row = copy.deepcopy(fixture.row)
    row[field] = value
    with pytest.raises(AutomaticReportIntegrityError) as caught:
        validate_active_report(row, fixture.artifacts, owner)
    assert "private" not in str(caught.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("owner_user_id", uuid4()),
        ("report_id", "report-ffffffffffff"),
        ("artifact_kind", "third_kind"),
        ("media_type", "application/octet-stream"),
        ("byte_count", 1),
        ("byte_count", True),
        ("sha256", "f" * 64),
        ("content", b"private corrupted bytes"),
        ("content", b"\xff"),
        ("created_at", _NOW),
        ("created_at", datetime(2026, 8, 2)),
    ],
)
def test_artifact_corruption_fails_closed(field: str, value: Any) -> None:
    owner = uuid4()
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    artifacts = copy.deepcopy(fixture.artifacts)
    artifacts[0][field] = value
    with pytest.raises(AutomaticReportIntegrityError):
        validate_active_report(fixture.row, artifacts, owner)


@pytest.mark.parametrize("count", [0, 1, 3])
def test_exactly_two_artifacts_required(count: int) -> None:
    owner = uuid4()
    fixture = _report_fixture(owner, _REPORT_ID, _OPERATION)
    artifacts = (fixture.artifacts * 2)[:count]
    with pytest.raises(AutomaticReportIntegrityError):
        validate_active_report(fixture.row, artifacts, owner)
