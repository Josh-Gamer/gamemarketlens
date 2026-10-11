"""Transaction-bound schema admission never survives rollback or another owner."""

from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from game_market_intel.storage.postgresql.daily_product_admission import (
    admit_product_transaction,
)

TARGET = (
    "game_market_intel.storage.postgresql.daily_product_admission."
    "admit_product_execution_catalog"
)


@pytest.mark.parametrize("end", ["commit", "rollback", "close"])
def test_new_transaction_rejects_catalog_drift(end: str) -> None:
    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as session,
            patch(TARGET, return_value="gml-security-v25-session-idle60") as verify,
        ):
            with session.begin_nested():
                admit_product_transaction(session)
            with session.begin_nested():
                admit_product_transaction(session)
            assert verify.call_count == 1
            getattr(session, end)()
            verify.side_effect = ValueError("Changed catalog")
            with pytest.raises(ValueError, match="Changed catalog"):
                admit_product_transaction(session)
            assert verify.call_count == 2
    finally:
        engine.dispose()


def test_optional_sc20_path_preserves_predecessor_gate() -> None:
    from uuid import UUID

    from game_market_intel.storage.postgresql.daily_product import (
        PostgresqlDailyProductRepository,
    )

    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as session,
            patch(
                "game_market_intel.storage.postgresql.security_contract."
                "latest_security_profile",
                return_value="gml-security-v20-auto-recovery",
            ),
            patch(TARGET, side_effect=ValueError("SC21 required")) as verify,
        ):
            repository = PostgresqlDailyProductRepository(
                session, UUID(int=1), lambda: None
            )
            repository.lock_execution(required=False)
            verify.assert_not_called()
            with pytest.raises(ValueError, match="SC21 required"):
                repository.lock_execution(required=True)
    finally:
        engine.dispose()


def test_nested_rollback_requires_fresh_admission() -> None:
    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as session,
            patch(TARGET, return_value="gml-security-v25-session-idle60") as verify,
        ):
            assert (
                admit_product_transaction(session) == "gml-security-v25-session-idle60"
            )
            nested = session.begin_nested()
            admit_product_transaction(session)
            nested.rollback()
            verify.side_effect = ValueError("Recheck after rollback")
            with pytest.raises(ValueError, match="Recheck after rollback"):
                admit_product_transaction(session)
            assert verify.call_count == 2
    finally:
        engine.dispose()


def test_failed_check_never_grants_admission() -> None:
    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as session,
            patch(TARGET, side_effect=ValueError("Rejected catalog")) as verify,
        ):
            for _ in range(2):
                with pytest.raises(ValueError, match="Rejected catalog"):
                    admit_product_transaction(session)
            assert verify.call_count == 2
    finally:
        engine.dispose()


def test_independent_session_cannot_reuse_catalog_proof() -> None:
    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as first,
            Session(engine) as second,
            patch(TARGET, return_value="gml-security-v25-session-idle60") as verify,
        ):
            admit_product_transaction(first)
            verify.side_effect = ValueError("Independent check required")
            with pytest.raises(ValueError, match="Independent check required"):
                admit_product_transaction(second)
            assert verify.call_count == 2
    finally:
        engine.dispose()
