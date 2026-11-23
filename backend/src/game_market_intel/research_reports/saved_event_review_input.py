"""Verify the inputs for a single supplemental review of a saved report."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.event_evidence import (
    RetainedEventExcerpt,
    event_prompt_names,
)
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.news_events import build_event_input
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.news_review import (
    NewsEventDraft,
    NewsRoleReceipt,
    event_review_input,
)
from game_market_intel.research_reports.providers.openai_provider import _load_prompt
from game_market_intel.research_reports.strategy_contract import (
    Hash,
    fingerprint,
)
from game_market_intel.sources.itad_projection import Closed


class SavedEventReviewGrant(Closed):
    """Immutable identifiers supplied by storage after owner authorization."""

    operation_id: UUID
    owner_user_id: UUID
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    original_sha256: Hash
    source_request_id: UUID
    prior_binding_sha256: Hash
    draft_response_id: str = Field(pattern=r"^resp_[A-Za-z0-9_-]{1,160}$")
    draft_request_sha256: Hash
    expected_request_sha256: Hash
    review_text_sha256: Hash
    review_manifest_sha256: Hash
    candidate_count: int = Field(ge=1, le=20)

    def recover_draft(
        self,
        *,
        owner: UUID,
        report_id: str,
        original: bytes,
        prior: NewsModelBinding,
        records: tuple[RetainedEventExcerpt, ...],
        draft_response: object,
        now: datetime,
    ) -> tuple[NewsEventDraft, NewsRoleReceipt]:
        """Require both the historic researcher receipt and current retained input."""
        if (
            owner != self.owner_user_id
            or report_id != self.report_id
            or hashlib.sha256(original).hexdigest() != self.original_sha256
            or prior.owner_user_id != owner
            or prior.attempt_id != self.source_request_id
            or prior.sha256 != self.prior_binding_sha256
            or prior.version != "news-model-binding-v3"
            or self.operation_id in {prior.operation_id, self.source_request_id}
            or not self.operation_id.int
        ):
            raise ValueError("Supplemental review differs from the granted report.")
        binding = ModelRequestBinding(
            operation_id=prior.operation_id,
            stage="extraction",
            model=prior.cost.model,
            request_sha256=self.draft_request_sha256,
        )
        observation = bound_observation(
            binding, draft_response, response_id=self.draft_response_id
        )
        if (
            observation is None
            or observation.status != "completed"
            or not isinstance(draft_response, dict)
        ):
            raise ValueError(
                "Stored draft response lacks matching completed execution."
            )
        output = draft_response.get("output")
        if not isinstance(output, list):
            raise ValueError("Stored draft response has no message.")
        messages = [
            item
            for item in output
            if isinstance(item, dict) and item.get("type") == "message"
        ]
        if (
            len(messages) != 1
            or messages[0].get("status") != "completed"
            or messages[0].get("role") != "assistant"
        ):
            raise ValueError("Stored draft response has no unique completed message.")
        parts = messages[0].get("content")
        if (
            not isinstance(parts, list)
            or len(parts) != 1
            or not isinstance(parts[0], dict)
            or parts[0].get("type") != "output_text"
            or not isinstance(parts[0].get("text"), str)
        ):
            raise ValueError("Stored draft text is unavailable.")
        draft = NewsEventDraft.model_validate_json(parts[0]["text"])
        ordered = tuple(sorted(records, key=lambda r: r.sha256))
        if fingerprint(
            [r.model_dump(mode="json") for r in ordered]
        ) != prior.records_sha256 or any(not row.use.model_text for row in ordered):
            raise ValueError("Retained evidence differs from the prior operation.")
        prompts = tuple(
            hashlib.sha256(_load_prompt(name).encode()).hexdigest()
            for name in event_prompt_names(ordered, semantic=True)
        )
        if prompts != (prior.research_prompt_sha256, prior.review_prompt_sha256):
            raise ValueError("Event instructions differ from the prior operation.")
        visible = build_event_input(
            ordered,
            owner_user_id=str(owner),
            product_request_id=str(prior.attempt_id),
            synthetic=prior.cost.synthetic,
            subjects=prior.subjects,
            now=now,
        )
        reviewed = event_review_input(
            ordered,
            draft,
            owner_user_id=str(owner),
            product_request_id=str(prior.attempt_id),
            synthetic=prior.cost.synthetic,
            subjects=prior.subjects,
            now=now,
        )
        text = json.dumps(reviewed, ensure_ascii=False, separators=(",", ":")).encode()
        mapping = reviewed["required_event_records"]
        if (
            not isinstance(mapping, dict)
            or len(mapping) != self.candidate_count
            or fingerprint(reviewed) != self.review_manifest_sha256
            or hashlib.sha256(text).hexdigest() != self.review_text_sha256
        ):
            raise ValueError("Reconstructed review differs from the authorized input.")
        return draft, NewsRoleReceipt(
            version="news-agents-v3",
            role="events_researcher",
            input_sha256=fingerprint(visible),
            output_sha256=fingerprint(draft.model_dump(mode="json")),
            evidence_ids=tuple(row.evidence_id for row in ordered),
        )
