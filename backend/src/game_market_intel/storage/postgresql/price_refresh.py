"""Bound SQL parameters and validate the stored JSON at the session boundary."""

import json
from collections.abc import Callable
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.market_refresh import (
    PriceRefreshRecord,
    PriceRefreshScope,
    PriceRefreshSelection,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot


class PostgresqlPriceRefresh:
    def __init__(
        self, session: Session, owner: UUID, active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, active

    def select(
        self, report: str, scope: PriceRefreshScope, start: bool
    ) -> PriceRefreshSelection | None:
        self._active()
        row = self._session.scalar(
            text("SELECT gmi.price_refresh_select(:owner,:report,:scope,:start)"),
            {"owner": self._owner, "report": report, "scope": scope, "start": start},
        )
        if row is None:
            return None
        return PriceRefreshSelection.model_validate_json(
            json.dumps(row, allow_nan=False)
        )

    def read(self, operation: UUID) -> PriceRefreshRecord:
        self._active()
        row = self._session.scalar(
            text("SELECT gmi.price_refresh_read(:owner,:operation)"),
            {"owner": self._owner, "operation": operation},
        )
        return PriceRefreshRecord.model_validate_json(json.dumps(row, allow_nan=False))

    def command(
        self,
        operation: UUID,
        action: Literal["dispatch", "receive", "save", "cancel"],
        *,
        turn: UUID | None = None,
        snapshot: HistorySnapshot | None = None,
        digest: str | None = None,
    ) -> bool:
        self._active()
        payload = None
        if snapshot is not None:
            payload = json.dumps(
                snapshot.model_dump(mode="json"),
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        changed = self._session.scalar(
            text(
                "SELECT gmi.price_refresh_command("
                ":owner,:op,:action,:op,:turn,:payload,:digest)"
            ),
            dict(
                owner=self._owner,
                op=operation,
                action=action,
                turn=turn,
                payload=payload,
                digest=digest,
            ),
        )
        if type(changed) is not bool:
            raise ValueError("Price refresh receipt unavailable.")
        return changed
