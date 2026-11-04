"""Typed snapshot for one committed delayed-log lookup, not an I/O grant.

The store checks current authority before dispatch. Original bindings remain
unchanged while the lookup has its own worker/lease; credentials are not carried.
"""

from __future__ import annotations

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.research_reports.event_model_input import _content_seal
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
    WebAccountingLookup,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    official_web_log_batch_parameters,
)
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_request import OfficialWebSearch


class WebAccountingClaim(Closed):
    wait: OfficialWebAccountingWait = Field(repr=False)
    journals: tuple[OfficialWebCollectionRecord, ...] = Field(
        min_length=1, max_length=2, repr=False
    )

    @property
    def lookup(self) -> WebAccountingLookup:
        return self.wait.lookups[-1]

    @model_validator(mode="after")
    def claimed_originals(self) -> Self:
        if (
            self.wait.closed_at is not None
            or not self.wait.lookups
            or self.lookup.finished_at is not None
            or len(self.journals) != len(self.wait.sources)
        ):
            raise ValueError("Accounting snapshot is not a pending lookup.")
        official_web_log_batch_parameters(self.journals)
        for reference, journal in zip(self.wait.sources, self.journals, strict=True):
            binding = journal.binding
            if (
                binding.context != self.wait.context
                or binding.parent_execution_sha256 != self.wait.plan_sha256
                or binding.operation_id != reference.operation_id
                or binding.sha256 != reference.binding_sha256
                or _content_seal(journal) != reference.content_sha256
                or reference.endpoint
                != (
                    "search"
                    if isinstance(binding.request, OfficialWebSearch)
                    else "extract"
                )
                or journal.completed_at is None
                or journal.completed_at > self.wait.opened_at
            ):
                raise ValueError("Accounting lookup differs from its sealed sources.")
        return self

    def require_live(self, worker_id: UUID, *, now: datetime) -> None:
        """Local finite lease check; SQL still owns current dispatch authority."""
        utc(now)
        if (
            worker_id != self.lookup.worker_id
            or not self.lookup.claimed_at <= now < self.lookup.lease_expires_at
        ):
            raise ValueError("Accounting lookup lease is no longer current.")
