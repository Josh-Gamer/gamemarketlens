"""Owned C publication/read boundary; no provider work or implicit commit."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.event_absence import EventAbsenceSeal
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_completion_input import NewsCompletionInput
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_events import EventJournalSeal
from game_market_intel.research_reports.saved_news import (
    MAX_SAVED_NEWS_BYTES,
    NewsJournalSeal,
    NewsModelCompletion,
)
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)


@dataclass(frozen=True, slots=True)
class NewsPublicationCapture:
    attempt: ProductAttempt
    projections: tuple[RetainedNewsProjection, ...]
    completion: NewsCompletionInput | None
    captured_at: datetime


@dataclass(frozen=True, slots=True, repr=False)
class ReviewedEventHandoff:
    checkpoint: ProductJobCheckpoint
    waiting: OfficialWebAccountingWait
    snapshot: StoredEventSnapshot


@dataclass(frozen=True, slots=True)
class EventPublicationCapture:
    collection: NewsCollectionRun
    web: tuple[OfficialWebCollectionRecord, ...]
    ledger: NewsPublicationCapture


@dataclass(frozen=True, slots=True, repr=False)
class RawEventPublicationCapture:
    payload: bytes
    journal: NewsCollectionRun
    projections: tuple[RetainedNewsProjection, ...]
    reviewed: bool

    def validate(self) -> EventPublicationCapture:
        """Validate the detached graph after the capture transaction closes."""
        raw = json.loads(self.payload)
        if not isinstance(raw, dict) or set(raw) != {
            "collection",
            "web",
            "attempt",
            "completion",
            "captured_at",
        }:
            raise ResearchCostUnavailable()
        collection = NewsCollectionRun.model_validate_json(
            json.dumps(raw["collection"])
        )
        web = raw["web"]
        if collection != self.journal or not isinstance(web, list) or len(web) > 2:
            raise ResearchCostUnavailable()
        completion = (
            NewsCompletionInput.model_validate_json(json.dumps(raw["completion"]))
            if raw["completion"] is not None
            else None
        )
        attempt = ProductAttempt.model_validate_json(json.dumps(raw["attempt"]))
        if not isinstance(raw["captured_at"], str):
            raise ResearchCostUnavailable()
        stamp = datetime.fromisoformat(raw["captured_at"])
        if (
            stamp.tzinfo is None
            or stamp.utcoffset() is None
            or attempt.owner_user_id != collection.owner_user_id
            or attempt.attempt_id != collection.attempt_id
            or attempt.request_sha256 != collection.request_sha256
            or self.reviewed != (completion is not None)
            or (
                completion is not None
                and (
                    completion.version != "news-completion-input-v2"
                    or completion.attempt != attempt
                    or completion.captured_at != stamp
                )
            )
        ):
            raise ResearchCostUnavailable()
        return EventPublicationCapture(
            collection,
            tuple(
                OfficialWebCollectionRecord.model_validate_json(json.dumps(row))
                for row in web
            ),
            NewsPublicationCapture(attempt, self.projections, completion, stamp),
        )


class PostgresqlNewsOutcomeRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def _bound(self, context: ProductExecutionContext) -> None:
        if context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._read_guard()

    def _read_guard(self) -> None:
        self._active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def capture_events(
        self, journal: NewsCollectionRun, *, reviewed: bool
    ) -> RawEventPublicationCapture:
        """Detach settled mixed custody; validate after this transaction closes."""
        context = ProductExecutionContext(
            journal.owner_user_id, journal.attempt_id, journal.request_sha256
        )
        self._bound(context)
        projections = PostgresqlNewsProjectionRepository(
            self._session, self._owner, self._active
        ).capture_known(journal)
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.capture_event_publication(:owner,:run,:revision,:reviewed)"
            ),
            dict(
                owner=self._owner,
                run=journal.run_id,
                revision=journal.revision,
                reviewed=reviewed,
            ),
        )
        return RawEventPublicationCapture(
            json.dumps(raw).encode("utf-8"), journal, projections, reviewed
        )

    def publish_events(
        self,
        journal: NewsCollectionRun,
        payload: bytes,
        seal: EventJournalSeal | EventAbsenceSeal,
        *,
        kind: Literal["reviewed", "no_evidence"],
    ) -> ProductJobCheckpoint | ReviewedEventHandoff:
        context = ProductExecutionContext(
            journal.owner_user_id, journal.attempt_id, journal.request_sha256
        )
        self._bound(context)
        sealed_context = (
            ProductExecutionContext(
                seal.owner_user_id, seal.attempt_id, seal.request_sha256
            )
            if isinstance(seal, EventJournalSeal)
            else seal.proof.scope.context
        )
        if (
            type(payload) is not bytes
            or not 0 < len(payload) <= MAX_SAVED_NEWS_BYTES
            or sealed_context != context
            or seal.outcome_sha256 != hashlib.sha256(payload).hexdigest()
            or kind not in {"reviewed", "no_evidence"}
            or (kind == "reviewed") != isinstance(seal, EventJournalSeal)
        ):
            raise ResearchCostUnavailable()
        # Same fixed runtime entries, with independently verified version routing.
        statement = (
            "SELECT gmi.publish_reviewed_news(:owner,:run,:revision,:payload)"
            if kind == "reviewed"
            else "SELECT gmi.publish_news_absence(:owner,:run,:revision,:payload)"
        )
        raw = risk_command(
            self._session,
            text(statement),
            dict(
                owner=self._owner,
                run=journal.run_id,
                revision=journal.revision,
                payload=payload,
            ),
        )
        if not isinstance(raw, dict) or set(raw) not in (
            {"seal", "checkpoint"},
            {
                "seal",
                "checkpoint",
                "waiting",
                "attempt",
                "report_id",
                "model_completion",
            },
        ):
            raise ResearchCostUnavailable()
        selected = EventJournalSeal if kind == "reviewed" else EventAbsenceSeal
        if selected.model_validate_json(json.dumps(raw["seal"])) != seal:
            raise ResearchCostUnavailable()
        checkpoint = ProductJobCheckpoint.model_validate_json(
            json.dumps(raw["checkpoint"])
        )
        if "waiting" in raw:
            wait = OfficialWebAccountingWait.model_validate_json(
                json.dumps(raw["waiting"])
            )
            if (
                kind != "reviewed"
                or wait.version != "reviewed-event-accounting-wait-v1"
                or wait.context != context
                or wait.news_run_id != journal.run_id
                or wait.closed_at is not None
                or wait.lookups
            ):
                raise ResearchCostUnavailable()
            stored = StoredEventSnapshot.capture(
                payload,
                owner=self._owner,
                report_id=raw["report_id"],
                context=context,
                seal=seal,
                attempt=ProductAttempt.model_validate_json(json.dumps(raw["attempt"])),
                model_completion=NewsModelCompletion.model_validate_json(
                    json.dumps(raw["model_completion"])
                ),
            )
            return ReviewedEventHandoff(checkpoint, wait, stored)
        return checkpoint

    def read_events(
        self, context: ProductExecutionContext, report: str, run: UUID
    ) -> StoredEventSnapshot:
        self._bound(context)
        row = self._session.execute(
            text("SELECT * FROM gmi.read_saved_news_outcome(:owner,:report,:run)"),
            dict(owner=self._owner, report=report, run=run),
        ).one()
        return self._event_snapshot(report, context, *row)

    def _event_snapshot(
        self,
        report: str,
        context: ProductExecutionContext,
        raw: object,
        seal_value: object,
        completion_value: object,
        *,
        shared_read: bool = False,
    ) -> StoredEventSnapshot:
        products = PostgresqlDailyProductRepository(
            self._session, self._owner, self._active
        )
        read_attempt = products.read_saved if shared_read else products.read
        attempt = read_attempt(context.attempt_id)
        if not isinstance(raw, (bytes, memoryview)) or attempt is None:
            raise ResearchCostUnavailable()
        if not isinstance(seal_value, dict):
            raise ResearchCostUnavailable()
        selected = (
            EventJournalSeal
            if seal_value.get("version") == "news-journal-seal-v2"
            else EventAbsenceSeal
        )
        return StoredEventSnapshot.capture(
            bytes(raw),
            owner=self._owner,
            report_id=report,
            context=context,
            seal=selected.model_validate_json(json.dumps(seal_value)),
            attempt=attempt,
            model_completion=NewsModelCompletion.model_validate_json(
                json.dumps(completion_value)
            )
            if completion_value is not None
            else None,
        )

    def capture(
        self, journal: NewsCollectionRun, *, reviewed: bool
    ) -> NewsPublicationCapture:
        context = ProductExecutionContext(
            journal.owner_user_id, journal.attempt_id, journal.request_sha256
        )
        self._bound(context)
        projections = PostgresqlNewsProjectionRepository(
            self._session, self._owner, self._active
        ).capture_known(journal)
        completion = None
        attempt: ProductAttempt | None
        if reviewed:
            raw = risk_command(
                self._session,
                text("SELECT gmi.capture_news_model_completion(:owner,:attempt)"),
                dict(owner=self._owner, attempt=context.attempt_id),
            )
            completion = NewsCompletionInput.model_validate_json(json.dumps(raw))
            attempt = completion.attempt
            stamp = completion.captured_at
        else:
            attempt = PostgresqlDailyProductRepository(
                self._session, self._owner, self._active
            ).read(context.attempt_id)
            stamp = self._session.scalar(text("SELECT clock_timestamp()"))
        if (
            attempt is None
            or attempt.owner_user_id != self._owner
            or attempt.attempt_id != context.attempt_id
            or attempt.request_sha256 != context.request_sha256
            or not isinstance(stamp, datetime)
        ):
            raise ResearchCostUnavailable()
        return NewsPublicationCapture(attempt, projections, completion, stamp)

    def publish(
        self,
        journal: NewsCollectionRun,
        payload: bytes,
        seal: NewsJournalSeal,
        *,
        kind: Literal["reviewed", "no_evidence"],
    ) -> ProductJobCheckpoint:
        """Return the atomic handoff, including an intentional worker release."""
        context = ProductExecutionContext(
            journal.owner_user_id, journal.attempt_id, journal.request_sha256
        )
        self._bound(context)
        if (
            type(payload) is not bytes
            or not 0 < len(payload) <= MAX_SAVED_NEWS_BYTES
            or seal.owner_user_id != self._owner
            or seal.attempt_id != context.attempt_id
            or seal.request_sha256 != context.request_sha256
            or seal.automatic_binding_sha256 != journal.binding_sha256
            or kind not in {"reviewed", "no_evidence"}
        ):
            raise ResearchCostUnavailable()
        # Fixed statements only; neither names nor SQL come from report content.
        statement = (
            "SELECT gmi.publish_reviewed_news(:owner,:run,:revision,:payload)"
            if kind == "reviewed"
            else "SELECT gmi.publish_news_absence(:owner,:run,:revision,:payload)"
        )
        raw = risk_command(
            self._session,
            text(statement),
            dict(
                owner=self._owner,
                run=journal.run_id,
                revision=journal.revision,
                payload=payload,
            ),
        )
        if not isinstance(raw, dict) or set(raw) != {"seal", "checkpoint"}:
            raise ResearchCostUnavailable()
        if NewsJournalSeal.model_validate_json(json.dumps(raw["seal"])) != seal:
            raise ResearchCostUnavailable()
        return ProductJobCheckpoint.model_validate_json(json.dumps(raw["checkpoint"]))

    def read(
        self, context: ProductExecutionContext, report: str, run: UUID
    ) -> StoredNewsSnapshot:
        """Owned immutable bytes plus current accounting; no new execution."""
        self._bound(context)
        row = self._session.execute(
            text("SELECT * FROM gmi.read_saved_news_outcome(:owner,:report,:run)"),
            dict(owner=self._owner, report=report, run=run),
        ).one()
        return self._snapshot(report, context, *row)

    def read_report(
        self, report: str, *, run_id: UUID | None = None
    ) -> StoredNewsSnapshot | StoredEventSnapshot | None:
        """Read the exact sealed version, without requiring strategic success."""
        self._read_guard()
        row = self._session.execute(
            text("SELECT * FROM gmi.read_saved_news_outcome(:owner,:report,:run)"),
            dict(owner=self._owner, report=report, run=run_id),
        ).one_or_none()
        if row is None:
            return None
        seal_value = row[1]
        if not isinstance(seal_value, dict):
            raise ResearchCostUnavailable()
        version = seal_value.get("version")
        if version == "event-absence-seal-v1":
            context = EventAbsenceSeal.model_validate_json(
                json.dumps(seal_value)
            ).proof.scope.context
        elif version in {"news-journal-seal-v1", "news-journal-seal-v2"}:
            selected = (
                NewsJournalSeal
                if version == "news-journal-seal-v1"
                else EventJournalSeal
            )
            seal = selected.model_validate_json(json.dumps(seal_value))
            context = ProductExecutionContext(
                seal.owner_user_id, seal.attempt_id, seal.request_sha256
            )
        else:
            raise ResearchCostUnavailable()
        if context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        if version == "news-journal-seal-v1":
            return self._snapshot(report, context, *row, shared_read=True)
        return self._event_snapshot(report, context, *row, shared_read=True)

    def _snapshot(
        self,
        report: str,
        context: ProductExecutionContext,
        raw: object,
        seal_value: object,
        completion_value: object,
        *,
        shared_read: bool = False,
    ) -> StoredNewsSnapshot:
        products = PostgresqlDailyProductRepository(
            self._session, self._owner, self._active
        )
        read_attempt = products.read_saved if shared_read else products.read
        attempt = read_attempt(context.attempt_id)
        if not isinstance(raw, (bytes, memoryview)) or attempt is None:
            raise ResearchCostUnavailable()
        seal = NewsJournalSeal.model_validate_json(json.dumps(seal_value))
        completion = (
            NewsModelCompletion.model_validate_json(json.dumps(completion_value))
            if completion_value is not None
            else None
        )
        return StoredNewsSnapshot.capture(
            bytes(raw),
            owner=self._owner,
            report_id=report,
            context=context,
            seal=seal,
            attempt=attempt,
            model_completion=completion,
        )
