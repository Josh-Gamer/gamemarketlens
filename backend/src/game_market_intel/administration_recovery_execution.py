"""One explicitly requested response check; passive status reads never dispatch."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal, Protocol, Self

from pydantic import model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_incidents import NonzeroId
from game_market_intel.administration_operation_state import SnapshotRecord
from game_market_intel.administration_recovery import (
    ManualRecoveryReceipt,
    ManualRecoveryRequest,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    RecoveryResult,
    ResponseLookup,
    check_response,
)

type ManualRecoveryLookupFactory = Callable[
    [], tuple[ResponseLookup, Callable[[], None]]
]


class ManualRecoveryQuery(AdministrationRecord):
    request_id: NonzeroId


class ManualRecoveryStatus(SnapshotRecord):
    receipt: ManualRecoveryReceipt
    observed_at: datetime
    state: Literal["requested", "checking", "finished", "ended"]
    outcome: RecoveryResult | None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (self.state == "finished") != (self.outcome is not None):
            raise ValueError("Manual review outcome is inconsistent.")
        if self.observed_at < self.receipt.requested_at:
            raise ValueError("Manual review observation predates its request.")
        if self.state in {"requested", "checking"}:
            if self.observed_at >= self.receipt.expires_at:
                raise ValueError("Manual review authority has ended.")
        return self


class ManualRecoveryStore(Protocol):
    def request_recovery(
        self, request: ManualRecoveryRequest
    ) -> ManualRecoveryReceipt: ...
    def claim_recovery(
        self, receipt: ManualRecoveryReceipt
    ) -> RecoveryLease | None: ...
    def finish_recovery(
        self, receipt: ManualRecoveryReceipt, lease: RecoveryLease, check: RecoveryCheck
    ) -> bool: ...
    def read_recovery_status(self, request_id: NonzeroId) -> ManualRecoveryStatus: ...


def execute_manual_review(
    store: ManualRecoveryStore,
    request: ManualRecoveryRequest,
    lookup_factory: ManualRecoveryLookupFactory,
    *,
    clock: Callable[[], datetime],
) -> ManualRecoveryStatus:
    receipt = store.request_recovery(request)
    lease = store.claim_recovery(receipt)
    if lease is not None:
        # claim_recovery returns only after a confirmed transaction commit.
        # No retry on lost acknowledgement, disconnect or an unknown finish commit.
        close: Callable[[], None] | None = None
        try:
            lookup, close = lookup_factory()
            result = check_response(lease, lookup, clock=clock)
        except Exception:
            result = RecoveryCheck(result="transport_unavailable")
        try:
            store.finish_recovery(receipt, lease, result)
        finally:
            if close is not None:
                close()
    return store.read_recovery_status(receipt.request_id)
