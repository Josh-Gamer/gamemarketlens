"""Restricted original-proof completion adapters; no fresh-call admission."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.official_web_money_repository import (
    InternalOfficialWebMoneyRepository,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
    WebProductCommit,
)


class PostgresqlOfficialWebMoneyRepository(InternalOfficialWebMoneyRepository):
    _read_statement = text(
        "SELECT * FROM gmi.read_official_web_money(:owner,:operation,:binding)"
    )
    _retain_statement = text(
        "SELECT gmi.retain_official_web_money(:owner,:operation,:binding,:content)"
    )


class PostgresqlOfficialWebCompletionRepository(InternalOfficialWebProductRepository):
    _command = text(
        "SELECT gmi.complete_official_web_money("
        ":owner,:product_revision,:before,:after,:journal_revision,:content)"
    )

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
        if action != "money":
            raise ResearchCostUnavailable()
        return super().write(
            before,
            product_revision,
            journal,
            action=action,
            policy_sha256=policy_sha256,
            now=now,
        )
