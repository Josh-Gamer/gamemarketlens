"""Owned wait handoff/capture; outer unit of work owns commit acknowledgement."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.model_risk_errors import risk_command
from game_market_intel.storage.postgresql.official_web_collection_schema import (
    MAX_RECORD_BYTES,
)


@dataclass(frozen=True, slots=True, repr=False)
class RetainedWebWait:
    waiting: OfficialWebAccountingWait
    web: tuple[OfficialWebCollectionRecord, ...]


class PostgresqlOfficialWebWaitRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def _bound(self, context: ProductExecutionContext) -> None:
        self._active()
        if context.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    @staticmethod
    def _bytes(value: object, maximum: int) -> bytes:
        if not isinstance(value, (bytes, memoryview)) or not 0 < len(value) <= maximum:
            raise ResearchCostUnavailable()
        return bytes(value)

    def open(self, waiting: OfficialWebAccountingWait) -> OfficialWebAccountingWait:
        self._bound(waiting.context)
        if waiting.closed_at is not None or waiting.lookups:
            raise ResearchCostUnavailable()
        payload = canonical(waiting)
        if len(payload) > 4096:
            raise ResearchCostUnavailable()
        raw = risk_command(
            self._session,
            text(
                "SELECT gmi.open_official_web_accounting_wait(:owner,:request,:content)"
            ),
            dict(owner=self._owner, request=waiting.request_id, content=payload),
        )
        result = OfficialWebAccountingWait.model_validate_json(self._bytes(raw, 4096))
        if result != waiting:
            raise ResearchCostUnavailable()
        return result

    def read(self, context: ProductExecutionContext) -> RetainedWebWait | None:
        self._bound(context)
        raw = risk_command(
            self._session,
            text("SELECT gmi.capture_official_web_wait_resume(:owner,:request)"),
            dict(owner=self._owner, request=context.attempt_id),
        )
        if raw is None:
            return None
        value = json.loads(self._bytes(raw, 2 * MAX_RECORD_BYTES + 16384))
        if not isinstance(value, dict) or set(value) != {"waiting", "web"}:
            raise ResearchCostUnavailable()
        waiting = OfficialWebAccountingWait.model_validate_json(
            json.dumps(value["waiting"])
        )
        rows = value["web"]
        if (
            waiting.context != context
            or waiting.close_reason != "ready"
            or not isinstance(rows, list)
            or not 1 <= len(rows) <= 2
        ):
            raise ResearchCostUnavailable()
        web = tuple(
            OfficialWebCollectionRecord.model_validate_json(json.dumps(row))
            for row in rows
        )
        if any(
            row.binding.owner_user_id != context.owner_user_id
            or row.binding.attempt_id != context.attempt_id
            or row.binding.request_sha256 != context.request_sha256
            for row in web
        ):
            raise ResearchCostUnavailable()
        return RetainedWebWait(waiting, web)
