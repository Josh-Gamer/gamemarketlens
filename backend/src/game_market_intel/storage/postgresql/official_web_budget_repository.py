"""Original-proof assessment facade; no collection or invoice-posting authority."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
    checked_record,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
    WebProductCommit,
)


@dataclass(frozen=True, slots=True)
class WebBudgetSnapshot:
    state: WebProductCommit
    pending_money: bool


class PostgresqlOfficialWebBudgetRepository(InternalOfficialWebProductRepository):
    _command = text(
        "SELECT gmi.complete_official_web_budget("
        ":owner,:product_revision,:before,:after,:journal_revision,:content)"
    )
    _read = text(
        "SELECT * FROM gmi.read_official_web_budget(:owner,:operation,:binding)"
    )

    def read(self, binding: OfficialWebCollectionBinding) -> WebBudgetSnapshot:
        self._active()
        transaction = self._session.get_transaction()
        checked = OfficialWebCollectionBinding.model_validate_json(canonical(binding))
        if (
            checked.owner_user_id != self._owner
            or transaction is None
            or not transaction.is_active
            or not self._session.is_active
        ):
            raise ResearchCostUnavailable()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        row = (
            self._session.execute(
                self._read,
                dict(
                    owner=self._owner,
                    operation=checked.operation_id,
                    binding=checked.sha256,
                ),
            )
            .mappings()
            .one_or_none()
        )
        self._active()
        try:
            if (
                row is None
                or type(row["revision"]) is not int
                or not 1 <= row["revision"] <= 64
                or type(row["attempt"]) is not dict
                or type(row["pending_money"]) is not bool
            ):
                raise ValueError("Original budget state unavailable.")
            journal = checked_record(row["journal"], checked)
            attempt = ProductAttempt.model_validate_json(
                json.dumps(row["attempt"], allow_nan=False)
            )
            if (
                journal.dispatched_at is None
                or apply_official_web_journal(
                    attempt,
                    journal,
                    policy_sha256=checked.policy_sha256,
                    now=max(attempt.created_at, journal.updated_at),
                )
                != attempt
            ):
                raise ValueError("Budget journal and product projection differ.")
            return WebBudgetSnapshot(
                WebProductCommit(journal, attempt, row["revision"]),
                row["pending_money"],
            )
        except (TypeError, ValueError, KeyError):
            raise ResearchCostUnavailable() from None

    def write(
        self,
        before: ProductAttempt,
        product_revision: int,
        journal: OfficialWebCollectionRecord,
        *,
        action: WebJournalAction | None,
        policy_sha256: str,
        now: datetime,
    ) -> WebProductCommit:
        self._active()
        if action != "assessment":
            raise ResearchCostUnavailable()
        return super().write(
            before,
            product_revision,
            journal,
            action=action,
            policy_sha256=policy_sha256,
            now=now,
        )
