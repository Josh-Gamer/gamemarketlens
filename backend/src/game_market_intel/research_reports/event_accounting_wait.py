"""Seal a collected C phase for bounded receipt waiting, not worker admission.

Storage must independently recapture this custody and acknowledge releasing the
product worker. No caller-built seal grants Logs I/O, settlement or model work.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.event_model_input import (
    PreparedEventInput,
    _content_seal,
)
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting_wait import (
    WEB_ACCOUNTING_WAIT_SECONDS,
    OfficialWebAccountingWait,
    WebAccountingReference,
    accounting_window_seconds,
)
from game_market_intel.research_reports.official_web_reconciliation import (
    official_web_log_batch_parameters,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.official_web_request import OfficialWebSearch


def prepare_event_accounting_wait(
    captured: AutomaticNewsInput,
    quote: ProductJobQuote,
    checkpoint: ProductJobCheckpoint,
    prepared: PreparedEventInput,
    *,
    now: datetime,
) -> OfficialWebAccountingWait | None:
    """Freeze only unresolved operations, preserving existing valid source work."""
    utc(now)
    prepared.require_source_custody(now)
    scope = prepared.scope
    execution = captured.execution
    checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint.model_dump_json())
    checkpoint.require_bound(scope.context, quote, execution, captured.attempt)
    phase = checkpoint.current
    if (
        execution.budget.official_web_accounting_seconds != WEB_ACCOUNTING_WAIT_SECONDS
        or scope.parent_execution_sha256 != execution.sha256
        or scope.context.owner_user_id != execution.owner_user_id
        or scope.context.attempt_id != execution.attempt_id
        or scope.context.request_sha256 != execution.request_sha256
        or scope.checkpoint_sha256 != fingerprint(checkpoint.model_dump(mode="json"))
        or phase is None
        or phase.phase != "news"
        or phase.started_at != scope.phase_started_at
        or phase.deadline_at != scope.phase_deadline_at
        or not phase.started_at <= now < phase.deadline_at <= execution.deadline_at
        or prepared.journal.state != "known"
        or prepared.journal.closed_at is None
        or prepared.journal.closed_at > now
    ):
        raise ValueError("Receipt waiting requires the exact opted-in collected phase.")
    pending = tuple(
        row
        for row in prepared.web
        if row.state == "finished"
        and row.money is None
        and row.budget_assessment is None
    )
    if not pending:
        return None
    # Refuse unidentifiable or cross-request calls before scheduling any lookup.
    # An absent provider response ID remains unresolved; it is not free usage.
    official_web_log_batch_parameters(pending)
    headroom = QUEUE_WAIT_SECONDS + MODEL_OPERATION_SECONDS + COMPLETION_SECONDS
    mode = execution.budget.official_web_accounting_wait
    if mode is None:
        raise ValueError("The original plan did not authorize accounting lookups.")
    deadline = min(
        now + timedelta(seconds=accounting_window_seconds(mode)),
        phase.deadline_at - timedelta(seconds=headroom),
    )
    if deadline <= now:
        raise ValueError("Receipt waiting cannot consume remaining model headroom.")
    return OfficialWebAccountingWait(
        version=mode,
        owner_user_id=execution.owner_user_id,
        request_id=execution.attempt_id,
        request_sha256=execution.request_sha256,
        plan_sha256=execution.sha256,
        checkpoint_sha256=scope.checkpoint_sha256,
        news_run_id=prepared.journal.run_id,
        news_collection_sha256=scope.news_collection_sha256,
        sources=tuple(
            WebAccountingReference(
                operation_id=row.binding.operation_id,
                binding_sha256=row.binding.sha256,
                content_sha256=_content_seal(row),
                endpoint="search"
                if isinstance(row.binding.request, OfficialWebSearch)
                else "extract",
            )
            for row in pending
        ),
        opened_at=now,
        deadline_at=deadline,
    )


def require_event_accounting_custody(
    waiting: OfficialWebAccountingWait, prepared: PreparedEventInput, *, now: datetime
) -> None:
    """Check retained identity after receipts change; never infer fee completion."""
    prepared.require_source_custody(now)
    scope = prepared.scope
    rows = {row.binding.operation_id: row for row in prepared.web}
    if (
        waiting.context != scope.context
        or waiting.plan_sha256 != scope.parent_execution_sha256
        or waiting.checkpoint_sha256 != scope.checkpoint_sha256
        or waiting.news_run_id != prepared.journal.run_id
        or waiting.news_collection_sha256 != scope.news_collection_sha256
        or any(
            reference.operation_id not in rows
            or rows[reference.operation_id].binding.sha256 != reference.binding_sha256
            or _content_seal(rows[reference.operation_id]) != reference.content_sha256
            or reference.endpoint
            != (
                "search"
                if isinstance(
                    rows[reference.operation_id].binding.request, OfficialWebSearch
                )
                else "extract"
            )
            for reference in waiting.sources
        )
    ):
        raise ValueError("Receipt waiting no longer matches the retained C sources.")
