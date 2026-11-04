"""Post one delayed receipt under its new lookup capability, never an old worker.

Each write is attempted once and followed by an independent read. Cancellation
is drained by the supplied executor; unavailable receipts/commits retain risk.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.research_reports.official_web_wait_claim import (
    WebAccountingClaim,
)
from game_market_intel.services.official_web_budget_completion import (
    WebBudgetPostingPending,
    _assessment,
)
from game_market_intel.services.official_web_credit_settlement import (
    WebCreditPostingPending,
    _verified,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    WebBudgetSnapshot,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)


class WebWaitFeeStore(Protocol):
    def read(self, claim: WebAccountingClaim, operation: UUID) -> WebBudgetSnapshot: ...
    def post(
        self,
        claim: WebAccountingClaim,
        before: WebProductCommit,
        journal: OfficialWebCollectionRecord,
        *,
        action: Literal["credits", "assessment"],
        now: datetime,
    ) -> WebProductCommit: ...


@dataclass(frozen=True, slots=True, repr=False)
class WebWaitReceiptPosted:
    snapshot: WebProductCommit
    reconciled_after_error: bool


async def complete_wait_web_receipt(
    store: WebWaitFeeStore,
    executor: ResearchReportSyncExecutor,
    claim: WebAccountingClaim,
    operation: UUID,
    verification: WebCreditVerification,
    *,
    clock: Callable[[], datetime],
) -> WebWaitReceiptPosted:
    # Copied private data is still revalidated. No credentials or original
    # ProductJobExecution are installed; SQL owns this lookup's completion right.
    checked = WebAccountingClaim.model_validate_json(claim.model_dump_json())
    originals = tuple(
        row for row in checked.journals if row.binding.operation_id == operation
    )
    if len(originals) != 1:
        raise ResearchCostUnavailable()
    _verified(originals[0], verification, clock())

    def finish() -> WebWaitReceiptPosted:
        saved = store.read(checked, operation)
        before = saved.state
        expected = _verified(before.journal, verification, clock())
        if before.journal.credits is None and not (
            checked.lookup.claimed_at
            <= expected.verified_at
            <= checked.lookup.lease_expires_at
        ):
            raise ResearchCostUnavailable()
        had_error = False
        if before.journal.credits is None:
            journal = before.journal.verify_credits(expected, clock())
            try:
                posted = store.post(
                    checked, before, journal, action="credits", now=journal.updated_at
                )
                if posted.journal != journal:
                    raise ResearchCostUnavailable()
            except Exception:
                had_error = True
        # A second transaction recaptures both journal and full product ledger.
        # Successful write acknowledgement alone is insufficient, as is zero.
        try:
            saved = store.read(checked, operation)
            _verified(saved.state.journal, verification, clock())
        except Exception:
            raise ResearchCostUncertain() from None
        if saved.state.journal.credits != expected:
            raise WebCreditPostingPending(saved.state)
        before = saved.state
        if saved.pending_money:
            raise WebBudgetPostingPending(before)
        if before.journal.money is not None:
            return WebWaitReceiptPosted(before, had_error)
        try:
            assessment = _assessment(before.journal, verification, clock())
        except ResearchCostUnavailable as error:
            # The exact credits are already durably read back, even if their
            # amount or frozen quote refuses conservative budget assessment.
            raise WebBudgetPostingPending(before) from error
        if before.journal.budget_assessment is None:
            journal = before.journal.assess_budget(assessment, clock())
            try:
                posted = store.post(
                    checked,
                    before,
                    journal,
                    action="assessment",
                    now=journal.updated_at,
                )
                if posted.journal != journal:
                    raise ResearchCostUnavailable()
            except Exception:
                had_error = True
        try:
            saved = store.read(checked, operation)
            _assessment(saved.state.journal, verification, clock())
        except Exception:
            raise ResearchCostUncertain() from None
        if saved.pending_money or saved.state.journal.budget_assessment != assessment:
            raise WebBudgetPostingPending(saved.state)
        return WebWaitReceiptPosted(saved.state, had_error)

    return await executor.run(operation=finish)
