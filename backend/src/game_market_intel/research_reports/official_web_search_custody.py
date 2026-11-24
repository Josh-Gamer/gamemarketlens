"""Re-derive immutable web search custody; never grant source dispatch.

Historical session/worker/fence identifiers are data, not a restored execution
context. Registration separately requires a live worker and unused reservation.
Recovery must independently prove the sealed original and current authority.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid5

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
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
    select_saved_official_sites,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired

# First of two queue90/service30 windows; the final 30 seconds belong to
# completion. Neither a delayed preparation nor a retry starts these anew.
WEB_SEARCH_WINDOW_SECONDS = 120


def official_web_use_end(phase_started_at: datetime) -> datetime:
    """Cover the original search and extraction windows, including their waits."""
    return phase_started_at + timedelta(seconds=2 * WEB_SEARCH_WINDOW_SECONDS)


@dataclass(frozen=True, slots=True)
class PreparedOfficialWebSearch:
    binding: OfficialWebCollectionBinding | None
    selection: OfficialHostSelection | None
    omission: (
        Literal["metadata_unavailable", "base_game_only", "no_eligible_official_host"]
        | None
    )


def derive_official_web_search(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    *,
    session_id: UUID,
    worker_id: UUID,
    fence: int,
    now: datetime,
) -> PreparedOfficialWebSearch:
    """Compare saved identity at a supplied historical time; no I/O authority."""
    execution = captured.execution
    web = execution.policy.official_web
    if execution.version != "automatic-research-plan-v7" or web is None:
        raise ValueError("This execution has no official-web discovery plan.")
    # Includes current policy, exact original bytes, B custody, stage inventory
    # and the original phase's saved handoff, even when no official host exists.
    prepare_news_phase(captured, context, current_policy, quote, checkpoint, now=now)
    phase = checkpoint.current
    assert phase is not None
    deadline = phase.started_at + timedelta(seconds=WEB_SEARCH_WINDOW_SECONDS)
    if deadline > phase.deadline_at or execution.budget.official_web_seconds != 270:
        raise ValueError("Web discovery differs from its frozen phase inventory.")
    if now >= deadline:
        raise OfficialWebExecutionExpired("The original web search window expired.")
    # The parent checks the hash before this parse. Never accept a URL or a
    # projection supplied separately by the browser or reconstructed in memory.
    original = JointReportExport.model_validate_json(captured.original_bytes)
    if captured.site_receipt is not None:
        captured.site_receipt.require_request(
            context, execution.sha256, captured.attempt.original, web
        )
    if web.host_sources is not None:
        selection = select_saved_official_sites(
            original,
            now=now,
            web_policy=web,
            phase_started_at=phase.started_at,
            required_until=official_web_use_end(phase.started_at),
            request_receipt=captured.site_receipt,
        )
    else:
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
        session_id=session_id,
        worker_id=worker_id,
        fence=fence,
        request=selection.request,
        supplier_quote=web.search_quote,
        provider_permission=permission,
        page_permissions=(),
        created_at=phase.started_at,
        deadline_at=deadline,
    )
    return PreparedOfficialWebSearch(binding, selection, None)
