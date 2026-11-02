"""Post independently verified supplier credits without changing USD liability.

One original worker/account/request proof, one write attempt, then a separate
read transaction. An uncertain commit is never retried. This is completion only;
the supplier reader and restart/operator recovery owners remain separate.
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
    WebCreditEvidence,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    WebCreditVerification,
    WebRequestLogReceipt,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.sources.official_web_source import WebResponseObservation
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.official_web_credits import (
    PostgresqlOfficialWebCreditRepository,
)
from game_market_intel.storage.postgresql.official_web_product_repository import (
    WebProductCommit,
)


class OfficialWebCreditUnitOfWork(Protocol):
    @property
    def official_web_credits(self) -> PostgresqlOfficialWebCreditRepository: ...
    def __enter__(self) -> OfficialWebCreditUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class WebCreditPostingPending(ResearchCostUnavailable):
    """Verified credits were not posted; original unknown holds remain."""

    def __init__(self, snapshot: WebProductCommit) -> None:
        super().__init__()
        self.snapshot = snapshot


@dataclass(frozen=True, slots=True, repr=False)
class WebCreditPosted:
    snapshot: WebProductCommit
    reconciled_after_error: bool


def _verified(
    journal: OfficialWebCollectionRecord,
    verification: WebCreditVerification,
    now: datetime,
) -> WebCreditEvidence:
    """Revalidate copied values against current durable response/origin."""
    try:
        receipt = WebRequestLogReceipt.model_validate_json(
            verification.receipt.model_dump_json()
        )
        evidence = WebCreditEvidence.model_validate_json(
            verification.evidence.model_dump_json()
        )
        observation = journal.observation
        binding = journal.binding
        if (
            not isinstance(observation, WebResponseObservation)
            or journal.dispatched_at is None
            or receipt.binding_sha256 != binding.sha256
            or receipt.account_sha256 != binding.supplier_quote.account_sha256
            or receipt.source_response_sha256 != observation.receipt.response_sha256
            or receipt.supplier_request_id != observation.receipt.request_id
            or receipt.endpoint
            != (
                "search"
                if isinstance(binding.request, OfficialWebSearch)
                else "extract"
            )
            or evidence.binding_sha256 != binding.sha256
            or evidence.evidence_sha256 != receipt.sha256
            or evidence.charged_credits != receipt.charged_credits
            or not journal.dispatched_at
            <= (journal.completed_at or journal.updated_at)
            <= evidence.verified_at
            or not journal.dispatched_at <= receipt.logged_at <= evidence.verified_at
            or not evidence.verified_at <= now
            or journal.credits not in (None, evidence)
        ):
            raise ValueError("Verified credits differ from original call.")
        return evidence
    except (ValueError, TypeError):
        raise ResearchCostUnavailable() from None


async def settle_official_web_credits(
    factory: Callable[[UUID], OfficialWebCreditUnitOfWork],
    executor: ResearchReportSyncExecutor,
    binding: OfficialWebCollectionBinding,
    verification: WebCreditVerification,
    *,
    clock: Callable[[], datetime],
) -> WebCreditPosted:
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

    def finish() -> WebCreditPosted:
        if current_product_job_execution(checked.owner_user_id) != worker:
            raise SessionAuthorizationRequired()
        with authorization_scope(worker.authorization), completion_scope(True):
            writing = False
            had_error = False
            try:
                with factory(checked.owner_user_id) as uow:
                    before = uow.official_web_credits.read(checked)
                    expected = _verified(before.journal, verification, clock())
                    if before.journal.credits is None:
                        journal = before.journal.verify_credits(expected, clock())
                        writing = True
                        received = uow.official_web_credits.write(
                            before.attempt,
                            before.product_revision,
                            journal,
                            action="credits",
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
                    result = independent.official_web_credits.read(checked)
                    _verified(result.journal, verification, clock())
            except Exception:
                raise ResearchCostUncertain() from None
            if result.journal.credits != expected:
                raise WebCreditPostingPending(result)
            return WebCreditPosted(result, had_error)

    return await executor.run(operation=finish)
