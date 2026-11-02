"""Owned capture for mixed C results; full graph validation runs outside SQL locks."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.event_absence import (
    SAVED_EVENT_RESULT,
    EventAbsenceSeal,
    SavedEventAbsence,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.saved_events import (
    MAX_SAVED_EVENTS_BYTES,
    EventJournalSeal,
    SavedEventOutcome,
)
from game_market_intel.research_reports.saved_news import NewsModelCompletion


@dataclass(frozen=True, slots=True, repr=False)
class StoredEventSnapshot:
    """Immutable bytes plus independently captured ownership and accounting.

    This type does not authenticate, install SQL, or authorize a larger database
    payload. Its caller must capture the original and ledger under the owned
    transaction, then validate the full graph before exposing retained content.
    Legacy v1 keeps its separate decoder and exact stored representation.
    """

    payload: bytes
    owner: UUID
    report_id: str
    context: ProductExecutionContext
    seal: EventJournalSeal | EventAbsenceSeal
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
        seal: EventJournalSeal | EventAbsenceSeal,
        attempt: ProductAttempt,
        model_completion: NewsModelCompletion | None,
    ) -> StoredEventSnapshot:
        require_report_id(report_id)
        if type(payload) is not bytes or not 0 < len(payload) <= MAX_SAVED_EVENTS_BYTES:
            raise ValueError("Saved event capture exceeds its bounded byte limit.")
        value = json.loads(payload)
        collection = value.get("collection") if isinstance(value, dict) else None
        binding = collection.get("binding") if isinstance(collection, dict) else None
        original = binding.get("original") if isinstance(binding, dict) else None
        if isinstance(seal, EventJournalSeal):
            sealed_context = ProductExecutionContext(
                seal.owner_user_id, seal.attempt_id, seal.request_sha256
            )
            sealed_original = seal.original
            kind = "reviewed"
            completion_matches = model_completion is not None
        else:
            sealed_context = seal.proof.scope.context
            sealed_original = seal.proof.original
            kind = "no_evidence"
            completion_matches = model_completion is None
        if (
            not isinstance(value, dict)
            or value.get("schema_version") != "saved-news-outcome-v2"
            or value.get("kind") != kind
            or not isinstance(collection, dict)
            or collection.get("owner_user_id") != str(owner)
            or collection.get("attempt_id") != str(context.attempt_id)
            or collection.get("request_sha256") != context.request_sha256
            or context.owner_user_id != owner
            or sealed_context != context
            or sealed_original.report_id != report_id
            or not isinstance(original, dict)
            or original.get("report_id") != report_id
            or hashlib.sha256(payload).hexdigest() != seal.outcome_sha256
            or not completion_matches
        ):
            raise ValueError(
                "Saved event capture has a foreign or unsealed lookup key."
            )
        return cls(payload, owner, report_id, context, seal, attempt, model_completion)

    def validate(
        self, canonical: bytes, *, now: datetime
    ) -> SavedEventOutcome | SavedEventAbsence:
        # Direct dataclass construction and equivalent JSON reserialization do
        # not substitute for the exact sealed bytes and owned capture checks.
        self.capture(
            self.payload,
            owner=self.owner,
            report_id=self.report_id,
            context=self.context,
            seal=self.seal,
            attempt=self.attempt,
            model_completion=self.model_completion,
        )
        saved = SAVED_EVENT_RESULT.validate_json(self.payload)
        if isinstance(saved, SavedEventOutcome):
            if (
                not isinstance(self.seal, EventJournalSeal)
                or self.model_completion is None
            ):
                raise ValueError("Reviewed event capture lacks its model completion.")
            return saved.validate_read(
                canonical,
                context=self.context,
                seal=self.seal,
                attempt=self.attempt,
                model_completion=self.model_completion,
                now=now,
            )
        if not isinstance(self.seal, EventAbsenceSeal):
            raise ValueError("Event absence lacks its independently captured proof.")
        return saved.validate_read(
            canonical,
            context=self.context,
            seal=self.seal,
            attempt=self.attempt,
            now=now,
        )
