"""Rebuild collected C input after a sealed accounting wait, without recapture.

Old source identities remain historical data. The current worker must keep its
own session/fence; SQL independently verifies both origins before model work or
publication. No permission, receipt, deadline or product attempt is recreated.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import ProductJobExecution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.event_accounting_wait import (
    require_event_accounting_custody,
)
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    prepare_event_model_input,
    rebuild_event_model_input,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.news_projection_custody import (
    RetainedNewsProjection,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
)
from game_market_intel.research_reports.official_web_accounting_wait import (
    WEB_ACCOUNTING_WAIT_SECONDS,
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.official_web_daily import (
    apply_official_web_journal,
)
from game_market_intel.research_reports.official_web_search_custody import (
    derive_official_web_search,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)


def prepare_retained_event_input(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    worker: ProductJobExecution,
    journal: NewsCollectionRun,
    projections: tuple[RetainedNewsProjection, ...],
    search: OfficialWebCollectionRecord | None,
    extraction: OfficialWebCollectionRecord | None,
    *,
    now: datetime,
    accounting_wait: OfficialWebAccountingWait | None = None,
) -> PreparedEventInput:
    """Use the original worker or an independently sealed, settled recovery."""
    utc(now)
    if accounting_wait is None:
        return prepare_event_model_input(
            captured,
            context,
            current_policy,
            quote,
            checkpoint,
            worker,
            journal,
            projections,
            search,
            extraction,
            now=now,
        )
    waiting = OfficialWebAccountingWait.model_validate_json(
        accounting_wait.model_dump_json()
    )
    execution, attempt = captured.execution, captured.attempt
    execution.require_bound(context, current_policy, now)
    checkpoint.require_bound(context, quote, execution, attempt)
    phase = checkpoint.current
    if (
        worker.product != context
        or worker.authorization.owner != context.owner_user_id
        or worker.authorization.admission_deadline <= now
    ):
        raise SessionAuthorizationRequired()
    if (
        execution.budget.official_web_accounting_seconds != WEB_ACCOUNTING_WAIT_SECONDS
        or waiting.policy != execution.budget.official_web_accounting_wait
        or waiting.after_event_review
        or waiting.context != context
        or waiting.close_reason != "ready"
        or waiting.closed_at is None
        or waiting.closed_at > now
        or phase is None
        or not phase.started_at <= now < phase.deadline_at
        or tuple(row.reservation for row in attempt.source_charges)
        != execution.budget.source_reservations
    ):
        raise ValueError("Recovered events require a ready original accounting wait.")
    rows = tuple(row for row in (search, extraction) if row is not None)
    reference = waiting.sources[0]
    origin = next(
        (
            row.binding
            for row in rows
            if row.binding.operation_id == reference.operation_id
        ),
        None,
    )
    if (
        origin is None
        or origin.sha256 != reference.binding_sha256
        or worker.fence <= origin.fence
        or any(
            (row.binding.session_id, row.binding.worker_id, row.binding.fence)
            != (origin.session_id, origin.worker_id, origin.fence)
            or (row.completed_at is not None and row.completed_at > waiting.opened_at)
            for row in rows
        )
    ):
        raise ValueError("Recovered events differ from the sealed source origin.")
    discovered = derive_official_web_search(
        captured,
        context,
        current_policy,
        quote,
        checkpoint,
        session_id=origin.session_id,
        worker_id=origin.worker_id,
        fence=origin.fence,
        now=phase.started_at,
    )
    prepared = rebuild_event_model_input(
        captured,
        context,
        current_policy,
        quote,
        checkpoint,
        discovered,
        journal,
        projections,
        search,
        extraction,
        now=now,
    )
    require_event_accounting_custody(waiting, prepared, now=now)
    prepared._current(now, require_records=False)
    # A provider receipt in memory is insufficient: the independently captured
    # product journal must already contain that exact posted fee/assessment.
    for row in prepared.web:
        if (
            apply_official_web_journal(
                attempt, row, policy_sha256=current_policy.sha256, now=now
            )
            != attempt
        ):
            raise ValueError("Recovered events lack the posted source accounting.")
    return prepared
