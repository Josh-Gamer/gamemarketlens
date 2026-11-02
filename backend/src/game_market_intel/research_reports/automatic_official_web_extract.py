"""Prepare extraction from the same committed search and frozen C phase.

This is not SQL admission. The restricted transaction must recapture the saved
search/receipt, current lease, policy and unused extraction reservation before
dispatch. Content purposes are copied only from the independent page grant.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import uuid5

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.automatic_official_web_search import (
    WEB_SEARCH_WINDOW_SECONDS,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
    WebPagePermission,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_projection import WebSearchSnapshot
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired


@dataclass(frozen=True, slots=True)
class PreparedOfficialWebExtract:
    binding: OfficialWebCollectionBinding | None
    omission: Literal["page_permission_unavailable"] | None


def prepare_official_web_extract(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    worker: ProductJobExecution,
    search: OfficialWebCollectionRecord,
    ordinals: tuple[int, ...],
    *,
    now: datetime,
) -> PreparedOfficialWebExtract:
    """Narrow approved purposes to saved candidates without renewing a window."""
    execution, attempt = captured.execution, captured.attempt
    web = execution.policy.official_web
    if execution.version != "automatic-research-plan-v7" or web is None:
        raise ValueError("This execution has no official-web extraction plan.")
    prepare_news_phase(captured, context, current_policy, quote, checkpoint, now=now)
    phase = checkpoint.current
    assert phase is not None
    deadline = phase.started_at + timedelta(seconds=2 * WEB_SEARCH_WINDOW_SECONDS)
    if (
        worker.product != context
        or worker.authorization.owner != context.owner_user_id
        or worker.authorization.admission_deadline < deadline
    ):
        raise SessionAuthorizationRequired()
    if deadline > phase.deadline_at or execution.budget.official_web_seconds != 270:
        raise ValueError("Web extraction differs from its frozen phase inventory.")
    if now >= deadline:
        raise OfficialWebExecutionExpired("The original web extraction window expired.")
    search = OfficialWebCollectionRecord.model_validate_json(search.model_dump_json())
    snapshot = search.snapshot
    expected_search_end = phase.started_at + timedelta(
        seconds=WEB_SEARCH_WINDOW_SECONDS
    )
    if (
        search.state != "finished"
        or not isinstance(snapshot, WebSearchSnapshot)
        or search.completed_at is None
        or search.updated_at > now
        or search.binding.created_at != phase.started_at
        or search.binding.deadline_at != expected_search_end
        or search.binding.operation_id
        != uuid5(context.attempt_id, "official-web:search:" + execution.sha256)
    ):
        raise ValueError("Extraction requires the original completed search.")
    # Check the finished search at its retained completion time, not at a newly
    # minted deadline. Current authority is separately checked above and below.
    search.binding.require_current(
        worker,
        request=snapshot.request,
        parent_execution_sha256=execution.sha256,
        policy_sha256=current_policy.sha256,
        supplier_quote=web.search_quote,
        provider_permission=web.provider_permission.for_execution(expected_search_end),
        page_permissions=(),
        now=search.completed_at,
    )
    if (
        tuple(row.reservation for row in attempt.source_charges)
        != execution.budget.source_reservations
        or apply_official_web_journal(
            attempt, search, policy_sha256=current_policy.sha256, now=now
        )
        != attempt
    ):
        raise ValueError("Extraction requires the committed search accounting receipt.")
    charge = next(
        row
        for row in attempt.source_charges
        if row.reservation.source == "official_web_extract"
    )
    if charge.receipt is not None or charge.cancelled_at is not None:
        raise ValueError("Registered or cancelled extraction requires recovery.")
    if web.page_permission is None:
        return PreparedOfficialWebExtract(None, "page_permission_unavailable")
    request = snapshot.extraction(ordinals)
    permission = web.page_permission.for_execution(deadline)
    binding = OfficialWebCollectionBinding(
        owner_user_id=context.owner_user_id,
        attempt_id=context.attempt_id,
        request_sha256=context.request_sha256,
        parent_execution_sha256=execution.sha256,
        policy_sha256=current_policy.sha256,
        operation_id=uuid5(
            context.attempt_id, "official-web:extract:" + execution.sha256
        ),
        session_id=worker.authorization.session,
        worker_id=worker.worker_id,
        fence=worker.fence,
        request=request,
        supplier_quote=web.extract_quote,
        provider_permission=web.provider_permission.for_execution(deadline),
        page_permissions=tuple(
            WebPagePermission(url=page.url, permission=permission)
            for page in request.pages
        ),
        created_at=phase.started_at,
        deadline_at=deadline,
    )
    binding.require_current(
        worker,
        request=request,
        parent_execution_sha256=execution.sha256,
        policy_sha256=current_policy.sha256,
        supplier_quote=web.extract_quote,
        provider_permission=binding.provider_permission,
        page_permissions=binding.page_permissions,
        now=now,
    )
    return PreparedOfficialWebExtract(binding, None)
