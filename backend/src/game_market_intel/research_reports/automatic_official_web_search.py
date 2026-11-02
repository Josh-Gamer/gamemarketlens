"""Prepare target web discovery from the same saved C input and phase clock.

This pure preparation grants no SQL admission, supplier dispatch or page rights.
The restricted transaction must recapture the original, policy, lease and unused
reservation before acknowledging registration. A retry must not reset a clock.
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
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.research_reports.official_web_identity import (
    OfficialHostSelection,
    select_official_web_hosts,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired

# First of two queue90/service30 windows; the final 30 seconds belong to
# completion. Neither a delayed preparation nor a retry starts these anew.
WEB_SEARCH_WINDOW_SECONDS = 120


@dataclass(frozen=True, slots=True)
class PreparedOfficialWebSearch:
    binding: OfficialWebCollectionBinding | None
    selection: OfficialHostSelection | None
    omission: (
        Literal["metadata_unavailable", "base_game_only", "no_eligible_official_host"]
        | None
    )


def prepare_official_web_search(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    worker: ProductJobExecution,
    *,
    now: datetime,
) -> PreparedOfficialWebSearch:
    """Reuse saved identity and custody; do not manufacture another source."""
    execution, attempt = captured.execution, captured.attempt
    web = execution.policy.official_web
    if execution.version != "automatic-research-plan-v7" or web is None:
        raise ValueError("This execution has no official-web discovery plan.")
    # Includes current policy, exact original bytes, B custody, stage inventory
    # and the original phase's saved handoff, even when no official host exists.
    prepare_news_phase(captured, context, current_policy, quote, checkpoint, now=now)
    phase = checkpoint.current
    assert phase is not None
    deadline = phase.started_at + timedelta(seconds=WEB_SEARCH_WINDOW_SECONDS)
    if (
        worker.product != context
        or worker.authorization.owner != context.owner_user_id
        or worker.authorization.admission_deadline < deadline
    ):
        raise SessionAuthorizationRequired()
    if deadline > phase.deadline_at or execution.budget.official_web_seconds != 270:
        raise ValueError("Web discovery differs from its frozen phase inventory.")
    if now >= deadline:
        raise OfficialWebExecutionExpired("The original web search window expired.")
    if tuple(row.reservation for row in attempt.source_charges) != (
        execution.budget.source_reservations
    ):
        raise ValueError("Web discovery requires the original source reservations.")
    charge = next(
        row
        for row in attempt.source_charges
        if row.reservation.source == "official_web_search"
    )
    if charge.receipt is not None or charge.cancelled_at is not None:
        raise ValueError("Registered or cancelled discovery requires recovery.")
    # The parent checks the hash before this parse. Never accept a URL or a
    # projection supplied separately by the browser or reconstructed in memory.
    original = JointReportExport.model_validate_json(captured.original_bytes)
    source = next(
        (row for row in original.report.source_records if row.stream == "wikidata"),
        None,
    )
    projection = original.wikidata_projection
    if source is None or projection is None:
        return PreparedOfficialWebSearch(None, None, "metadata_unavailable")
    selection = select_official_web_hosts(
        original.descriptor.scope, source, projection, now=now
    )
    if selection.request is None:
        assert selection.reason != "available"
        return PreparedOfficialWebSearch(None, selection, selection.reason)
    permission = web.provider_permission.for_execution(deadline)
    binding = OfficialWebCollectionBinding(
        owner_user_id=context.owner_user_id,
        attempt_id=context.attempt_id,
        request_sha256=context.request_sha256,
        parent_execution_sha256=execution.sha256,
        policy_sha256=current_policy.sha256,
        operation_id=uuid5(
            context.attempt_id, "official-web:search:" + execution.sha256
        ),
        session_id=worker.authorization.session,
        worker_id=worker.worker_id,
        fence=worker.fence,
        request=selection.request,
        supplier_quote=web.search_quote,
        provider_permission=permission,
        page_permissions=(),
        created_at=phase.started_at,
        deadline_at=deadline,
    )
    binding.require_current(
        worker,
        request=selection.request,
        parent_execution_sha256=execution.sha256,
        policy_sha256=current_policy.sha256,
        supplier_quote=web.search_quote,
        provider_permission=permission,
        page_permissions=(),
        now=now,
    )
    return PreparedOfficialWebSearch(binding, selection, None)
