"""Owner/session-bound translation storage; the caller owns every transaction."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.report_language import (
    PRESENTATION_VERSION,
    TranslationVersion,
)
from game_market_intel.research_reports.report_translation_record import (
    SavedReportTranslation,
    TranslationBinding,
)
from game_market_intel.research_reports.translation_attempt import TranslationAttempt
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)

type TranslationAction = Literal[
    "reserve", "dispatch", "settle", "complete", "fail", "inspect"
]


@dataclass(frozen=True, slots=True, repr=False)
class StoredTranslationAttempt:
    receipt: TranslationAttempt
    policy: ResearchCostPolicy


class PostgresqlReportTranslationRepository:
    """Stage a single command; no implicit commit, retry or external calls."""

    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def _bound(self) -> None:
        self._assert_active()
        self._session.execute(text("SET LOCAL statement_timeout = '5s'"))
        self._session.execute(text("SET LOCAL lock_timeout = '1s'"))

    def policy(self) -> ResearchCostPolicy:
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        value = self._session.execute(
            text("SELECT policy FROM gmi.report_translation_control")
        ).scalar_one()
        policy = ResearchCostPolicy.model_validate(value)
        policy.check_execution()
        if policy.translation_output is None:
            raise ResearchCostUnavailable()
        return policy

    def command(
        self,
        report_id: str,
        attempt_id: UUID | None,
        action: TranslationAction,
        *,
        binding: TranslationBinding | None = None,
        policy: ResearchCostPolicy | None = None,
        prior_attempt: UUID | None = None,
        amount: int | None = None,
        payload: bytes | None = None,
    ) -> StoredTranslationAttempt | None:
        require_report_id(report_id)
        if binding is not None and (
            binding.owner_user_id != self._owner or binding.report_id != report_id
        ):
            raise ResearchCostUnavailable()
        self._bound()
        result = self._session.execute(
            text(
                "SELECT gmi.report_translation_command(:owner,:report,:attempt,:action,"
                ":prior,CAST(:binding AS jsonb),CAST(:policy AS jsonb),"
                ":amount,:payload)"
            ),
            {
                "owner": self._owner,
                "report": report_id,
                "attempt": attempt_id,
                "action": action,
                "prior": prior_attempt,
                "binding": binding.model_dump_json() if binding is not None else None,
                "policy": policy.model_dump_json() if policy is not None else None,
                "amount": amount,
                "payload": payload,
            },
        ).scalar_one()
        if result == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        if result == {"outcome": "absent"} and action == "inspect":
            return None
        if (
            type(result) is not dict
            or result.keys() != {"outcome", "receipt", "policy"}
            or result["outcome"] != "recorded"
        ):
            raise ResearchCostUnavailable()
        receipt = TranslationAttempt.model_validate_json(json.dumps(result["receipt"]))
        returned_policy = ResearchCostPolicy.model_validate(result["policy"])
        if (
            receipt.binding.owner_user_id != self._owner
            or receipt.binding.report_id != report_id
            or (attempt_id is not None and receipt.attempt_id != attempt_id)
            or (binding is not None and receipt.binding != binding)
            or (policy is not None and returned_policy != policy)
            or returned_policy.translation_output is None
        ):
            raise ResearchCostUnavailable()
        return StoredTranslationAttempt(receipt, returned_policy)

    def read(
        self,
        binding: TranslationBinding,
        canonical: bytes,
        *,
        version: TranslationVersion = PRESENTATION_VERSION,
    ) -> SavedReportTranslation | None:
        binding.require_original(self._owner, canonical, version=version)
        self._bound()
        require_transaction_authorization(self._session, self._owner)
        payload = self._session.execute(
            text("SELECT gmi.read_report_translation(:owner,:report)"),
            {"owner": self._owner, "report": binding.report_id},
        ).scalar_one()
        if payload is None:
            return None
        return SavedReportTranslation.read_artifact(
            payload, owner=self._owner, canonical=canonical
        )
