"""Registration owner through real authenticated UoW and facade, with mocked SQL."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.official_web_registration import (
    register_official_web_collection,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_official_web_collection_accounting import Probe
    from test_official_web_daily import product
else:
    from tests.unit.test_official_web_collection_accounting import Probe
    from tests.unit.test_official_web_daily import product


@pytest.mark.parametrize("fault", [None, "snapshot", "stale", "ack", "commit"])
def test_owner_publishes_sender_only_after_owned_registration_commit(
    fault: str | None,
) -> None:
    probe = Probe()
    before = product()
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    trace: list[str] = []

    def query(statement: Any, values: Any = None) -> Mock:
        sql = str(statement)
        if "jsonb_build_object" in sql:
            trace.append("snapshot")
            raw = (
                None
                if fault == "snapshot"
                else dict(revision=1, state=before.model_dump(mode="json"))
            )
            return Mock(scalar_one=Mock(return_value=raw))
        if "SELECT gmi.register_official_web_collection(" in sql:
            trace.append("register")
            assert values["owner"] == probe.binding.owner_user_id
            assert values["product_revision"] == 1
            assert values["before"] == canonical(before)
            if fault == "stale":
                # The compare-and-set rejects a changed revision after the read closes.
                raise ResearchCostUnavailable()
            assert values["after"] == canonical(probe.attempt)
            acknowledgement = b"{}" if fault == "ack" else canonical(probe.journal)
            return Mock(scalar_one=Mock(return_value=acknowledgement))
        return Mock()

    def commit() -> None:
        trace.append("commit")
        if fault == "commit":
            raise RuntimeError("Synthetic commit acknowledgement loss")

    session.execute.side_effect = query
    session.commit.side_effect = commit
    session.close.side_effect = lambda: trace.append("closed")
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )

    def unit(owner: UUID) -> PostgresqlAuthenticatedPersistenceUnitOfWork:
        assert owner == probe.binding.owner_user_id
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            factory, owner_user_id=owner, revalidate=Mock()
        )

    async def register() -> object:
        return await register_official_web_collection(
            unit,
            InlineResearchReportExecutor(),
            before,
            probe.binding,
            check=probe.require_current,
            clock=probe.now,
        )

    with probe.scope():
        if fault is None:
            result = asyncio.run(register())
            assert result is not None
            assert trace == ["snapshot", "closed", "register", "commit", "closed"]
        else:
            expected = (
                ResearchCostUncertain if fault == "commit" else ResearchCostUnavailable
            )
            with pytest.raises(expected):
                asyncio.run(register())
            assert trace.count("commit") == int(fault == "commit")
    assert session.close.call_count == (1 if fault == "snapshot" else 2)
    assert probe.events == []
