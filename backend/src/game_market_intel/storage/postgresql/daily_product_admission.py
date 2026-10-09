"""One exact SC21 catalog admission per outer application transaction.

Only immutable schema structure is memoized, never identity, permission, policy,
fees or report data. Each new Session/transaction rechecks the frozen catalog;
failed admission is never retained. Savepoint rollback invalidates the result.
"""

from __future__ import annotations

from sqlalchemy import event
from sqlalchemy.orm import Session, SessionTransaction

from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)

_KEY = "gml_daily_product_catalog_transaction"
_HOOK = "gml_daily_product_catalog_rollback_hook"


def _invalidate(session: Session, _previous: SessionTransaction) -> None:
    session.info.pop(_KEY, None)


def product_transaction_admitted(session: Session) -> bool:
    transaction = session.get_transaction()
    return (
        transaction is not None
        and transaction.is_active
        and session.is_active
        and session.info.get(_KEY) is transaction
    )


def admit_product_transaction(session: Session) -> None:
    """Require one successful full check before product mutation in this UoW."""
    connection = session.connection()
    transaction = session.get_transaction()
    if transaction is None or not transaction.is_active or not session.is_active:
        raise ValueError("Product catalog requires an active transaction.")
    if session.info.get(_KEY) is transaction:
        return
    admit_product_execution_catalog(connection)
    if not session.info.get(_HOOK):
        event.listen(session, "after_soft_rollback", _invalidate)
        session.info[_HOOK] = True
    session.info[_KEY] = transaction
