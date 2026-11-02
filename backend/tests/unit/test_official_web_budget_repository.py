"""Fixed assessment facade, exact readback and original UoW lifetime."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.storage.persistence_errors import PersistenceUnitOfWorkStateError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    PostgresqlOfficialWebBudgetRepository,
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
    from test_official_web_budget_completion import Probe
else:
    from tests.unit.test_official_web_budget_completion import Probe


def fixture() -> tuple[
    Probe, Mock, PostgresqlOfficialWebBudgetRepository, dict[str, Any]
]:
    probe = Probe()
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    row = dict(
        journal=canonical(probe.journal),
        attempt=probe.attempt.model_dump(mode="json"),
        revision=probe.revision,
        pending_money=False,
    )
    session.execute.return_value.mappings.return_value.one_or_none.return_value = row
    repo = PostgresqlOfficialWebBudgetRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    return probe, session, repo, row


def test_fixed_read_write_without_dispatch_or_outer_commit() -> None:
    probe, session, repo, _ = fixture()
    before = repo.read(probe.binding)
    assert before.state.journal == probe.journal and not before.pending_money
    query, parameters = session.execute.call_args.args
    assert "gmi.read_official_web_budget(" in str(query)
    assert parameters["binding"] == probe.binding.sha256
    assessment = prepare_web_budget_assessment(
        probe.journal, probe.verification, now=probe.now
    )
    journal = probe.journal.assess_budget(assessment, probe.now)
    session.execute.return_value.scalar_one.return_value = canonical(journal)
    after = repo.write(
        before.state.attempt,
        before.state.product_revision,
        journal,
        action="assessment",
        policy_sha256=probe.binding.policy_sha256,
        now=probe.now,
    )
    query, _parameters = session.execute.call_args.args
    assert "gmi.complete_official_web_budget(" in str(query)
    assert "_internal" not in str(query) and ":action" not in str(query)
    assert after.attempt.assessed_units == 100 and after.attempt.spent_units == 0
    assert after.journal.money is None and not after.attempt.successful_report
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "action",
    [None, "credits", "money", "dispatch", "observe", "project", "fail", "release"],
)
def test_facade_rejects_all_other_actions(action: WebJournalAction | None) -> None:
    probe, session, repo, _ = fixture()
    with pytest.raises(ResearchCostUnavailable):
        repo.write(
            probe.attempt,
            probe.revision,
            probe.journal,
            action=action,
            policy_sha256=probe.binding.policy_sha256,
            now=probe.now,
        )
    session.execute.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "missing_pending",
        "null_pending",
        "number_pending",
        "missing_attempt",
        "missing_revision",
        "boolean_revision",
        "stale",
        "noncanonical",
        "missing",
    ],
)
def test_unknown_or_incoherent_readback_is_never_zero(fault: str) -> None:
    probe, session, repo, row = fixture()
    if fault == "missing_pending":
        del row["pending_money"]
    elif fault == "null_pending":
        row["pending_money"] = None
    elif fault == "number_pending":
        row["pending_money"] = 0
    elif fault == "missing_attempt":
        del row["attempt"]
    elif fault == "missing_revision":
        del row["revision"]
    elif fault == "boolean_revision":
        row["revision"] = True
    elif fault == "stale":
        row["attempt"]["source_charges"][0]["receipt"] = None
    elif fault == "noncanonical":
        row["journal"] += b" "
    else:
        session.execute.return_value.mappings.return_value.one_or_none.return_value = (
            None
        )
    with pytest.raises(ResearchCostUnavailable):
        repo.read(probe.binding)
    session.commit.assert_not_called()


def test_pending_actual_is_explicit_and_true() -> None:
    probe, _session, repo, row = fixture()
    row["pending_money"] = True
    assert repo.read(probe.binding).pending_money


def test_authenticated_uow_keeps_original_proof_and_closes_facade() -> None:
    probe, session, _repo, _ = fixture()
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )
    revalidate = Mock()
    unit = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory, owner_user_id=probe.binding.owner_user_id, revalidate=revalidate
    )
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_budget
    with probe.scope(), completion_scope(True), unit:
        _query, proof = session.execute.call_args.args
        assert proof["digest"] == probe.authorization.credential_digest.hex()
        assert proof["session"] == str(probe.binding.session_id)
        assert proof["worker"] == str(probe.binding.worker_id)
        assert proof["fence"] == str(probe.binding.fence)
        repo = unit.official_web_budget
        assert repo.read(probe.binding).state.journal == probe.journal
        unit.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            repo.read(probe.binding)
    revalidate.assert_not_called()
    session.commit.assert_called_once()
    session.close.assert_called_once()
