"""Read the authenticated owner's product policy; no client-derived exemptions."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.product_policy import (
    PUBLIC_PRODUCT_POLICY_VERSION,
    AccountProductPolicy,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.daily_product_admission import (
    product_transaction_admitted,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)

_PRESENT = text("SELECT to_regprocedure('gmi.read_public_product_policy(uuid)')")
_READ = text("SELECT gmi.read_public_product_policy(:owner)")


def read_account_product_policy(
    session: Session,
    owner: UUID,
    *,
    before_read: Callable[[], None] | None = None,
) -> AccountProductPolicy:
    if type(owner) is not UUID or owner.int == 0:
        raise PersistenceValidationError()
    if session.scalar(_PRESENT) is None:
        require_transaction_authorization(session, owner)
        # Older schemas still acquire the caller's original consistency lock.
        if before_read is not None:
            before_read()
        return AccountProductPolicy(owner, False)
    # Preserve the existing shared migration barrier without taking account or
    # session row locks. The subsequent live guard still owns those row locks
    # for policy/count/page capture. No permission or report data is cached.
    session.execute(text("SELECT gmi.password_policy_lock()")).scalar_one()
    if not product_transaction_admitted(session):
        admit_test_account_catalog(session.connection())
    require_transaction_authorization(session, owner)
    if before_read is not None:
        before_read()
    raw = session.scalar(_READ, {"owner": owner})
    return validated_product_policy(raw, owner)


def validated_product_policy(raw: object, owner: UUID) -> AccountProductPolicy:
    """Validate a server SQL receipt after its caller admits the exact catalog."""
    if type(owner) is not UUID or not owner.int:
        raise PersistenceValidationError()
    if (
        type(raw) is not dict
        or set(raw)
        != {
            "version",
            "owner_user_id",
            "designated_test_account",
            "enrolled_test_account",
        }
        or raw["version"] != PUBLIC_PRODUCT_POLICY_VERSION
        or raw["owner_user_id"] != str(owner)
        or type(raw["designated_test_account"]) is not bool
        or type(raw["enrolled_test_account"]) is not bool
        or (raw["designated_test_account"] and not raw["enrolled_test_account"])
    ):
        raise PersistenceValidationError()
    return AccountProductPolicy(
        owner, raw["designated_test_account"], raw["enrolled_test_account"]
    )
