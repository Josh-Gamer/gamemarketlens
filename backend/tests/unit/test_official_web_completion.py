"""Completion-only runtime adapters and the real authenticated UoW boundary."""

from typing import TYPE_CHECKING, cast
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.persistence_errors import (
    PersistenceUnitOfWorkStateError,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.official_web_completion import (
    PostgresqlOfficialWebCompletionRepository,
    PostgresqlOfficialWebMoneyRepository,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_official_web_money_repository import fixture
else:
    from tests.unit.test_official_web_money_repository import fixture


def test_runtime_money_uses_only_bound_wrappers_and_exact_readback() -> None:
    probe, session, _private, row = fixture()
    repo = PostgresqlOfficialWebMoneyRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    assert repo.retain(probe.binding, probe.evidence) == probe.evidence
    query, parameters = session.execute.call_args.args
    assert "gmi.retain_official_web_money(" in str(query)
    assert "_internal" not in str(query)
    assert parameters["binding"] == probe.binding.sha256
    assert not repo.read(probe.binding).posted
    query, parameters = session.execute.call_args.args
    assert str(query).startswith("SELECT * FROM gmi.read_official_web_money(")
    assert parameters["operation"] == probe.binding.operation_id
    del row["committed"]
    with pytest.raises(ResearchCostUnavailable):
        repo.read(probe.binding)
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "action", [None, "dispatch", "observe", "project", "fail", "release", "credits"]
)
def test_completion_never_admits_any_other_action(
    action: WebJournalAction | None,
) -> None:
    probe, session, _private, _row = fixture()
    repo = PostgresqlOfficialWebCompletionRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        repo.write(
            probe.attempt,
            3,
            probe.journal,
            action=action,
            policy_sha256=probe.binding.policy_sha256,
            now=probe.now,
        )
    session.execute.assert_not_called()


def test_money_post_keeps_original_product_and_has_no_action_sql_parameter() -> None:
    probe, session, _private, _row = fixture()
    next_journal = probe.journal.verify_money(probe.evidence, probe.now)
    session.execute.return_value.scalar_one.return_value = canonical(next_journal)
    repo = PostgresqlOfficialWebCompletionRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    saved = repo.write(
        probe.attempt,
        3,
        next_journal,
        action="money",
        policy_sha256=probe.binding.policy_sha256,
        now=probe.now,
    )
    query, parameters = session.execute.call_args.args
    assert "gmi.complete_official_web_money(" in str(query)
    assert ":action" not in str(query) and "_internal" not in str(query)
    assert parameters["before"] == canonical(probe.attempt)
    assert saved.attempt.spent_units == 140
    assert not saved.attempt.successful_report
    assert saved.attempt.attempt_id == probe.binding.attempt_id
    session.commit.assert_not_called()


def test_actual_uow_binds_original_proof_and_fences_completed_repository() -> None:
    probe, session, _private, _row = fixture()
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )
    revalidate = Mock()
    unit = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory, owner_user_id=probe.binding.owner_user_id, revalidate=revalidate
    )
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_money
    with probe.scope(), completion_scope(True), unit:
        first_query, proof = session.execute.call_args.args
        assert "app.password_credential_digest" in str(first_query)
        assert proof["digest"] == probe.authorization.credential_digest.hex()
        assert proof["session"] == str(probe.binding.session_id)
        assert proof["worker"] == str(probe.binding.worker_id)
        assert proof["fence"] == str(probe.binding.fence)
        repo = unit.official_web_money
        assert isinstance(repo, PostgresqlOfficialWebMoneyRepository)
        assert isinstance(
            unit.official_web_products, PostgresqlOfficialWebCompletionRepository
        )
        assert repo.retain(probe.binding, probe.evidence) == probe.evidence
        unit.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            repo.read(probe.binding)
    revalidate.assert_not_called()
    session.commit.assert_called_once()
    session.close.assert_called_once()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_products


def test_ordinary_uow_keeps_reauthentication_before_opening_transaction() -> None:
    probe, session, _private, _row = fixture()
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )
    revalidate = Mock(side_effect=ResearchCostUnavailable())
    with probe.scope(), pytest.raises(ResearchCostUnavailable):
        with PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory,
            owner_user_id=probe.binding.owner_user_id,
            revalidate=revalidate,
        ):
            pytest.fail("Reauthentication refusal must stop entry.")
    revalidate.assert_called_once_with(probe.binding.owner_user_id)
    session.begin.assert_not_called()
