"""Bounded authenticated capture for independently saved commercial material."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.report_history_validation import (
    require_report_id,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.storage.commercial_read_snapshot import (
    CommercialComparisonReadSeal,
    CommercialReadPhase,
    StoredCommercialReadPhase,
    StoredCommercialReportSnapshot,
)

type PlanHex = Annotated[str, Field(pattern=r"^(?:[0-9a-f]{2})+$", max_length=131072)]
type PhaseHex = Annotated[str, Field(pattern=r"^(?:[0-9a-f]{2})+$", max_length=1048576)]


class _Phase(Closed):
    phase: CommercialReadPhase
    content: PhaseHex | None
    sha256: Hash | None


class _Comparison(Closed):
    run_id: UUID
    binding_sha256: Hash
    bundle_sha256: Hash
    collected_at: datetime


class _Capture(Closed):
    execution: PlanHex
    execution_sha256: Hash
    attempt: ProductAttempt
    phases: tuple[_Phase, ...] = Field(min_length=1, max_length=2)
    comparison: _Comparison | None
    # Capture only; parse/reconstruct the large source graph after rollback.
    audience_input: dict[str, object] | None


class PostgresqlCommercialReportRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._active = session, owner, assert_active

    def read_report(self, report: str) -> StoredCommercialReportSnapshot | None:
        require_report_id(report)
        self._active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))
        raw = self._session.execute(
            text("SELECT gmi.read_saved_gamalytic_report(:owner,:report)"),
            dict(owner=self._owner, report=report),
        ).scalar_one()
        if raw is None:
            return None
        # One fixed SQL function returns only bounded retained inputs. No direct
        # runtime table access, commits, collection or model work is allowed.
        value = _Capture.model_validate_json(json.dumps(raw))
        comparison = value.comparison
        return StoredCommercialReportSnapshot(
            owner=self._owner,
            report_id=report,
            execution_content=bytes.fromhex(value.execution),
            execution_sha256=value.execution_sha256,
            attempt=value.attempt,
            phases=tuple(
                StoredCommercialReadPhase(
                    row.phase,
                    None if row.content is None else bytes.fromhex(row.content),
                    row.sha256,
                )
                for row in value.phases
            ),
            comparison=None
            if comparison is None
            else CommercialComparisonReadSeal(
                comparison.run_id,
                comparison.binding_sha256,
                comparison.bundle_sha256,
                comparison.collected_at,
            ),
            audience_input=None
            if value.audience_input is None
            else json.dumps(
                value.audience_input,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8"),
        )
