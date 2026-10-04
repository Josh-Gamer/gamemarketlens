"""Bounded revision metadata; no report content or credentials."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.report_language import TranslationVersion
from game_market_intel.sources.itad_projection import Closed

type TranslationMode = Literal["add", "retry", "retranslate"]


class TranslationRevision(Closed):
    revision_id: UUID
    created_at: datetime
    completed_at: datetime
    coverage: Literal["complete", "partial"]
    version: TranslationVersion

    _utc = field_validator("created_at", "completed_at")(utc)

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.completed_at < self.created_at or self.revision_id.int == 0:
            raise ValueError("Translation revision metadata is inconsistent.")
        return self
