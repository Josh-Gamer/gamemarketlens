"""Owner-scoped saved event continuation. All writes belong to the caller's UoW."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from pydantic import Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_abandonment import ModelRequestAbandonment
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)
from game_market_intel.research_reports.saved_event_review_version import (
    SavedEventReviewVersion,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed


class SavedReviewState(Closed):
    grant: SavedEventReviewGrant
    run_id: UUID
    prior: NewsModelBinding
    policy_sha256: Hash
    policy: ResearchCostPolicy
    web: tuple[OfficialWebCollectionRecord, ...] = Field(max_length=2)
    original_attempt: ProductAttempt
    deadline: datetime
    revoked_at: datetime | None
    request: ModelRequestBinding | None
    registered_at: datetime | None
    invoked_at: datetime | None
    receipt: ModelExecutionObservation | None
    actual_units: int | None = Field(ge=0, le=242_788_000)
    billing: dict[str, object] | None
    published_sha256: Hash | None
    output_sha256: Hash | None
    abandonment: ModelRequestAbandonment | None

    def require_open(self, now: datetime) -> None:
        if (
            self.revoked_at is not None
            or self.abandonment is not None
            or now >= self.deadline
        ):
            raise ResearchCostUnavailable()


class PostgresqlSavedEventReviewRepository:
    def __init__(
        self, session: Session, owner: UUID, check: Callable[[], None]
    ) -> None:
        self.session, self.owner, self.check = session, owner, check

    def read(self, report_id: str) -> SavedReviewState | None:
        self.check()
        value = self.session.scalar(
            text("SELECT gmi.read_saved_event_review_input(:owner,:report)"),
            {"owner": self.owner, "report": report_id},
        )
        if value is None:
            return None
        state = SavedReviewState.model_validate_json(json.dumps(value))
        if (
            state.grant.owner_user_id != self.owner
            or state.grant.report_id != report_id
        ):
            raise ResearchCostUnavailable()
        return state

    def status(self, report_id: str) -> str | None:
        self.check()
        result = self.session.scalar(
            text("SELECT gmi.read_saved_event_review_status(:owner,:report)"),
            {"owner": self.owner, "report": report_id},
        )
        if result not in {
            None,
            "available",
            "registered",
            "settled",
            "published",
            "closed",
            "not_run",
        }:
            raise ResearchCostUnavailable()
        return str(result) if result is not None else None

    def version(self, report_id: str) -> SavedEventReviewVersion | None:
        self.check()
        value = self.session.scalar(
            text("SELECT gmi.read_saved_event_review_version(:owner,:report)"),
            {"owner": self.owner, "report": report_id},
        )
        if value is None:
            return None
        saved = SavedEventReviewVersion.model_validate_json(bytes(value))
        if (
            saved.grant.owner_user_id != self.owner
            or saved.grant.report_id != report_id
        ):
            raise ResearchCostUnavailable()
        return saved

    def admit(self, grant: SavedEventReviewGrant, request: ModelRequestBinding) -> None:
        self.check()
        if (
            grant.owner_user_id != self.owner
            or request.operation_id != grant.operation_id
            or request.request_sha256 != grant.expected_request_sha256
            or request.stage != "synthesis"
        ):
            raise ResearchCostUnavailable()
        accepted = self.session.scalar(
            text(
                "SELECT gmi.admit_saved_event_review(:owner,:report,:op,"
                "CAST(:request AS jsonb))"
            ),
            {
                "owner": self.owner,
                "report": grant.report_id,
                "op": grant.operation_id,
                "request": request.model_dump_json(),
            },
        )
        if accepted is not True:
            raise ResearchCostUnavailable()

    def record(self, operation: UUID, action: str, value: object) -> None:
        self.check()
        accepted = self.session.scalar(
            text(
                "SELECT gmi.record_saved_event_review(:owner,:op,:action,"
                "CAST(:value AS jsonb))"
            ),
            {
                "owner": self.owner,
                "op": operation,
                "action": action,
                "value": json.dumps(value, allow_nan=False),
            },
        )
        if type(accepted) is not bool or (not accepted and action != "settle"):
            raise ResearchCostUnavailable()

    def publish(self, version: SavedEventReviewVersion) -> None:
        self.check()
        if version.grant.owner_user_id != self.owner:
            raise ResearchCostUnavailable()
        digest = self.session.scalar(
            text("SELECT gmi.publish_saved_event_review(:owner,:op,:payload)"),
            {
                "owner": self.owner,
                "op": version.grant.operation_id,
                "payload": version.to_bytes(),
            },
        )
        if digest != version.sha256:
            raise ResearchCostUnavailable()
