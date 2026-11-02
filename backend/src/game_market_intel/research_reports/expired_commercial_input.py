"""Reconstruct expired commercial scope without creating dispatch authority.

Used only for expiry closure after an independently protected database capture.
The original clock is used for deterministic reconstruction, while current
policy, product and session authority are checked at the actual observation time.
No registration, source call, fee release or sealed outcome is created here.
"""

from __future__ import annotations

from datetime import datetime

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    bind_gamalytic_comparisons,
)
from game_market_intel.research_reports.automatic_gamalytic_input import (
    AutomaticGamalyticTargetInput,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    CommercialPreview,
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)


def reconstruct_expired_commercial_scope(
    raw: object,
    execution: AutomaticResearchPlan,
    attempt: ProductAttempt,
    checkpoint: ProductJobCheckpoint,
    context: ProductExecutionContext,
    quote: ProductJobQuote,
    stored: StoredProductCommand,
    current_policy: UniformResearchPolicy,
    *,
    authorization: BusinessSessionAuthorization | None,
    now: datetime,
) -> GamalyticPhaseBinding:
    """Return the original inventory, never evidence that it was registered.

    The caller must independently prove absent/consistent SQL journals and seal
    an omission atomically. Reconstructed expired calls cannot be dispatched;
    current collection admission continues to reject their original deadlines.
    """
    utc(now)
    execution.require_bound(context, current_policy, now)
    checkpoint.require_bound(context, quote, execution, attempt)
    phase = checkpoint.current
    if (
        execution.version
        not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
        or phase is None
        or phase.phase not in {"commercial_target", "commercial_comparisons"}
        or not phase.deadline_at <= now < checkpoint.execution_deadline
        or attempt.closed_at is not None
        or attempt.result is not None
    ):
        raise ValueError("Commercial expiry requires an unfinished expired phase.")
    if (
        authorization is None
        or authorization.owner != context.owner_user_id
        or authorization.admission_deadline <= now
    ):
        raise SessionAuthorizationRequired()

    preview: CommercialPreview
    if phase.phase == "commercial_target":
        target = AutomaticGamalyticTargetInput.capture(raw)
        if (
            target.execution != execution
            or target.attempt != attempt
            or target.quote != quote
            or target.checkpoint != checkpoint
            or target.stored != stored
        ):
            raise ValueError("Expired commercial custody differs.")
        preview = target.prepare(
            context,
            current_policy,
            authorization=authorization,
            now=phase.started_at,
        )
    else:
        saved = AutomaticNewsInput.capture(raw)
        if saved.execution != execution or saved.attempt != attempt:
            raise ValueError("Expired commercial custody differs.")
        preview = bind_gamalytic_comparisons(
            saved,
            context,
            current_policy,
            quote,
            checkpoint,
            authorization=authorization,
            now=phase.started_at,
        )
    return GamalyticPhaseBinding.bind(execution, preview)
