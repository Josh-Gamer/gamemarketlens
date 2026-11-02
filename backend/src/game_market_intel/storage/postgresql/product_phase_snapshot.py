"""One guarded snapshot of a phase's immutable plan, fee journal and checkpoint.

The caller retains the established execution lock through the subsequent handoff.
This batches existing reads; it adds no SQL function, permission, dispatch or lease.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.postgresql.product_job_phase_schema import (
    MAX_CHECKPOINT_BYTES,
)

_READ = text(
    "SELECT gmi.read_automatic_research_plan(:owner,:request), "
    "a.day,a.revision,a.state,gmi.read_product_job_checkpoint(:owner,:request) "
    "FROM gmi.daily_product_attempts a "
    "WHERE a.owner_user_id=:owner AND a.attempt_id=:request"
)


@dataclass(frozen=True, slots=True, repr=False)
class ProductPhaseSnapshot:
    plan: bytes
    attempt: ProductAttempt
    checkpoint: bytes


def capture_phase(
    session: Session, context: ProductExecutionContext
) -> ProductPhaseSnapshot:
    worker = current_product_job_execution(context.owner_user_id)
    if (
        worker is None
        or worker.product != context
        or worker.authorization.owner != context.owner_user_id
    ):
        raise PersistenceValidationError()
    row = session.execute(
        _READ, {"owner": context.owner_user_id, "request": context.attempt_id}
    ).one_or_none()
    if row is None:
        raise PersistenceValidationError()
    plan, day, revision, raw, checkpoint = row
    if (
        type(plan) is not bytes
        or not 1 <= len(plan) <= 65536
        or type(revision) is not int
        or revision < 1
        or not isinstance(checkpoint, (bytes, memoryview))
        or not 1 <= len(checkpoint) <= MAX_CHECKPOINT_BYTES
    ):
        raise PersistenceValidationError()
    try:
        attempt = ProductAttempt.model_validate_json(json.dumps(raw))
    except (TypeError, ValueError):
        raise PersistenceValidationError() from None
    if (
        attempt.owner_user_id != context.owner_user_id
        or attempt.attempt_id != context.attempt_id
        or attempt.request_sha256 != context.request_sha256
        or attempt.window.day != day
    ):
        raise PersistenceValidationError()
    return ProductPhaseSnapshot(plan, attempt, bytes(checkpoint))
