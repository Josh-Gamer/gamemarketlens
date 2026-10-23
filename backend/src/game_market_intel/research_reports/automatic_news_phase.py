"""Prepare C against an immutable phase receipt; no SQL or dispatch authority.

The worker must read the quote, checkpoint and input through authenticated
storage, close that read transaction, then use this deterministic preparation.
Registration still has to prove the exact saved custody and current lease
under its restricted SQL guard. This module cannot enter, advance or renew a
phase, authorize an account or suppress a fee/permission failure.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_plan import AutomaticNewsBinding
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)


def prepare_news_phase(
    captured: AutomaticNewsInput,
    context: ProductExecutionContext,
    current_policy: UniformResearchPolicy,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    *,
    now: datetime,
) -> AutomaticNewsBinding:
    """Preserve the first-entry source window and all later-phase headroom."""
    utc(now)
    checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint.model_dump_json())
    checkpoint.require_bound(context, quote, captured.execution, captured.attempt)
    phase = checkpoint.current
    if (
        phase is None
        or phase.phase != "news"
        or not phase.started_at <= now < phase.deadline_at
    ):
        raise ValueError("News requires its entered, unexpired phase.")
    references = [
        row for row in checkpoint.completed if row.phase == "competition_collection"
    ]
    if captured.target.plan is None:
        if references:
            raise ValueError("Original-only news has unexpected collection custody.")
    else:
        collection = captured.collection
        if (
            len(references) != 1
            or collection is None
            or references[0].reference.operation_id != captured.run_id
            or references[0].reference.content_sha256 != collection.bundle_sha256
            or collection.closed_at is None
            or collection.closed_at > references[0].completed_at
        ):
            raise ValueError("News checkpoint differs from its saved collection.")
    binding = captured.prepare(
        context, current_policy, now=now, started_at=phase.started_at
    )
    if binding.plan is not None and binding.plan.deadline_at > phase.deadline_at:
        raise ValueError("News source and model budget exceeds its frozen phase.")
    return binding
