"""Registered-call adapter: no registration or money/credit settlement."""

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
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
    WebProductCommit,
)


class PostgresqlOfficialWebCollectionRepository(InternalOfficialWebProductRepository):
    _command = text(
        "SELECT gmi.command_official_web_collection("
        ":owner,:product_revision,:before,:after,:journal_revision,:action,:content)"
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
        if action not in {"dispatch", "observe", "project", "fail", "release"}:
            raise ResearchCostUnavailable()
        return super().write(
            before,
            product_revision,
            journal,
            action=action,
            policy_sha256=policy_sha256,
            now=now,
        )
