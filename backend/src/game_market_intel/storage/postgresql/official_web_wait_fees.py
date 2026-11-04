"""Fixed completion commands scoped to one independently committed Logs claim.

No session/worker impersonation, paid dispatch, money inference or write retry.
The successor catalog/SQL own current custody and original completion authority.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.event_model_input import _content_seal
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
from game_market_intel.storage.postgresql.official_web_wait_worker import (
    PostgresqlOfficialWebWaitStore,
)


class PostgresqlOfficialWebWaitFees(PostgresqlOfficialWebWaitStore):
    def __init__(
        self, engine: Engine, *, admit_catalog: Callable[[Connection], None]
    ) -> None:
        super().__init__(engine, admit_catalog=admit_catalog)

    def __repr__(self) -> str:
        return "PostgresqlOfficialWebWaitFees()"

    @staticmethod
    def _original(
        claim: WebAccountingClaim, operation: UUID
    ) -> OfficialWebCollectionRecord:
        rows = tuple(
            row for row in claim.journals if row.binding.operation_id == operation
        )
        if len(rows) != 1:
            raise PersistenceValidationError()
        return rows[0]

    @staticmethod
    def _same(
        original: OfficialWebCollectionRecord, saved: OfficialWebCollectionRecord
    ) -> None:
        excluded = {"money", "credits", "budget_assessment", "revision", "updated_at"}
        if (
            original.model_dump(exclude=excluded) != saved.model_dump(exclude=excluded)
            or saved.revision < original.revision
            or saved.updated_at < original.updated_at
            or any(
                getattr(original, key) is not None
                and getattr(original, key) != getattr(saved, key)
                for key in ("money", "credits", "budget_assessment")
            )
        ):
            raise PersistenceValidationError()

    def read(self, claim: WebAccountingClaim, operation: UUID) -> WebBudgetSnapshot:
        original = self._original(claim, operation)
        binding = original.binding
        with self._transaction(claim.wait.owner_user_id) as connection:
            row = (
                connection.execute(
                    text(
                        "SELECT * FROM gmi.read_official_web_wait_accounting("
                        ":owner,:lookup,:worker,:operation)"
                    ),
                    self._identity(claim) | {"operation": operation},
                )
                .mappings()
                .one_or_none()
            )
            if (
                row is None
                or type(row["revision"]) is not int
                or not 1 <= row["revision"] <= 64
                or type(row["pending_money"]) is not bool
                or type(row["attempt"]) is not dict
            ):
                raise PersistenceValidationError()
            journal = checked_record(row["journal"], binding)
            self._same(original, journal)
            attempt = ProductAttempt.model_validate_json(
                json.dumps(row["attempt"], allow_nan=False)
            )
            if (
                journal.dispatched_at is None
                or apply_official_web_journal(
                    attempt,
                    journal,
                    policy_sha256=binding.policy_sha256,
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
        self._same(original, before.journal)
        self._same(before.journal, journal)
        if (
            action not in {"credits", "assessment"}
            or type(before.product_revision) is not int
            or not 1 <= before.product_revision < 64
            or journal.revision != before.journal.revision + 1
            or _content_seal(journal) != _content_seal(original)
        ):
            raise PersistenceValidationError()
        after = apply_official_web_journal(
            before.attempt,
            journal,
            policy_sha256=journal.binding.policy_sha256,
            now=now,
        )
        if after == before.attempt:
            raise PersistenceValidationError()
        command = (
            "SELECT gmi.complete_official_web_wait_credits("
            ":owner,:lookup,:worker,:product_revision,:before,:after,"
            ":journal_revision,:content)"
            if action == "credits"
            else "SELECT gmi.complete_official_web_wait_budget("
            ":owner,:lookup,:worker,:product_revision,:before,:after,"
            ":journal_revision,:content)"
        )
        with self._transaction(claim.wait.owner_user_id) as connection:
            # Reuse existing bounded money-command limits, not lookup wait time.
            connection.execute(text("SET LOCAL lock_timeout='1s'"))
            connection.execute(text("SET LOCAL statement_timeout='5s'"))
            value = connection.scalar(
                text(command),
                self._identity(claim)
                | dict(
                    product_revision=before.product_revision,
                    before=canonical(before.attempt),
                    after=canonical(after),
                    journal_revision=before.journal.revision,
                    content=canonical(journal),
                ),
            )
            received = checked_record(value, journal.binding)
            if received != journal:
                raise PersistenceValidationError()
            result = WebProductCommit(received, after, before.product_revision + 1)
        return result
