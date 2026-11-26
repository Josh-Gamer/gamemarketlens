"""Fresh owned registration through the restricted SQL entry point.

The outer UoW owns commit. A returned value is not HTTP dispatch authority;
registered collection, verified money and credits use their separate facades.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import text

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
    WebProductCommit,
)


class PostgresqlOfficialWebRegistrationRepository(InternalOfficialWebProductRepository):
    _command = text(
        "SELECT gmi.register_official_web_collection("
        ":owner,:product_revision,:before,:after,:content)"
    )

    def revision_for(self, expected: ProductAttempt) -> int:
        """Read the expected revision under the row policy's shared session guard."""
        self._active()
        transaction = self._session.get_transaction()
        if (
            expected.owner_user_id != self._owner
            or transaction is None
            or not transaction.is_active
            or not self._session.is_active
        ):
            raise ResearchCostUnavailable()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        raw = risk_command(
            self._session,
            text(
                "SELECT (SELECT jsonb_build_object('revision',revision,'state',state) "
                "FROM gmi.daily_product_attempts "
                "WHERE owner_user_id=:owner AND attempt_id=:attempt)"
            ),
            dict(owner=self._owner, attempt=expected.attempt_id),
        )
        self._active()
        try:
            if (
                type(raw) is not dict
                or set(raw) != {"revision", "state"}
                or type(raw["revision"]) is not int
                or not 1 <= raw["revision"] < 64
                or ProductAttempt.model_validate_json(json.dumps(raw["state"]))
                != expected
            ):
                raise ValueError("Fresh web product snapshot differs.")
            return int(raw["revision"])
        except (TypeError, ValueError):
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
        if action is not None:
            raise ResearchCostUnavailable()
        return super().write(
            before,
            product_revision,
            journal,
            action=None,
            policy_sha256=policy_sha256,
            now=now,
        )
