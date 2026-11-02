"""Atomic command adapter checks; native PostgreSQL proves actual rollback."""

from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
)

if TYPE_CHECKING:
    from test_official_web_accounting import reserved
    from test_official_web_daily import product
    from test_official_web_projection import NOW
else:
    from tests.unit.test_official_web_accounting import reserved
    from tests.unit.test_official_web_daily import product
    from tests.unit.test_official_web_projection import NOW


def test_one_bound_command_without_commit_or_model_slot() -> None:
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    journal = reserved()
    session.execute.return_value.scalar_one.return_value = canonical(journal)
    active = Mock()
    adapter = InternalOfficialWebProductRepository(
        cast(Session, session), journal.binding.owner_user_id, active
    )
    commit = adapter.write(
        product(), 1, journal, action=None, policy_sha256="3" * 64, now=NOW
    )
    assert commit.product_revision == 2 and commit.journal == journal
    assert commit.attempt.source_charges[0].receipt is not None
    assert commit.attempt.dispatched is False and commit.attempt.held_units == 260
    assert active.call_count == 2
    session.commit.assert_not_called()
    statement, values = session.execute.call_args.args
    assert "official_web_product_command_internal" in str(statement)
    assert values["before"] == canonical(product())
    assert values["after"] == canonical(commit.attempt)
    assert values["journal_revision"] == 0 and values["action"] == "register"


@pytest.mark.parametrize(
    "fault", ("owner", "no_transaction", "inactive", "revision", "action", "policy")
)
def test_invalid_context_never_reaches_sql(fault: str) -> None:
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    owner = UUID(int=99) if fault == "owner" else UUID(int=1)
    if fault == "no_transaction":
        session.get_transaction.return_value = None
    if fault == "inactive":
        session.is_active = False
    adapter = InternalOfficialWebProductRepository(
        cast(Session, session), owner, Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        adapter.write(
            product(),
            64 if fault == "revision" else 1,
            reserved(),
            action="dispatch" if fault == "action" else None,
            policy_sha256=("4" if fault == "policy" else "3") * 64,
            now=NOW,
        )
    session.execute.assert_not_called()


def test_bad_ack_is_not_exposed_as_dispatch_authority() -> None:
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    session.execute.return_value.scalar_one.return_value = b"{}"
    adapter = InternalOfficialWebProductRepository(
        cast(Session, session), UUID(int=1), Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        adapter.write(
            product(), 1, reserved(), action=None, policy_sha256="3" * 64, now=NOW
        )
    session.commit.assert_not_called()
