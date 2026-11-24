"""Prepare one origin check from an owned saved report before its research handoff.

This is a deterministic input binding. Live dispatch additionally needs the
current worker, source permission and a durable, unused request allowance.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_plan import (
    read_bound_original,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.official_site_verification import (
    RequestSiteCheck,
)
from game_market_intel.research_reports.official_web_identity import (
    select_saved_official_sites,
)
from game_market_intel.research_reports.official_web_search_custody import (
    official_web_use_end,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.sources.official_site_metadata import https_candidate


def prepare_request_site_check(
    context: ProductExecutionContext,
    plan: AutomaticResearchPlan,
    policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    attempt: ProductAttempt,
    original_bytes: bytes,
    *,
    reviewed_stream: str,
    reviewed_game: str,
    reviewed_url: str,
    now: datetime,
) -> RequestSiteCheck | None:
    """Return the saved declaration for the reviewed page, or an ordinary omission."""
    plan.require_bound(context, policy, now)
    checkpoint.require_bound(context, quote, plan, attempt)
    phase = checkpoint.current
    original = attempt.original
    if (
        attempt.closed_at is not None
        or attempt.result is not None
        or original is None
        or phase is None
        or phase.phase != "research"
        or any(
            stage.state != "settled"
            for stage in attempt.stages
            if stage.stage in {"extraction", "synthesis"}
        )
        or not phase.started_at <= original.bound_at <= now < phase.deadline_at
    ):
        raise ValueError("Saved original or active research phase differs.")
    report = read_bound_original(
        plan,
        report_id=original.report_id,
        original_sha256=original.content_sha256,
        original_bytes=original_bytes,
        now=original.bound_at,
    )
    web = policy.official_web
    if web is None or web.host_sources != "verified-official-sites-v3":
        return None
    # The actual news phase will independently enforce its own later window.
    required_until = official_web_use_end(now)
    if required_until >= plan.deadline_at:
        return None
    selection = select_saved_official_sites(
        report, now=now, web_policy=web, required_until=required_until
    )
    for gap in selection.verification_gaps:
        candidate = gap.declaration
        if (
            candidate is not None
            and candidate.identity_stream == reviewed_stream
            and candidate.provider_source_id == reviewed_game
            and https_candidate(candidate.declared_url) == reviewed_url
        ):
            return RequestSiteCheck(
                owner_user_id=context.owner_user_id,
                attempt_id=context.attempt_id,
                request_sha256=context.request_sha256,
                operation_id=RequestSiteCheck.for_request(
                    context.owner_user_id, context.attempt_id
                ),
                plan_sha256=plan.sha256,
                original_sha256=original.content_sha256,
                report_id=original.report_id,
                source_id=gap.source_id,
                locator=gap.locator,
                declaration=candidate,
            )
    return None
