"""Bounded C capture and saved-read validation without transient source prose."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.saved_news import (
    MAX_SAVED_NEWS_BYTES,
    NewsJournalSeal,
    NewsModelCompletion,
    SavedNewsOutcome,
)


@dataclass(frozen=True, slots=True, repr=False)
class StoredNewsSnapshot:
    """Capture under owned storage; parse the full graph outside its transaction.

    Seal, final attempt and output completion must be independently read from the
    same owned journal. This pure type neither authenticates nor proves SQL
    custody. A final-success owner must recapture and compare before releasing its
    transaction; old joint/B bytes and all fee records remain independent.
    """

    payload: bytes
    owner: UUID
    report_id: str
    context: ProductExecutionContext
    seal: NewsJournalSeal
    attempt: ProductAttempt
    model_completion: NewsModelCompletion | None

    @classmethod
    def capture(
        cls,
        payload: bytes,
        *,
        owner: UUID,
        report_id: str,
        context: ProductExecutionContext,
        seal: NewsJournalSeal,
        attempt: ProductAttempt,
        model_completion: NewsModelCompletion | None,
    ) -> StoredNewsSnapshot:
        require_report_id(report_id)
        if type(payload) is not bytes or not 0 < len(payload) <= MAX_SAVED_NEWS_BYTES:
            raise ValueError("Saved news capture exceeds its bounded byte limit.")
        value = json.loads(payload)
        if (
            not isinstance(value, dict)
            or value.get("schema_version") != "saved-news-outcome-v1"
            or value.get("owner_user_id") != str(owner)
            or value.get("attempt_id") != str(context.attempt_id)
            or value.get("request_sha256") != context.request_sha256
            or context.owner_user_id != owner
            or not isinstance(value.get("original"), dict)
            or value["original"].get("report_id") != report_id
            or hashlib.sha256(payload).hexdigest() != seal.outcome_sha256
        ):
            raise ValueError("Saved news capture has a foreign or unsealed lookup key.")
        return cls(payload, owner, report_id, context, seal, attempt, model_completion)

    def validate(self, canonical: bytes, *, now: datetime) -> SavedNewsOutcome:
        # Exact payload digest is checked again: a direct dataclass construction
        # is not a substitute for capture, and equivalent reserialization differs.
        if (
            type(self.payload) is not bytes
            or not 0 < len(self.payload) <= MAX_SAVED_NEWS_BYTES
            or hashlib.sha256(self.payload).hexdigest() != self.seal.outcome_sha256
        ):
            raise ValueError("Saved news bytes differ from their captured seal.")
        saved = SavedNewsOutcome.model_validate_json(self.payload)
        if (
            saved.owner_user_id != self.owner
            or saved.original.report_id != self.report_id
        ):
            raise ValueError("Saved news payload changed its owned routing key.")
        return saved.validate_read(
            canonical,
            context=self.context,
            seal=self.seal,
            attempt=self.attempt,
            model_completion=self.model_completion,
            now=now,
        )
