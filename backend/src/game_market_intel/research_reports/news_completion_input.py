"""Checked C completion input, not a persisted artifact or dispatch permit."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.event_evidence import (
    MAX_EVENT_RECORDS,
    RetainedEventExcerpt,
    require_event_inventory,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.news_evidence import RetainedNewsExcerpt
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.saved_news import NewsModelCompletion
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.itad_projection import Closed

Units = Annotated[int, Field(strict=True, ge=0)]


class NewsCompletionInput(Closed):
    """Capture through current worker authority, then validate outside SQL locks.

    Public construction is not storage authority. Publication must independently
    recapture these exact records and seal the validated artifact in one commit.
    Neither this input nor its completion value counts a successful report.
    """

    version: Literal["news-completion-input-v1", "news-completion-input-v2"] = (
        "news-completion-input-v1"
    )
    binding: NewsModelBinding
    records: tuple[RetainedEventExcerpt, ...] = Field(
        min_length=1, max_length=MAX_EVENT_RECORDS
    )
    attempt: ProductAttempt
    observations: tuple[ModelExecutionObservation, ModelExecutionObservation]
    spent_usd_nano: tuple[Units, Units]
    closed_at: datetime
    captured_at: datetime
    _utc = field_validator("closed_at", "captured_at")(utc)

    @model_validator(mode="after")
    def exact_completed_pair(self) -> Self:
        binding, attempt = self.binding, self.attempt
        require_event_inventory(self.records)
        if (self.version == "news-completion-input-v2") != (
            binding.version in {"news-model-binding-v2", "news-model-binding-v3"}
        ) or (
            self.version == "news-completion-input-v1"
            and any(not isinstance(row, RetainedNewsExcerpt) for row in self.records)
        ):
            raise ValueError("News completion version differs from its owned input.")
        if (
            not binding.created_at <= self.closed_at <= self.captured_at
            or self.captured_at >= binding.deadline_at
            or (attempt.owner_user_id, attempt.attempt_id, attempt.request_sha256)
            != (binding.owner_user_id, binding.attempt_id, binding.request_sha256)
            or attempt.original is None
            or attempt.news_absence is not None
            or attempt.result is not None
            or attempt.closed_at is not None
            or len({row.sha256 for row in self.records}) != len(self.records)
            or self.records != tuple(sorted(self.records, key=lambda row: row.sha256))
            or fingerprint([row.model_dump(mode="json") for row in self.records])
            != binding.records_sha256
        ):
            raise ValueError("News completion differs from its original request/input.")
        for record in self.records:
            record.require_retained(str(binding.owner_user_id), self.captured_at)
            if (
                not record.use.model_text
                or record.use.product_request_id != str(binding.attempt_id)
                or record.use.synthetic != binding.cost.synthetic
            ):
                raise ValueError("News completion input permission differs.")
        # Validate response status, exact stage/order/model/operation and fee bounds.
        NewsModelCompletion(
            binding=binding,
            observations=self.observations,
            artifact_sha256="0" * 64,
            spent_usd_nano=self.spent_usd_nano,
            completed_at=self.captured_at,
        )
        charges = tuple(
            row
            for row in attempt.stages
            if row.stage in {"news_research", "news_review"}
        )
        if tuple(row.stage for row in charges) != ("news_research", "news_review"):
            raise ValueError("News completion daily stage pair is missing.")
        for charge, observation, spent in zip(
            charges, self.observations, self.spent_usd_nano, strict=True
        ):
            if (
                charge.state != "settled"
                or charge.execution is None
                or charge.execution.kind != "news"
                or charge.execution.request != observation.binding
                or charge.cost_policy != binding.cost
                or charge.actual_units != spent
                or charge.claimed_at is None
                or charge.settled_at is None
                or not binding.created_at
                <= charge.claimed_at
                <= charge.settled_at
                <= self.closed_at
            ):
                raise ValueError("News completion lacks exact daily settlement.")
        if any(
            row.state
            != ("settled" if row.stage in {"extraction", "synthesis"} else "planned")
            for row in attempt.stages
            if row.stage not in {"news_research", "news_review"}
        ):
            raise ValueError("News completion parent or later stage differs.")
        return self

    def complete(self, artifact: NewsEventArtifact) -> NewsModelCompletion:
        """Bind already validated output; do not save or infer missing results."""
        captured = self.model_validate_json(self.model_dump_json())
        artifact = NewsEventArtifact.model_validate_json(artifact.model_dump_json())
        binding = captured.binding
        if (
            artifact.analysis_id != "news-" + binding.operation_id.hex
            or artifact.owner_user_id != str(binding.owner_user_id)
            or artifact.product_request_id != str(binding.attempt_id)
            or artifact.synthetic != binding.cost.synthetic
            or artifact.records != captured.records
            or artifact.subjects != binding.subjects
            or not binding.created_at <= artifact.generated_at <= captured.closed_at
        ):
            raise ValueError("News artifact differs from the captured completion.")
        return NewsModelCompletion(
            binding=binding,
            observations=captured.observations,
            artifact_sha256=fingerprint(artifact.model_dump(mode="json")),
            spent_usd_nano=captured.spent_usd_nano,
            completed_at=captured.captured_at,
        )
