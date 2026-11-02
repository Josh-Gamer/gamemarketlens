"""Strict saved JSON readback for fresh registration, never computed-property I/O."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.official_web_admission import (
    PostgresqlOfficialWebRegistrationRepository,
)

if TYPE_CHECKING:
    from test_official_web_daily import product
else:
    from tests.unit.test_official_web_daily import product


@pytest.mark.parametrize(
    "fault",
    [
        "none",
        "missing_revision",
        "missing_state",
        "extra",
        "bool",
        "string",
        "zero",
        "maximum",
        "changed",
        "missing_attempt_field",
    ],
)
def test_revision_readback_rejects_missing_malformed_or_changed_product(
    fault: str,
) -> None:
    expected = product()
    raw: Any = dict(revision=7, state=expected.model_dump(mode="json"))
    if fault == "none":
        raw = None
    elif fault in {"missing_revision", "missing_state"}:
        del raw[fault.removeprefix("missing_")]
    elif fault == "extra":
        raw["successful_report"] = False
    elif fault in {"bool", "string", "zero", "maximum"}:
        raw["revision"] = {"bool": True, "string": "7", "zero": 0, "maximum": 64}[fault]
    elif fault == "changed":
        raw["state"]["request_sha256"] = "f" * 64
    else:
        del raw["state"]["attempt_id"]
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    session.execute.return_value.scalar_one.return_value = raw
    repository = PostgresqlOfficialWebRegistrationRepository(
        cast(Session, session), expected.owner_user_id, Mock()
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.revision_for(expected)
    session.commit.assert_not_called()


def test_revision_reads_owned_saved_state_without_write_lock() -> None:
    expected = product()
    saved = expected.model_dump(mode="json")
    assert "successful_report" not in saved and "dispatched" not in saved
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    session.execute.return_value.scalar_one.return_value = dict(revision=9, state=saved)
    active = Mock()
    repository = PostgresqlOfficialWebRegistrationRepository(
        cast(Session, session), expected.owner_user_id, active
    )
    assert repository.revision_for(expected) == 9
    statement, values = session.execute.call_args.args
    assert values == dict(owner=expected.owner_user_id, attempt=expected.attempt_id)
    assert "FOR UPDATE" not in str(statement) and "revision" in str(statement)
    assert active.call_count == 2
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "fault", ["owner", "absent_transaction", "inactive_transaction", "session"]
)
def test_inactive_or_foreign_revision_readback_never_queries(fault: str) -> None:
    expected = product()
    session = Mock(spec=Session)
    session.is_active = fault != "session"
    session.get_transaction.return_value.is_active = fault != "inactive_transaction"
    if fault == "absent_transaction":
        session.get_transaction.return_value = None
    repository = PostgresqlOfficialWebRegistrationRepository(
        cast(Session, session),
        UUID(int=99) if fault == "owner" else expected.owner_user_id,
        Mock(),
    )
    with pytest.raises(ResearchCostUnavailable):
        repository.revision_for(expected)
    session.execute.assert_not_called()
