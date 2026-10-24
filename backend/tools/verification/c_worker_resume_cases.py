"""Candidate restricted resume SQL plus application binding; catalog stays closed."""

import json
from contextvars import Context
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobStarted
from game_market_intel.services.owned_product_job import OwnedProductJobService
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW


def verify(c, claimed):
    # A reclaimed task runs in a fresh worker context, never nested under the
    # completed source/model worker that some fixture callers still retain.
    return Context().run(_verify, c, claimed)


def _verify(c, claimed):
    owner, request = UUID(claimed["owner_user_id"]), UUID(claimed["request_id"])
    p = dict(owner=owner, request=request)
    before = c.execute(ACCOUNTING, p).one()
    checkpoint = bytes(c.scalar(READ, p))
    job = c.scalar(ROW, p)
    expected = c.scalar(
        text(
            "SELECT operation_id FROM gmi.daily_product_operations "
            "WHERE owner_user_id=:owner AND attempt_id=:request AND kind='strategy'"
        ),
        p,
    )
    assert isinstance(expected, UUID)
    claim = ProductJobClaim.decode(
        claimed,
        worker=UUID(claimed["worker_id"]),
        now=c.scalar(text("SELECT clock_timestamp()")),
    )
    previous_role = c.scalar(text("SELECT current_user"))
    assert previous_role == "gmi_auth_function_owner"
    c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
    try:
        with (
            product_job_execution_scope(
                claim.lease, claim.authorization, now=claim.lease.claimed_at
            ),
            Session(bind=c, join_transaction_mode="create_savepoint") as session,
        ):
            bind_transaction_authorization(session, owner)

            def candidate_resume(active):
                assert active == claim
                raw = session.scalar(
                    text(
                        "SELECT gmi.resume_product_job(:owner,:request,:worker,:fence)"
                    ),
                    p | dict(worker=claim.lease.worker_id, fence=claim.lease.fence),
                )
                return ProductJobStarted.model_validate_json(json.dumps(raw))

            # The unfinished successor catalog still correctly refuses the
            # complete repository gateway. Exercise its exact candidate SQL and
            # typed receipt here, not a patched catalog or an adopted gateway.
            work = SimpleNamespace(
                product_jobs=SimpleNamespace(resume=candidate_resume),
                strategy=PostgresqlStrategyRepository(session, owner, lambda: None),
            )
            restored = OwnedProductJobService._resume_report(work, claim)
            assert restored.resumed and not restored.replayed
            assert restored.context == claim.context
            assert restored.automatic_plan is not None
            assert restored.collection_run_id == expected
            assert restored.strategy_plan == restored.automatic_plan.model_plan
            assert restored.attempt == ProductAttempt.model_validate_json(
                json.dumps(before[0])
            )
            session.commit()
    finally:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    assert c.execute(ACCOUNTING, p).one() == before
    assert c.scalar(ROW, p) == job
    assert bytes(c.scalar(READ, p)) == checkpoint
    return "candidate SQL and application binding preserve the original operation"
