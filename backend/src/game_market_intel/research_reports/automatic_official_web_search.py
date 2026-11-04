"""Prepare dispatch only with the current worker and unused source reservation.

Historical reconstruction is shared with recovery, but grants no source call.
SQL still independently rechecks the exact current lease and financial inventory.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.official_web_search_custody import (
    WEB_SEARCH_WINDOW_SECONDS as WEB_SEARCH_WINDOW_SECONDS,
)
from game_market_intel.research_reports.official_web_search_custody import (
    PreparedOfficialWebSearch as PreparedOfficialWebSearch,
)
from game_market_intel.research_reports.official_web_search_custody import (
    derive_official_web_search,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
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
    """A historical binding alone cannot authorize another source request."""
    prepared = derive_official_web_search(
        captured,
        context,
        current_policy,
        quote,
        checkpoint,
        session_id=worker.authorization.session,
        worker_id=worker.worker_id,
        fence=worker.fence,
        now=now,
    )
    phase = checkpoint.current
    assert phase is not None
    deadline = phase.started_at + timedelta(seconds=WEB_SEARCH_WINDOW_SECONDS)
    if (
        worker.product != context
        or worker.authorization.owner != context.owner_user_id
        or worker.authorization.admission_deadline < deadline
    ):
        raise SessionAuthorizationRequired()
    execution, attempt = captured.execution, captured.attempt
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
    binding = prepared.binding
    if binding is not None:
        binding.require_current(
            worker,
            request=binding.request,
            parent_execution_sha256=execution.sha256,
            policy_sha256=current_policy.sha256,
            supplier_quote=binding.supplier_quote,
            provider_permission=binding.provider_permission,
            page_permissions=(),
            now=now,
        )
    return prepared
