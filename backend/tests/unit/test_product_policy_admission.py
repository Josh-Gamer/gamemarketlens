"""Schema proof reuse cannot cache permissions or cross transaction boundaries."""

from unittest.mock import patch
from uuid import UUID

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from game_market_intel.product_policy import PUBLIC_PRODUCT_POLICY_VERSION
from game_market_intel.storage.postgresql.daily_product_admission import (
    admit_product_transaction,
)
from game_market_intel.storage.postgresql.product_policy import (
    read_account_product_policy,
)

MODULE = "game_market_intel.storage.postgresql.product_policy."
CATALOG = (
    "game_market_intel.storage.postgresql.daily_product_admission."
    "admit_product_execution_catalog"
)
OWNER = UUID(int=1)


def test_publication_reuses_schema_proof_but_rereads_owner_policy() -> None:
    engine = create_engine("sqlite://")
    value = {
        "version": PUBLIC_PRODUCT_POLICY_VERSION,
        "owner_user_id": str(OWNER),
        "designated_test_account": True,
        "enrolled_test_account": True,
    }
    try:
        with (
            Session(engine) as session,
            patch(CATALOG, return_value="gml-security-v25-session-idle60") as full,
            patch(MODULE + "admit_test_account_catalog") as fallback,
            patch.object(session, "execute"),  # Synthetic SQLite has no SQL barrier.
            patch(MODULE + "require_transaction_authorization") as authorize,
        ):
            admit_product_transaction(session)
            with patch.object(
                session, "scalar", side_effect=["present", value, "present", value]
            ):
                assert read_account_product_policy(
                    session, OWNER
                ).designated_test_account
                value["designated_test_account"] = False
                assert not read_account_product_policy(
                    session, OWNER
                ).designated_test_account
            full.assert_called_once()
            fallback.assert_not_called()
            assert authorize.call_count == 2
    finally:
        engine.dispose()


@pytest.mark.parametrize("end", ["new", "rollback", "savepoint", "commit"])
def test_absent_or_expired_proof_still_requires_catalog(end: str) -> None:
    engine = create_engine("sqlite://")
    try:
        with (
            Session(engine) as session,
            patch(CATALOG, return_value="gml-security-v25-session-idle60"),
            patch(
                MODULE + "admit_test_account_catalog",
                side_effect=ValueError("Fresh catalog rejected"),
            ) as fallback,
            patch.object(session, "execute"),  # Synthetic SQLite has no SQL barrier.
            patch(MODULE + "require_transaction_authorization"),
        ):
            if end != "new":
                admit_product_transaction(session)
                if end == "savepoint":
                    session.begin_nested().rollback()
                else:
                    getattr(session, end)()
            with patch.object(session, "scalar", return_value="present"):
                with pytest.raises(ValueError, match="Fresh catalog rejected"):
                    read_account_product_policy(session, OWNER)
            fallback.assert_called_once()
    finally:
        engine.dispose()
