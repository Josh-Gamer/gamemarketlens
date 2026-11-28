"""Short authenticated transactions for the fixed independent reviewer experiment."""

import json
from collections.abc import Callable
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.quality_review_manifest import (
    POLICY_SHA256,
    ReviewCase,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)


class StudyClaim(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    state: Literal[
        "reserved",
        "dispatch",
        "already_invoked",
        "unknown_dispatch",
        "bound",
        "settled",
        "closed",
    ]
    deadline: datetime
    response_id: str | None = Field(
        default=None, pattern=r"^resp_[A-Za-z0-9_-]{1,160}$"
    )


class PostgresqlQualityStudy:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def policy(self) -> ResearchCostPolicy:
        return self._fixed_policy(38, POLICY_SHA256)

    def _fixed_policy(self, revision: int, digest: str) -> ResearchCostPolicy:
        return self.fixed_research_policy(revision, digest).strategy_cost

    def fixed_research_policy(
        self, revision: int, digest: str
    ) -> UniformResearchPolicy:
        self._active()
        raw = self._session.scalar(
            text("SELECT gmi.read_uniform_research_policy(:owner)"),
            {"owner": self._owner},
        )
        if type(raw) is not bytes or not 1 <= len(raw) <= 65536:
            raise ValueError("Review pricing unavailable.")
        policy = UniformResearchPolicy.model_validate_json(raw)
        if policy.revision != revision or policy.sha256 != digest:
            raise ValueError("Review pricing differs from the fixed batch.")
        return policy

    def claim(self, case: ReviewCase, confirmation: UUID | None) -> StudyClaim:
        self._active()
        row = self._session.scalar(
            text("SELECT gmi.quality_study_claim(:owner,:operation,:digest,:ticket)"),
            dict(
                owner=self._owner,
                operation=case.operation,
                digest=case.request_sha256,
                ticket=confirmation,
            ),
        )
        return StudyClaim.model_validate_json(json.dumps(row, allow_nan=False))

    def record(
        self, obs: ModelExecutionObservation, billing: dict[str, object] | None
    ) -> None:
        self._active()
        binding = obs.binding
        projected = {
            "operation": str(binding.operation_id),
            "model": binding.model,
            "request_sha256": binding.request_sha256,
            "response_id": obs.response_id,
            "response_sha256": obs.response_sha256,
            "status": obs.status,
        }
        saved = self._session.scalar(
            text(
                "SELECT gmi.quality_study_receipt(:owner,:op,"
                "CAST(:obs AS jsonb),CAST(:billing AS jsonb))"
            ),
            dict(
                owner=self._owner,
                op=binding.operation_id,
                obs=json.dumps(projected),
                billing=json.dumps(billing, allow_nan=False)
                if billing is not None
                else None,
            ),
        )
        if type(saved) is not bool:
            raise ValueError("Study receipt commit could not be confirmed.")
