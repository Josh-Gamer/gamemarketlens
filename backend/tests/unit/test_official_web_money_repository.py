"""Reject incoherent money readback; never synthesize missing financial fields."""

from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_money_repository import (
    InternalOfficialWebMoneyRepository,
)

if TYPE_CHECKING:
    from test_official_web_money_settlement import Probe
else:
    from tests.unit.test_official_web_money_settlement import Probe


def fixture() -> tuple[Probe, Mock, InternalOfficialWebMoneyRepository, dict[str, Any]]:
    probe = Probe()
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    row = dict(
        journal=canonical(probe.journal),
        attempt=probe.attempt.model_dump(mode="json"),
        revision=3,
        evidence=canonical(probe.evidence),
        committed=True,
    )
    session.execute.return_value.mappings.return_value.one_or_none.return_value = row
    session.execute.return_value.scalar_one.return_value = canonical(probe.evidence)
    repo = InternalOfficialWebMoneyRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    return probe, session, repo, row


def test_readback_parses_stored_json_and_retained_receipt_without_mutation() -> None:
    probe, session, repo, _row = fixture()
    saved = repo.read(probe.binding)
    assert not saved.posted and saved.evidence == probe.evidence
    assert saved.attempt == probe.attempt and saved.product_revision == 3
    assert saved.attempt.successful_report is False
    statement, parameters = session.execute.call_args.args
    assert "JOIN gmi.daily_product_attempts" in str(statement)
    assert parameters["binding"] == probe.binding.sha256
    session.commit.assert_not_called()
    session.begin_nested.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "same_transaction",
        "revision_missing",
        "revision_boolean",
        "attempt_missing",
        "owner",
        "product_source_missing",
        "different_receipt",
        "money_missing",
        "noncanonical",
        "receipt_missing",
        "empty_journal",
    ],
)
def test_missing_or_conflicting_state_fails_closed(fault: str) -> None:
    probe, _session, repo, row = fixture()
    if fault == "same_transaction":
        row["committed"] = False
    elif fault == "revision_missing":
        del row["revision"]
    elif fault == "revision_boolean":
        row["revision"] = True
    elif fault == "attempt_missing":
        row["attempt"] = None
    elif fault == "owner":
        row["attempt"]["owner_user_id"] = str(UUID(int=99))
    elif fault == "product_source_missing":
        row["attempt"]["source_charges"] = []
    elif fault == "different_receipt":
        row["evidence"] = canonical(
            probe.evidence.model_copy(update={"binding_sha256": "f" * 64})
        )
    elif fault == "money_missing":
        row["evidence"] = b"{}"
    elif fault == "noncanonical":
        row["evidence"] += b" "
    elif fault == "receipt_missing":
        row["evidence"] = None
    elif fault == "empty_journal":
        row["journal"] = b"{}"
    with pytest.raises(ResearchCostUnavailable):
        repo.read(probe.binding)


@pytest.mark.parametrize("fault", ["owner", "transaction", "inactive"])
def test_transaction_context_required_before_sql(fault: str) -> None:
    probe, session, repo, _row = fixture()
    if fault == "owner":
        repo = InternalOfficialWebMoneyRepository(
            cast(Session, session), UUID(int=99), Mock()
        )
    elif fault == "transaction":
        session.get_transaction.return_value = None
    else:
        session.is_active = False
    with pytest.raises(ResearchCostUnavailable):
        repo.retain(probe.binding, probe.evidence)
    session.execute.assert_not_called()


def test_retain_validates_exact_ack_and_does_not_commit() -> None:
    probe, session, repo, _row = fixture()
    assert repo.retain(probe.binding, probe.evidence) == probe.evidence
    session.commit.assert_not_called()
    session.execute.return_value.scalar_one.return_value = canonical(
        probe.evidence.model_copy(update={"actual_usd_nano": 139})
    )
    with pytest.raises(ResearchCostUnavailable):
        repo.retain(probe.binding, probe.evidence)
