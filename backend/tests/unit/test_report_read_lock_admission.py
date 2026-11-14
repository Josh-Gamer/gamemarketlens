"""Slow schema admission must not hold the report owner's mutation lock."""

from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_policy import (
    PUBLIC_PRODUCT_POLICY_VERSION,
)
from game_market_intel.storage.postgresql.report_history_repositories import (
    PostgresqlAutomaticReportRepository,
)

POLICY = "game_market_intel.storage.postgresql.product_policy."
OWNER = UUID(int=41)


@pytest.mark.parametrize("page", [False, True])
@pytest.mark.parametrize("legacy", [False, True])
def test_reader_admits_before_lock_then_reads_live_policy_and_reports(
    page: bool,
    legacy: bool,
) -> None:
    session = MagicMock(spec=Session)
    events: list[str] = []
    policy = {
        "version": PUBLIC_PRODUCT_POLICY_VERSION,
        "owner_user_id": str(OWNER),
        "designated_test_account": True,
        "enrolled_test_account": True,
    }

    def scalar(statement: object, *_args: object) -> object:
        if "to_regprocedure" in str(statement):
            events.append("presence")
            return None if legacy else "present"
        assert events[-1] == "lock"
        events.append("policy")
        return policy

    def barrier(statement: object) -> MagicMock:
        assert str(statement) == "SELECT gmi.password_policy_lock()"
        events.append("barrier")
        return MagicMock()

    def admit(_connection: object) -> None:
        assert events[-1] == "barrier"
        events.append("catalog")

    def authorize(_session: Session, _owner: UUID) -> None:
        assert "catalog" in events or legacy
        events.append("authorization")

    def lock(_self: object) -> None:
        assert events[-1] == "authorization"
        events.append("lock")
        # A change while schema is inspected must be observed after locking.
        policy["designated_test_account"] = policy["enrolled_test_account"] = False

    def snapshots(_self: object, **_kwargs: object) -> tuple[()]:
        assert "lock" in events
        assert legacy or "policy" in events
        events.append("reports")
        return ()

    session.execute.side_effect = barrier
    session.scalar.side_effect = scalar
    # A real PostgreSQL companion probe independently inspects the locks.
    repository = PostgresqlAutomaticReportRepository(
        session,
        owner_user_id=OWNER,
        assert_active=lambda: None,
    )
    with (
        patch(POLICY + "require_transaction_authorization", side_effect=authorize),
        patch(POLICY + "product_transaction_admitted", return_value=False),
        patch(POLICY + "admit_test_account_catalog", side_effect=admit),
        patch.object(PostgresqlAutomaticReportRepository, "_lock_owner", lock),
        patch.object(PostgresqlAutomaticReportRepository, "_snapshots", snapshots),
    ):
        result = (
            repository.page_active_snapshot().validate().capacity
            if page
            else repository.read_capacity_snapshot().validate()
        )
    assert result.active_count == 0
    assert events == (
        ["presence", "authorization", "lock"]
        if legacy
        else ["presence", "barrier", "catalog", "authorization", "lock", "policy"]
    ) + ["reports"] * (2 if page else 1)
    session.commit.assert_not_called()
    session.rollback.assert_not_called()


@pytest.mark.parametrize("page", [False, True])
def test_rejected_catalog_never_acquires_owner_lock_or_reads_reports(
    page: bool,
) -> None:
    session = MagicMock(spec=Session)
    session.scalar.return_value = "present"
    repository = PostgresqlAutomaticReportRepository(
        session,
        owner_user_id=OWNER,
        assert_active=lambda: None,
    )
    with (
        patch(POLICY + "require_transaction_authorization"),
        patch(POLICY + "product_transaction_admitted", return_value=False),
        patch(
            POLICY + "admit_test_account_catalog",
            side_effect=ValueError("catalog rejected"),
        ),
        patch.object(PostgresqlAutomaticReportRepository, "_lock_owner") as lock,
        patch.object(PostgresqlAutomaticReportRepository, "_snapshots") as reports,
    ):
        with pytest.raises(ValueError, match="catalog rejected"):
            if page:
                repository.page_active_snapshot()
            else:
                repository.read_capacity_snapshot()
        lock.assert_not_called()
        # Rejected structure must not reach private report data.
        reports.assert_not_called()


@pytest.mark.parametrize("legacy", [False, True])
def test_revoked_session_cannot_read_policy_or_reports_after_catalog(
    legacy: bool,
) -> None:
    session = MagicMock(spec=Session)
    session.scalar.return_value = None if legacy else "present"
    repository = PostgresqlAutomaticReportRepository(
        session, owner_user_id=OWNER, assert_active=lambda: None
    )
    with (
        patch(POLICY + "product_transaction_admitted", return_value=False),
        patch(POLICY + "admit_test_account_catalog") as catalog,
        patch(
            POLICY + "require_transaction_authorization",
            side_effect=SessionAuthorizationRequired(),
        ),
        patch.object(PostgresqlAutomaticReportRepository, "_lock_owner") as lock,
        patch.object(PostgresqlAutomaticReportRepository, "_snapshots") as reports,
    ):
        with pytest.raises(SessionAuthorizationRequired):
            repository.read_capacity_snapshot()
        assert catalog.call_count == (0 if legacy else 1)
        assert session.scalar.call_count == 1  # Schema presence only, no policy.
        assert not lock.called and not reports.called
