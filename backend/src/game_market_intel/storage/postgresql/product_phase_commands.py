"""Fixed successor phase commands; no clocks, references or receipt input."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.product_job_phase_schema import (
    MAX_CHECKPOINT_BYTES,
)

_COMMANDS = {
    "read": text("SELECT gmi.read_product_job_checkpoint(:owner,:request)"),
    "enter": text("SELECT gmi.enter_product_job_next_phase(:owner,:request)"),
    "commercial_target": text(
        "SELECT gmi.handoff_product_job_commercial(:owner,:request,'commercial_target')"
    ),
    "commercial_comparisons": text(
        "SELECT gmi.handoff_product_job_commercial"
        "(:owner,:request,'commercial_comparisons')"
    ),
    "research": text("SELECT gmi.handoff_product_job_research(:owner,:request)"),
    "competition_collection": text(
        "SELECT gmi.handoff_product_job_collection(:owner,:request)"
    ),
    "news": text("SELECT gmi.handoff_product_job_news(:owner,:request)"),
    "strategy": text("SELECT gmi.handoff_product_job_strategy(:owner,:request)"),
    "translation": text("SELECT gmi.handoff_product_job_translation(:owner,:request)"),
}


def execution_phase(
    session: Session, context: ProductExecutionContext, command: str
) -> bytes:
    worker = current_product_job_execution(context.owner_user_id)
    if (
        command not in _COMMANDS
        or worker is None
        or worker.product != context
        or worker.authorization.owner != context.owner_user_id
    ):
        raise PersistenceValidationError()
    raw = session.scalar(
        _COMMANDS[command],
        {"owner": context.owner_user_id, "request": context.attempt_id},
    )
    if (
        not isinstance(raw, (bytes, memoryview))
        or not 1 <= len(raw) <= MAX_CHECKPOINT_BYTES
    ):
        raise PersistenceValidationError()
    return bytes(raw)
