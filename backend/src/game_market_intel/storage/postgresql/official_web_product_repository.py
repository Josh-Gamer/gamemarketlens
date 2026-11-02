"""Typed private call that commits source/day/shared money in one SQL command.

No UoW or runtime route exposes this candidate. Its caller owns admission and
the outer commit. HTTP may start only after the acknowledged transaction commits.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.official_web_collection import (
    WebJournalAction,
    checked_record,
)


@dataclass(frozen=True, slots=True)
class WebProductCommit:
    journal: OfficialWebCollectionRecord
    attempt: ProductAttempt
    product_revision: int


class InternalOfficialWebProductRepository:
    _command = text(
        "SELECT gmi.official_web_product_command_internal("
        ":owner,:product_revision,:before,:after,"
        ":journal_revision,:action,:content)"
    )

    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session = session
        self._owner = owner
        self._active = assert_active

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
        transaction = self._session.get_transaction()
        try:
            if (
                transaction is None
                or not transaction.is_active
                or not self._session.is_active
                or before.owner_user_id != self._owner
                or type(product_revision) is not int
                or not 1 <= product_revision < 64
                or (action is None) != (journal.revision == 1)
            ):
                raise ValueError("Web product transaction binding unavailable.")
            checked = checked_record(canonical(journal), journal.binding)
            after = apply_official_web_journal(
                before, checked, policy_sha256=policy_sha256, now=now
            )
            if after == before:
                raise ValueError("Caller must query an already projected journal.")
            self._session.execute(text("SET LOCAL statement_timeout='5s'"))
            self._session.execute(text("SET LOCAL lock_timeout='1s'"))
            raw = risk_command(
                self._session,
                self._command,
                dict(
                    owner=self._owner,
                    product_revision=product_revision,
                    before=canonical(before),
                    after=canonical(after),
                    journal_revision=checked.revision - 1,
                    action=action or "register",
                    content=canonical(checked),
                ),
            )
            self._active()
            received = checked_record(raw, checked.binding)
            if received != checked:
                raise ValueError("Web product acknowledgement differs.")
            return WebProductCommit(received, after, product_revision + 1)
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
