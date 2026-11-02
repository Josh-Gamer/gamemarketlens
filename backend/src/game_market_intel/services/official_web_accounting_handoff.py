"""Hand independently verified web receipts back to their original worker.

The reader is an internal, bounded accounting authority, never caller JSON,
reported usage or a price quote. Its production account/entitlement is separately
admitted. Missing receipts retain liability; this bridge cannot collect a page,
grant a model permit, change success counts or adopt a production policy.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebMoneyEvidence,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.services.official_web_budget_completion import (
    OfficialWebBudgetUnitOfWork,
    complete_official_web_budget,
)
from game_market_intel.services.official_web_credit_settlement import (
    OfficialWebCreditUnitOfWork,
    _verified,
    settle_official_web_credits,
)
from game_market_intel.services.official_web_money_settlement import (
    OfficialWebMoneyUnitOfWork,
    WebMoneyPostingPending,
    settle_official_web_money,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_money_repository import (
    checked_money,
)


@dataclass(frozen=True, slots=True, repr=False)
class VerifiedWebReceipts:
    """Independent amounts; absence never means free or uncharged."""

    money: WebMoneyEvidence | None = None
    credits: WebCreditVerification | None = None


class OfficialWebReceiptReader(Protocol):
    async def read(
        self,
        journal: OfficialWebCollectionRecord,
        *,
        check: Callable[[], None],
    ) -> VerifiedWebReceipts:
        """Use admitted account authority and a finite lookup, with no retry.

        Check before external dispatch and while waiting. Return only separately
        verified receipts, or explicit absence. Auth/unknown-bookkeeping errors
        remain hard stops. No page recollection, aggregate subtraction or tariff
        inference is allowed. This port itself grants no external-call authority.
        """
        ...


class OfficialWebHandoffUnitOfWork(
    OfficialWebMoneyUnitOfWork,
    OfficialWebCreditUnitOfWork,
    OfficialWebBudgetUnitOfWork,
    Protocol,
):
    def __enter__(self) -> OfficialWebHandoffUnitOfWork: ...


def _same_collection(
    original: OfficialWebCollectionRecord, saved: OfficialWebCollectionRecord
) -> None:
    excluded = {"money", "credits", "budget_assessment", "revision", "updated_at"}
    if (
        original.model_dump(exclude=excluded) != saved.model_dump(exclude=excluded)
        or saved.revision < original.revision
        or saved.updated_at < original.updated_at
        or (original.money is not None and saved.money != original.money)
        or (original.credits is not None and saved.credits != original.credits)
        or (
            original.budget_assessment is not None
            and saved.budget_assessment != original.budget_assessment
        )
    ):
        raise ResearchCostUnavailable()


class OwnedOfficialWebAccounting:
    def __init__(
        self,
        factory: Callable[[UUID], OfficialWebHandoffUnitOfWork],
        executor: ResearchReportSyncExecutor,
        reader: OfficialWebReceiptReader,
        *,
        clock: Callable[[], datetime],
    ) -> None:
        self._factory, self._executor, self._reader = factory, executor, reader
        self._clock = clock

    async def complete(
        self,
        journal: OfficialWebCollectionRecord,
        *,
        check: Callable[[], None],
    ) -> OfficialWebCollectionRecord:
        original = OfficialWebCollectionRecord.model_validate_json(canonical(journal))
        binding = original.binding
        worker = current_product_job_execution(binding.owner_user_id)
        if (
            worker is None
            or worker.product != binding.context
            or worker.worker_id != binding.worker_id
            or worker.fence != binding.fence
            or worker.authorization.session != binding.session_id
            or worker.authorization != current_authorization()
        ):
            raise SessionAuthorizationRequired()
        if original.state != "finished" or original.dispatched_at is None:
            raise ResearchCostUnavailable()

        def read() -> OfficialWebCollectionRecord:
            if (
                current_product_job_execution(binding.owner_user_id) != worker
                or current_authorization() != worker.authorization
            ):
                raise SessionAuthorizationRequired()
            with completion_scope(True), self._factory(binding.owner_user_id) as uow:
                saved = uow.official_web_credits.read(binding).journal
            _same_collection(original, saved)
            return saved

        check()
        before = await self._executor.run(read)
        if before.money is not None and before.credits is not None:
            return before
        check()
        # No SQL transaction or source/model permit is held across this lookup.
        receipts = await self._reader.read(before, check=check)
        if not isinstance(receipts, VerifiedWebReceipts):
            raise ResearchCostUnavailable()
        money = receipts.money
        if money is not None:
            money = checked_money(canonical(money), binding)
            if (
                not original.dispatched_at <= money.verified_at <= self._clock()
                or before.money not in (None, money)
            ):
                raise ResearchCostUnavailable()
        if receipts.credits is not None:
            _verified(before, receipts.credits, self._clock())

        # A result already received must survive cancellation/expiry. The
        # completion services drain owned writes, keep the original fence and
        # independently read commits. They cannot authorize further collection.
        # Retain USD evidence first. Only a confirmed, independently read
        # posting refusal may continue to the already verified credit receipt.
        # Unknown custody or authority errors still stop immediately.
        pending_money: WebMoneyPostingPending | None = None
        if money is not None:
            try:
                await settle_official_web_money(
                    self._factory, self._executor, binding, money, clock=self._clock
                )
            except WebMoneyPostingPending as pending:
                pending_money = pending
        if receipts.credits is not None:
            try:
                await settle_official_web_credits(
                    self._factory,
                    self._executor,
                    binding,
                    receipts.credits,
                    clock=self._clock,
                )
            except Exception as credit_error:
                if pending_money is not None:
                    raise credit_error from pending_money
                raise
        if pending_money is not None:
            # Keep the original money readback/failure, not a successful result.
            # Credit completion independently verifies its own later snapshot.
            raise pending_money
        result = await self._executor.run(read)
        if (
            result.money is None
            and receipts.credits is not None
            and result.binding.supplier_quote.budget_accounting
            == "matched-log-full-reservation-v1"
        ):
            # Only an opted-in call with independently verified, durably posted
            # credits may transfer its full reserve. The fixed repository also
            # refuses any earlier retained, still-unposted actual USD receipt.
            posted = await complete_official_web_budget(
                self._factory,
                self._executor,
                binding,
                receipts.credits,
                clock=self._clock,
            )
            result = posted.snapshot.journal
            _same_collection(original, result)
        if (money is not None and result.money != money) or (
            receipts.credits is not None and result.credits != receipts.credits.evidence
        ):
            raise ResearchCostUnavailable()
        return result
