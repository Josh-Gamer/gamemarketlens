"""Delayed usage posting and independent product-ledger readback.

Uses the lookup's completion capability only. No execution proof is recreated,
no provider request is made and actual unknown USD is never converted to zero.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    WebBudgetSnapshot,
)
from game_market_intel.storage.postgresql.official_web_collection import checked_record
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)
from game_market_intel.storage.postgresql.official_web_wait_store import (
    PostgresqlOfficialWebWaitStore,
)


class PostgresqlOfficialWebWaitFeeStore:
    def __init__(self, store: PostgresqlOfficialWebWaitStore) -> None:
        self._store = store

    def __repr__(self) -> str:
        return "PostgresqlOfficialWebWaitFeeStore()"

    @staticmethod
    def _original(
        claim: WebAccountingClaim, operation: UUID
    ) -> OfficialWebCollectionRecord:
        checked = WebAccountingClaim.model_validate_json(canonical(claim))
        found = tuple(
            row for row in checked.journals if row.binding.operation_id == operation
        )
        if len(found) != 1:
            raise PersistenceValidationError()
        return found[0]

    def read(self, claim: WebAccountingClaim, operation: UUID) -> WebBudgetSnapshot:
        original = self._original(claim, operation)
        with self._store.transaction(claim.wait.owner_user_id) as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT * FROM gmi.read_official_web_wait_accounting("
                        ":o,:l,:w,:op)"
                    ),
                    dict(
                        o=claim.wait.owner_user_id,
                        l=claim.lookup.lookup_id,
                        w=claim.lookup.worker_id,
                        op=operation,
                    ),
                )
                .mappings()
                .one_or_none()
            )
            if (
                row is None
                or type(row["revision"]) is not int
                or not 1 <= row["revision"] <= 64
                or type(row["attempt"]) is not dict
                or type(row["pending_money"]) is not bool
            ):
                raise PersistenceValidationError()
            journal = checked_record(row["journal"], original.binding)
            attempt = ProductAttempt.model_validate_json(
                json.dumps(row["attempt"], allow_nan=False)
            )
            if (
                journal.dispatched_at is None
                or apply_official_web_journal(
                    attempt,
                    journal,
                    policy_sha256=original.binding.policy_sha256,
                    now=max(attempt.created_at, journal.updated_at),
                )
                != attempt
            ):
                raise PersistenceValidationError()
            result = WebBudgetSnapshot(
                WebProductCommit(journal, attempt, row["revision"]),
                row["pending_money"],
            )
        return result

    def post(
        self,
        claim: WebAccountingClaim,
        before: WebProductCommit,
        journal: OfficialWebCollectionRecord,
        *,
        action: Literal["credits", "assessment"],
        now: datetime,
    ) -> WebProductCommit:
        original = self._original(claim, journal.binding.operation_id)
        if (
            action not in {"credits", "assessment"}
            or before.journal.binding != original.binding
            or journal.binding != original.binding
            or before.attempt.owner_user_id != claim.wait.owner_user_id
            or before.attempt.attempt_id != claim.wait.request_id
            or type(before.product_revision) is not int
            or not 1 <= before.product_revision < 64
            or journal.revision != before.journal.revision + 1
        ):
            raise PersistenceValidationError()
        checked = checked_record(canonical(journal), original.binding)
        after = apply_official_web_journal(
            before.attempt,
            checked,
            policy_sha256=original.binding.policy_sha256,
            now=now,
        )
        if after == before.attempt:
            raise PersistenceValidationError()
        statement = (
            "SELECT gmi.complete_official_web_wait_credits(:o,:l,:w,:pr,:b,:a,:jr,:c)"
            if action == "credits"
            else "SELECT gmi.complete_official_web_wait_budget("
            ":o,:l,:w,:pr,:b,:a,:jr,:c)"
        )
        with self._store.transaction(claim.wait.owner_user_id) as connection:
            raw = connection.scalar(
                text(statement),
                dict(
                    o=claim.wait.owner_user_id,
                    l=claim.lookup.lookup_id,
                    w=claim.lookup.worker_id,
                    pr=before.product_revision,
                    b=canonical(before.attempt),
                    a=canonical(after),
                    jr=before.journal.revision,
                    c=canonical(checked),
                ),
            )
            received = checked_record(raw, checked.binding)
            if received != checked:
                raise PersistenceValidationError()
            result = WebProductCommit(received, after, before.product_revision + 1)
        return result
