"""Immutable supplementary events, separate from the closed generating job."""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.model_execution import ModelExecutionObservation
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)
from game_market_intel.research_reports.saved_events import (
    MAX_SAVED_EVENTS_BYTES,
    SavedEventWeb,
)
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed


class SavedEventReviewVersion(Closed):
    schema_version: Literal["saved-event-supplement-v1"] = "saved-event-supplement-v1"
    kind: Literal["reviewed"] = "reviewed"
    grant: SavedEventReviewGrant
    collection: NewsCollectionRun
    web: tuple[SavedEventWeb, ...] = Field(max_length=2)
    prior: NewsModelBinding
    policy: ResearchCostPolicy
    receipt: ModelExecutionObservation
    spent_units: int = Field(ge=0, le=242_788_000)
    artifact: NewsEventArtifact

    @model_validator(mode="after")
    def exact_version(self) -> Self:
        grant, prior, result = self.grant, self.prior, self.artifact
        scope = prior.scope
        if (
            prior.sha256 != grant.prior_binding_sha256
            or prior.version != "news-model-binding-v3"
            or prior.owner_user_id != grant.owner_user_id
            or prior.attempt_id != grant.source_request_id
            or grant.operation_id in {prior.operation_id, prior.attempt_id}
            or scope is None
            or self.collection.owner_user_id != prior.owner_user_id
            or self.collection.attempt_id != prior.attempt_id
            or self.collection.report_id != grant.report_id
            or self.collection.original_sha256 != grant.original_sha256
            or scope.news_collection_sha256
            != fingerprint(self.collection.model_dump(mode="json"))
            or scope.web_collection_sha256
            != tuple(sorted(page.content_sha256 for page in self.web))
            or self.receipt.status != "completed"
            or self.receipt.binding.operation_id != grant.operation_id
            or self.receipt.binding.model != self.policy.model
            or self.receipt.binding.stage != "synthesis"
            or self.receipt.binding.request_sha256 != grant.expected_request_sha256
            or self.policy.reserve("synthesis") != 242_788_000
            or self.policy.synthesis_output != 16_384
            or self.policy.model_dump(exclude={"synthesis_output"})
            != prior.cost.model_dump(exclude={"synthesis_output"})
            or result.analysis_id != f"news-{grant.operation_id.hex}"
            or result.owner_user_id != str(grant.owner_user_id)
            or result.product_request_id != str(grant.source_request_id)
            or result.synthetic != self.policy.synthetic
            or result.subjects != prior.subjects
            or result.generated_at < self.collection.updated_at
            or result.roles[1].input_sha256 != grant.review_manifest_sha256
            or len(result.review.decisions) != grant.candidate_count
            or fingerprint(
                [record.model_dump(mode="json") for record in result.records]
            )
            != prior.records_sha256
        ):
            raise ValueError(
                "Supplemental event version differs from its authorized receipts."
            )
        return self

    @property
    def context(self) -> ProductExecutionContext:
        return self.prior.context

    @property
    def completed_at(self) -> datetime:
        return self.artifact.generated_at

    def to_bytes(self) -> bytes:
        value = self.model_dump_json().encode("utf-8")
        if len(value) > MAX_SAVED_EVENTS_BYTES:
            raise ValueError(
                "Saved supplemental events exceed the retained size bound."
            )
        return value

    @property
    def sha256(self) -> Hash:
        return hashlib.sha256(self.to_bytes()).hexdigest()
