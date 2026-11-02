"""Private adapter for committed web-money custody and coherent readback.

This candidate is not granted to the runtime or installed on the application UoW.
Its owner must supply a transaction with the reviewed internal table authority.
No method commits, grants dispatch authority or substitutes provider usage for a
verified money receipt.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.official_web_collection import checked_record

_READ = text(
    "SELECT r.content AS journal,d.state AS attempt,d.revision,"
    "m.content AS evidence,m.retained_xid<>pg_current_xact_id() AS committed "
    "FROM gmi.official_web_collection_records r "
    "JOIN gmi.daily_product_attempts d ON d.owner_user_id=r.owner_user_id "
    "AND d.attempt_id=r.attempt_id "
    "JOIN gmi.official_web_money_receipts m ON m.operation_id=r.operation_id "
    "AND m.owner_user_id=r.owner_user_id AND m.binding_sha256=r.binding_sha256 "
    "WHERE r.owner_user_id=:owner AND r.operation_id=:operation "
    "AND r.binding_sha256=:binding"
)


@dataclass(frozen=True, slots=True, repr=False)
class WebMoneySnapshot:
    journal: OfficialWebCollectionRecord
    attempt: ProductAttempt
    product_revision: int
    evidence: WebMoneyEvidence

    @property
    def posted(self) -> bool:
        return self.journal.money == self.evidence


def checked_money(
    raw: object, binding: OfficialWebCollectionBinding
) -> WebMoneyEvidence:
    try:
        if not isinstance(raw, (bytes, memoryview)) or not 0 < len(raw) <= 2048:
            raise ValueError("Verified web money bytes unavailable.")
        content = bytes(raw)
        value = WebMoneyEvidence.model_validate_json(content)
        if value.binding_sha256 != binding.sha256 or canonical(value) != content:
            raise ValueError("Verified web money differs from its original call.")
        return value
    except (TypeError, ValueError):
        raise ResearchCostUnavailable() from None


class InternalOfficialWebMoneyRepository:
    _read_statement = _READ
    _retain_statement = text(
        "SELECT gmi.retain_official_web_money_internal("
        ":owner,:operation,:binding,:content)"
    )

    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def _prepare(
        self, binding: OfficialWebCollectionBinding
    ) -> OfficialWebCollectionBinding:
        self._active()
        transaction = self._session.get_transaction()
        try:
            checked = OfficialWebCollectionBinding.model_validate_json(
                canonical(binding)
            )
            if (
                checked.owner_user_id != self._owner
                or transaction is None
                or not transaction.is_active
                or not self._session.is_active
            ):
                raise ValueError("Web money transaction binding unavailable.")
        except (TypeError, ValueError):
            raise ResearchCostUnavailable() from None
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        return checked

    def retain(
        self, binding: OfficialWebCollectionBinding, evidence: WebMoneyEvidence
    ) -> WebMoneyEvidence:
        checked = self._prepare(binding)
        expected = checked_money(canonical(evidence), checked)
        raw = risk_command(
            self._session,
            self._retain_statement,
            dict(
                owner=self._owner,
                operation=checked.operation_id,
                binding=checked.sha256,
                content=canonical(expected),
            ),
        )
        self._active()
        received = checked_money(raw, checked)
        if received != expected:
            raise ResearchCostUnavailable()
        return received

    def read(self, binding: OfficialWebCollectionBinding) -> WebMoneySnapshot:
        checked = self._prepare(binding)
        row = (
            self._session.execute(
                self._read_statement,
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
                or row["committed"] is not True
                or type(row["revision"]) is not int
                or not 1 <= row["revision"] <= 64
                or type(row["attempt"]) is not dict
            ):
                raise ValueError("Committed web money readback unavailable.")
            journal = checked_record(row["journal"], checked)
            evidence = checked_money(row["evidence"], checked)
            attempt = ProductAttempt.model_validate_json(
                json.dumps(row["attempt"], allow_nan=False)
            )
            if (
                journal.dispatched_at is None
                or evidence.verified_at < journal.dispatched_at
                or journal.money not in (None, evidence)
                or apply_official_web_journal(
                    attempt,
                    journal,
                    policy_sha256=checked.policy_sha256,
                    now=max(attempt.created_at, journal.updated_at),
                )
                != attempt
            ):
                raise ValueError("Web money and product projection differ.")
            return WebMoneySnapshot(journal, attempt, row["revision"], evidence)
        except (TypeError, ValueError, KeyError):
            raise ResearchCostUnavailable() from None
