"""Fresh registration: real authenticated UoW and restricted facade, SQL mocked."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.persistence_errors import PersistenceUnitOfWorkStateError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_admission import (
    PostgresqlOfficialWebRegistrationRepository,
)
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_collection_accounting import Probe
    from test_official_web_daily import product
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_collection_accounting import Probe
    from tests.unit.test_official_web_daily import product
    from tests.unit.test_official_web_projection import NOW


@pytest.mark.parametrize(
    "action", ["dispatch", "observe", "project", "fail", "release", "money", "credits"]
)
def test_registration_cannot_dispatch_or_complete(action: WebJournalAction) -> None:
    session = Mock(spec=Session)
    repository = PostgresqlOfficialWebRegistrationRepository(
        cast(Session, session), UUID(int=1), Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.write(
            product(), 1, reserved(), action=action, policy_sha256="3" * 64, now=NOW
        )
    session.execute.assert_not_called()


@pytest.mark.parametrize("fault", ["owner", "transaction", "ack"])
def test_registration_refuses_foreign_or_uncommitted_state(fault: str) -> None:
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    if fault == "transaction":
        session.get_transaction.return_value = None
    session.execute.return_value.scalar_one.return_value = b"{}"
    repository = PostgresqlOfficialWebRegistrationRepository(
        cast(Session, session), UUID(int=2 if fault == "owner" else 1), Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.write(
            product(), 1, reserved(), action=None, policy_sha256="3" * 64, now=NOW
        )
    if fault != "ack":
        session.execute.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.parametrize("acknowledged", [True, False])
def test_registration_uses_owned_uow_and_outer_commit(acknowledged: bool) -> None:
    probe = Probe()
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    session.execute.return_value.scalar_one.return_value = (
        canonical(probe.journal) if acknowledged else b"{}"
    )
    revalidate = Mock()
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )
    unit = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory, owner_user_id=probe.binding.owner_user_id, revalidate=revalidate
    )
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_registration
    with probe.scope(), unit:
        repository = unit.official_web_registration
        if acknowledged:
            result = repository.write(
                product(),
                1,
                probe.journal,
                action=None,
                policy_sha256=probe.binding.policy_sha256,
                now=NOW,
            )
            assert result.journal == probe.journal and result.product_revision == 2
            assert result.attempt == probe.attempt
            assert not result.attempt.dispatched
            assert not result.attempt.successful_report
            session.commit.assert_not_called()
            unit.commit()
            session.commit.assert_called_once()
            with pytest.raises(PersistenceUnitOfWorkStateError):
                unit.official_web_registration
        else:
            with pytest.raises(ResearchCostUnavailable):
                repository.write(
                    product(),
                    1,
                    probe.journal,
                    action=None,
                    policy_sha256=probe.binding.policy_sha256,
                    now=NOW,
                )
        first, proof = session.execute.call_args_list[0].args
        assert "app.password_credential_digest" in str(first)
        assert proof["digest"] == probe.authorization.credential_digest.hex()
        assert proof["worker"] == str(probe.binding.worker_id)
        assert proof["fence"] == str(probe.binding.fence)
        statement, values = session.execute.call_args.args
        assert "gmi.register_official_web_collection(" in str(statement)
        assert "_internal(" not in str(statement)
        assert set(statement.compile().params) == {
            "owner",
            "product_revision",
            "before",
            "after",
            "content",
        }
        assert values["before"] == canonical(product())
        assert values["after"] == canonical(probe.attempt)
        assert values["content"] == canonical(probe.journal)
    assert revalidate.call_count == 1
    if not acknowledged:
        session.commit.assert_not_called()
        session.rollback.assert_called_once()
    session.close.assert_called_once()
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_registration
