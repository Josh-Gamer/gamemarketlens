"""Restricted credit repository and actual authenticated unit-of-work binding."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session, sessionmaker

from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.persistence_errors import PersistenceUnitOfWorkStateError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.official_web_credits import (
    PostgresqlOfficialWebCreditRepository,
)
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)

if TYPE_CHECKING:
    from test_official_web_credit_settlement import Probe
else:
    from tests.unit.test_official_web_credit_settlement import Probe


def fixture() -> tuple[
    Probe, Mock, PostgresqlOfficialWebCreditRepository, dict[str, Any]
]:
    probe = Probe()
    session = Mock(spec=Session)
    session.is_active = True
    session.get_transaction.return_value.is_active = True
    row = dict(
        journal=canonical(probe.journal),
        attempt=probe.attempt.model_dump(mode="json"),
        revision=5,
    )
    session.execute.return_value.mappings.return_value.one_or_none.return_value = row
    repo = PostgresqlOfficialWebCreditRepository(
        cast(Session, session), probe.binding.owner_user_id, Mock()
    )
    return probe, session, repo, row


def test_read_and_post_use_only_fixed_credit_wrappers() -> None:
    probe, session, repo, _row = fixture()
    before = repo.read(probe.binding)
    assert before.journal == probe.journal and before.attempt == probe.attempt
    assert before.product_revision == 5
    query, parameters = session.execute.call_args.args
    assert str(query).startswith("SELECT * FROM gmi.read_official_web_credits(")
    assert parameters["binding"] == probe.binding.sha256
    saved = probe.journal.verify_credits(probe.verification.evidence, probe.now)
    session.execute.return_value.scalar_one.return_value = canonical(saved)
    after = repo.write(
        before.attempt,
        before.product_revision,
        saved,
        action="credits",
        policy_sha256=probe.binding.policy_sha256,
        now=probe.now,
    )
    query, parameters = session.execute.call_args.args
    assert "gmi.complete_official_web_credits(" in str(query)
    assert "_internal" not in str(query) and ":action" not in str(query)
    assert after.journal.money is None and after.attempt.spent_units == 0
    assert not after.attempt.successful_report and after.product_revision == 6
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "action", [None, "money", "dispatch", "observe", "project", "fail", "release"]
)
def test_credit_facade_cannot_dispatch_or_modify_money(
    action: WebJournalAction | None,
) -> None:
    probe, session, repo, _row = fixture()
    with pytest.raises(ResearchCostUnavailable):
        repo.write(
            probe.attempt,
            5,
            probe.journal,
            action=action,
            policy_sha256=probe.binding.policy_sha256,
            now=probe.now,
        )
    session.execute.assert_not_called()


@pytest.mark.parametrize(
    "fault",
    [
        "missing_revision",
        "boolean_revision",
        "missing_attempt",
        "stale_projection",
        "noncanonical",
        "unknown_journal",
    ],
)
def test_readback_never_synthesizes_missing_or_incoherent_state(fault: str) -> None:
    probe, session, repo, row = fixture()
    if fault == "missing_revision":
        del row["revision"]
    elif fault == "boolean_revision":
        row["revision"] = True
    elif fault == "missing_attempt":
        del row["attempt"]
    elif fault == "stale_projection":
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


def test_actual_uow_keeps_original_proof_and_closes_repository() -> None:
    probe, session, _repo, _row = fixture()
    factory = AuthenticatedPostgresqlSessionFactory(
        cast(sessionmaker[Session], Mock(return_value=session))
    )
    revalidate = Mock()
    unit = PostgresqlAuthenticatedPersistenceUnitOfWork(
        factory,
        owner_user_id=probe.binding.owner_user_id,
        revalidate=revalidate,
    )
    with pytest.raises(PersistenceUnitOfWorkStateError):
        unit.official_web_credits
    with probe.scope(), completion_scope(True), unit:
        _query, proof = session.execute.call_args.args
        assert proof["digest"] == probe.authorization.credential_digest.hex()
        assert proof["session"] == str(probe.binding.session_id)
        assert proof["worker"] == str(probe.binding.worker_id)
        assert proof["fence"] == str(probe.binding.fence)
        repo = unit.official_web_credits
        assert repo.read(probe.binding).journal == probe.journal
        unit.commit()
        with pytest.raises(PersistenceUnitOfWorkStateError):
            repo.read(probe.binding)
    revalidate.assert_not_called()
    session.commit.assert_called_once()
    session.close.assert_called_once()
