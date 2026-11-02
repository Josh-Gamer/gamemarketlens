"""Complete matched usage under the original worker proof, with fresh readback.

One write attempt; cancellation drains it. An assessment remains a budget charge,
not actual USD, a new collection permit, or authority to convert historical calls.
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
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.official_web_budget_assessment import (
    prepare_web_budget_assessment,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_budget_repository import (
    PostgresqlOfficialWebBudgetRepository,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)


class OfficialWebBudgetUnitOfWork(Protocol):
    @property
    def official_web_budget(self) -> PostgresqlOfficialWebBudgetRepository: ...
    def __enter__(self) -> OfficialWebBudgetUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class WebBudgetPostingPending(ResearchCostUnavailable):
    """No confirmed assessment; retain the independently read liability."""

    def __init__(self, snapshot: WebProductCommit) -> None:
        super().__init__()
        self.snapshot = snapshot


@dataclass(frozen=True, slots=True, repr=False)
class WebBudgetPosted:
    snapshot: WebProductCommit
    reconciled_after_error: bool


def _assessment(
    journal: OfficialWebCollectionRecord,
    verification: WebCreditVerification,
    now: datetime,
) -> WebBudgetAssessment:
    try:
        return prepare_web_budget_assessment(journal, verification, now=now)
    except (ValueError, TypeError):
        raise ResearchCostUnavailable() from None


async def complete_official_web_budget(
    factory: Callable[[UUID], OfficialWebBudgetUnitOfWork],
    executor: ResearchReportSyncExecutor,
    binding: OfficialWebCollectionBinding,
    verification: WebCreditVerification,
    *,
    clock: Callable[[], datetime],
) -> WebBudgetPosted:
    checked = OfficialWebCollectionBinding.model_validate_json(canonical(binding))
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

    def finish() -> WebBudgetPosted:
        if (
            current_product_job_execution(checked.owner_user_id) != worker
            or current_authorization() != worker.authorization
        ):
            raise SessionAuthorizationRequired()
        with authorization_scope(worker.authorization), completion_scope(True):
            writing = False
            had_error = False
            try:
                with factory(checked.owner_user_id) as uow:
                    saved = uow.official_web_budget.read(checked)
                    before = saved.state
                    if saved.pending_money:
                        raise WebBudgetPostingPending(before)
                    expected = _assessment(before.journal, verification, clock())
                    if before.journal.budget_assessment is None:
                        journal = before.journal.assess_budget(expected, clock())
                        writing = True
                        received = uow.official_web_budget.write(
                            before.attempt,
                            before.product_revision,
                            journal,
                            action="assessment",
                            policy_sha256=checked.policy_sha256,
                            now=journal.updated_at,
                        )
                        if received.journal != journal:
                            raise ResearchCostUnavailable()
                        uow.commit()
            except Exception:
                if not writing:
                    raise
                had_error = True
            try:
                with factory(checked.owner_user_id) as independent:
                    saved = independent.official_web_budget.read(checked)
                    result = saved.state
                    _assessment(result.journal, verification, clock())
            except Exception:
                raise ResearchCostUncertain() from None
            if saved.pending_money or result.journal.budget_assessment != expected:
                raise WebBudgetPostingPending(result)
            return WebBudgetPosted(result, had_error)

    return await executor.run(operation=finish)
