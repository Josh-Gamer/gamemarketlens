"""Two-transaction settlement of an already-dispatched owned web call.

An executor must drain synchronous work on cancellation. Verified receipt custody
commits before ledger posting; an uncertain acknowledgement gets one independent
read, never a write retry. This is completion only, not admission or an HTTP call.
Runtime wiring awaits the full owned SQL admission/credit integration.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import WebMoneyEvidence
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_money_repository import (
    InternalOfficialWebMoneyRepository,
    WebMoneySnapshot,
    checked_money,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    InternalOfficialWebProductRepository,
)


class OfficialWebMoneyUnitOfWork(Protocol):
    @property
    def official_web_money(self) -> InternalOfficialWebMoneyRepository: ...
    @property
    def official_web_products(self) -> InternalOfficialWebProductRepository: ...
    def __enter__(self) -> OfficialWebMoneyUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class WebMoneyPostingPending(ResearchCostUnavailable):
    """Known actual cost is retained, but the original reservation still applies."""

    def __init__(self, snapshot: WebMoneySnapshot) -> None:
        super().__init__()
        self.snapshot = snapshot


@dataclass(frozen=True, slots=True, repr=False)
class WebMoneyPosted:
    snapshot: WebMoneySnapshot
    reconciled_after_error: bool


async def settle_official_web_money(
    factory: Callable[[UUID], OfficialWebMoneyUnitOfWork],
    executor: ResearchReportSyncExecutor,
    binding: OfficialWebCollectionBinding,
    evidence: WebMoneyEvidence,
    *,
    clock: Callable[[], datetime],
) -> WebMoneyPosted:
    """Retain, post and independently read; repeating this cannot dispatch HTTP.

    Late completion keeps the original account/request/session/worker/fence.
    A future recovery owner must establish its own reviewed completion authority;
    substituting a new worker or merely supplying an old binding is not enough.
    """
    checked = OfficialWebCollectionBinding.model_validate_json(canonical(binding))
    expected = checked_money(canonical(evidence), checked)
    worker = current_product_job_execution(checked.owner_user_id)
    if (
        worker is None
        or worker.product != checked.context
        or worker.worker_id != checked.worker_id
        or worker.fence != checked.fence
        or worker.authorization.session != checked.session_id
        or worker.authorization != current_authorization()
    ):
        raise SessionAuthorizationRequired()

    def independent_read() -> WebMoneySnapshot:
        with factory(checked.owner_user_id) as uow:
            saved = uow.official_web_money.read(checked)
            if saved.evidence != expected:
                raise ResearchCostUnavailable()
            return saved

    def finish() -> WebMoneyPosted:
        if current_product_job_execution(checked.owner_user_id) != worker:
            raise SessionAuthorizationRequired()
        with authorization_scope(worker.authorization), completion_scope(True):
            had_error = False
            try:
                with factory(checked.owner_user_id) as uow:
                    retained = uow.official_web_money.retain(checked, expected)
                    if retained != expected:
                        raise ResearchCostUnavailable()
                    uow.commit()
                # A new transaction is essential: retaining and posting together
                # would lose the only receipt when a finite ledger rejects cost.
                with factory(checked.owner_user_id) as uow:
                    saved = uow.official_web_money.read(checked)
                    if saved.evidence != expected:
                        raise ResearchCostUnavailable()
                    if not saved.posted:
                        journal = saved.journal.verify_money(expected, clock())
                        uow.official_web_products.write(
                            saved.attempt,
                            saved.product_revision,
                            journal,
                            action="money",
                            policy_sha256=checked.policy_sha256,
                            now=journal.updated_at,
                        )
                        uow.commit()
            except Exception:
                # Includes commit uncertainty. No write retry, release or
                # provider call follows an error, even when the receipt exists.
                had_error = True
            try:
                result = independent_read()
            except Exception:
                raise ResearchCostUncertain() from None
            if not result.posted:
                raise WebMoneyPostingPending(result) from None
            return WebMoneyPosted(result, had_error)

    return await executor.run(operation=finish)
