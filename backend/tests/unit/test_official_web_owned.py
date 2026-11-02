"""Restricted collection facade and real UoW/executor composition; SQL mocked."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.official_web_collection_accounting import (
    DurableOfficialWebCollection,
)
from game_market_intel.sources.official_web_source import WebObservation
from game_market_intel.storage.persistence_errors import PersistenceUnitOfWorkStateError
from game_market_intel.storage.postgresql import official_web_collection_owned as sql
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.official_web_owned import (
    PostgresqlOfficialWebCollectionRepository,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_official_web_collection_accounting import Probe
else:
    from tests.unit.test_official_web_collection_accounting import Probe


@pytest.mark.parametrize("action", [None, "money", "credits"])
def test_collection_facade_does_not_register_or_settle(
    action: WebJournalAction | None,
) -> None:
    probe = Probe()
    session = Mock()
    repository = PostgresqlOfficialWebCollectionRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.write(
            probe.attempt,
            probe.revision,
            probe.journal,
            action=action,
            policy_sha256=probe.binding.policy_sha256,
            now=probe.now(),
        )
    session.execute.assert_not_called()


def test_collector_uses_actual_uow_and_fixed_restricted_sql() -> None:
    probe = Probe()
    session = Mock()
    revalidate = Mock()
    units: list[PostgresqlAuthenticatedPersistenceUnitOfWork] = []
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )

    def unit(owner: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        value = PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner, revalidate=revalidate
        )
        units.append(value)
        return value

    observed = WebObservation(
        status_code=502, received_bytes=0, body_complete=True, elapsed_ms=1
    )
    with probe.scope():
        owner = DurableOfficialWebCollection(
            unit,
            probe.executor,
            WebProductCommit(probe.journal, probe.attempt, probe.revision),
            check=probe.require_current,
            clock=probe.now,
        )
        sent = probe.journal.dispatch(probe.now())
        session.execute.return_value.scalar_one.return_value = canonical(sent)
        asyncio.run(owner.dispatch())
        assert owner.journal == sent and revalidate.call_count == 1
        first, proof = session.execute.call_args_list[0].args
        assert "app.password_credential_digest" in str(first)
        assert proof["digest"] == probe.authorization.credential_digest.hex()
        assert proof["worker"] == str(probe.binding.worker_id)
        assert proof["fence"] == str(probe.binding.fence)
        query, args = session.execute.call_args.args
        assert "gmi.command_official_web_collection(" in str(query)
        assert "_internal(" not in str(query) and args["action"] == "dispatch"
        assert args["before"] == canonical(probe.attempt)
        returned = sent.observe(observed, probe.now())
        session.execute.return_value.scalar_one.return_value = canonical(returned)
        probe.revoked = True
        asyncio.run(owner.observe(observed))
        assert owner.journal == returned and revalidate.call_count == 1
        assert session.execute.call_args.args[1]["action"] == "observe"
    assert session.commit.call_count == 2 and session.close.call_count == 2
    for value in units:
        with pytest.raises(PersistenceUnitOfWorkStateError):
            value.official_web_collection


def test_sql_keeps_lock_order_and_distinguishes_completion_from_current_work() -> None:
    assert (
        sql.COMMAND.index("gmi.password_policy_lock()")
        < sql.COMMAND.index("gmi.lock_official_web_money_internal(p_owner)")
        < sql.COMMAND.index("FROM gmi.users")
        < sql.COMMAND.index("gmi.require_official_web_collection_current_internal")
    )
    assert "FOR UPDATE" in sql.COMMAND and "turn.lease_until<=stamp" in sql.COMMAND
    assert "p_action IN('dispatch','project')" in sql.COMMAND
    assert "r.record->>'dispatched_at' IS NOT NULL" not in sql.ORIGIN
    assert "origin.credential_digest IS DISTINCT FROM" in sql.ORIGIN
    assert "gmi.require_product_job_source_phase(job,'news')" in sql.CURRENT
    assert "AND r.record->>'state' IN('reserved','returned')" in sql.CURRENT
    statements = sql.security_statements()
    granted = [row for row in statements if row.startswith("GRANT EXECUTE")]
    assert granted == [
        f"GRANT EXECUTE ON FUNCTION gmi.{sql.COMMAND_SIGNATURE} "
        "TO gmi_authenticated_runtime"
    ]
