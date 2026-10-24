"""Native C application transactions against the exact temporary candidate.

The candidate catalog callback is a verifier-only fixture, not SC42 admission.
All UoWs, repositories, typed daily transitions, SQL guards and commits are real.
No runtime grant, worker transport or successor adoption is claimed. Publication
uses its own application boundary; the enclosing verifier rolls back every
synthetic row and definition.
"""

import json
from contextlib import contextmanager
from datetime import datetime
from unittest.mock import patch
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.orm import sessionmaker

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.news_cost_execution import (
    NewsModelCostExecution,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.session_families import (
    AuthenticatedPostgresqlSessionFactory,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.c_news_model_cost_cases import COST, ROW, TICKET
from tools.verification.c_phase_handoff_cases import ACCOUNTING
from tools.verification.c_phase_handoff_cases import ROW as JOB
from tools.verification.product_jobs_pg import function_inventory


def snapshot(c, p):
    return (
        c.execute(ACCOUNTING, p).one(),
        c.execute(COST, p).one(),
        c.execute(ROW, p).one(),
        c.execute(TICKET, p).one(),
        c.scalar(JOB, p),
        c.execute(
            text(
                "SELECT stage,binding,observation FROM gmi.model_executions "
                "WHERE kind='news' AND operation_id=:operation ORDER BY stage"
            ),
            p,
        ).all(),
        c.scalar(
            text(
                "SELECT count(*) FROM gmi.daily_product_events "
                "WHERE owner_user_id=:owner AND attempt_id=:request"
            ),
            p,
        ),
    )


@contextmanager
def fail_after(c, marker):
    reached = []

    def inject(_connection, _cursor, statement, _parameters, _context, _many):
        if marker in statement:
            reached.append(True)
            raise RuntimeError("Injected C transaction failure")

    event.listen(c, "after_cursor_execute", inject)
    try:
        yield reached
    finally:
        event.remove(c, "after_cursor_execute", inject)


@contextmanager
def application(c, p):
    """Exact synthetic authority and application UoWs, never production admission."""
    job = c.scalar(JOB, p)
    idle = c.scalar(
        text(
            "SELECT idle_expires_at FROM gmi.application_sessions "
            "WHERE user_id=:owner AND session_id=:session"
        ),
        dict(owner=p["owner"], session=UUID(job["session_id"])),
    )
    proof = BusinessSessionAuthorization(
        p["owner"],
        UUID(job["session_id"]),
        bytes.fromhex(job["credential_digest"][2:]),
        datetime.fromisoformat(job["session_deadline"]),
        job["session_policy"],
        idle,
    )
    lease = ProductJobLease(
        owner_user_id=p["owner"],
        request_id=p["request"],
        request_sha256=p["hash"],
        worker_id=p["worker"],
        fence=p["fence"],
        claimed_at=datetime.fromisoformat(job["claimed_at"]),
        expires_at=datetime.fromisoformat(job["lease_expires_at"]),
    )
    sessions = AuthenticatedPostgresqlSessionFactory(
        sessionmaker(bind=c, join_transaction_mode="create_savepoint")
    )

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            sessions, owner_user_id=owner
        )

    # The parent verifier first admits SC42, applies checked literal transforms,
    # and verifies their exact ACL/definition delta. Recheck this exact temporary
    # inventory for every application transaction; never admit it in runtime.
    candidate = function_inventory(c)

    def admit_candidate(connection):
        assert connection is c and function_inventory(connection) == candidate
        return "gml-security-v42-durable-artwork"

    with (
        patch(
            "game_market_intel.storage.postgresql.daily_product_admission."
            "admit_product_execution_catalog",
            admit_candidate,
        ),
        product_job_execution_scope(
            lease, proof, now=c.scalar(text("SELECT clock_timestamp()"))
        ),
    ):
        yield factory, proof


def verify(c, p):
    frozen = NewsModelBinding.model_validate_json(p["binding"])
    before = snapshot(c, p)
    completion_passed = []
    from game_market_intel.research_reports.automatic_news_inputs import (
        AutomaticNewsInput,
    )

    precaptured = AutomaticNewsInput.capture(
        c.scalar(
            text(
                "SELECT gmi.read_automatic_news_input(:owner,:request,"
                "(SELECT execution_sha256 FROM gmi.news_collection_runs "
                "WHERE owner_user_id=:owner AND attempt_id=:request))"
            ),
            p,
        )
    )
    with application(c, p) as (factory, proof):
        notices = []
        recorder = BoundModelExecution(
            factory,
            "news",
            frozen.operation_id,
            frozen.owner_user_id,
            proof,
            on_change=lambda: notices.append(True),
        )
        operation = ResearchCostOperation(
            frozen.operation_id,
            frozen.owner_user_id,
            frozen.cost,
            authorization=proof,
            execution=recorder,
        )
        execution = NewsModelCostExecution(factory, operation, frozen)
        execution.require_news(frozen)
        assert snapshot(c, p) == before and not notices
        with c.begin_nested() as lifecycle:
            for index, stage in enumerate(("extraction", "synthesis"), 1):
                request = ModelRequestBinding(
                    operation_id=frozen.operation_id,
                    stage=stage,
                    model=frozen.cost.model,
                    request_sha256=("a" if index == 1 else "b") * 64,
                )
                unchanged = snapshot(c, p)
                notification_count = len(notices)
                # These fail after real writes, including the final daily event.
                # Every earlier fee, receipt, checkpoint and counter must roll back.
                for marker in (
                    "SELECT gmi.news_model_cost_command",
                    "SELECT gmi.record_model_execution",
                    "INSERT INTO gmi.daily_product_events",
                ):
                    with fail_after(c, marker) as reached:
                        try:
                            execution.dispatch_product(operation, request)
                        except ResearchCostUnavailable:
                            assert reached == [True]
                        else:
                            raise AssertionError("Injected dispatch returned a permit")
                    assert snapshot(c, p) == unchanged
                    assert len(notices) == notification_count
                    assert recorder._uncalled is None
                execution.dispatch_product(operation, request)
                assert len(notices) == notification_count + 1
                assert recorder._uncalled == request
                current = snapshot(c, p)
                attempt = ProductAttempt.model_validate_json(json.dumps(current[0][0]))
                root = ProductAttempt.model_validate_json(json.dumps(before[0][0]))
                assert attempt.stages[:2] == root.stages[:2]
                assert attempt.original == root.original and attempt.result is None
                assert current[4]["phase"] == stage
                assert current[0][1]["paid_attempts"] == before[0][1]["paid_attempts"]
                assert current[0][1]["successful_reports"] == 0
                recorder.invoked(request)
                recorder.observe(
                    ModelExecutionObservation(
                        binding=request,
                        response_id=f"resp_synthetic_c_uow_{index}",
                        status="completed",
                        response_sha256="c" * 64,
                    )
                )
                execution.settle(operation, stage, index)
                assert recorder._uncalled is None
            execution.close(operation)
            after = snapshot(c, p)
            daily = DailyUsage.model_validate_json(json.dumps(after[0][1]))
            assert after[0][0]["result"] is None
            assert after[0][0]["closed_at"] is None
            assert daily.paid_attempts == before[0][1]["paid_attempts"]
            assert daily.successful_reports == 0
            assert daily.spent_units == before[0][1]["spent_units"] + 3
            assert daily.held_units == (
                before[0][1]["held_units"] - frozen.reservation_usd_nano
            )
            assert after[1] == (
                before[1][0] + 3,
                before[1][1] - frozen.reservation_usd_nano,
                before[1][2] - 1,
            )
            assert after[2][3:7] == ("settled", "settled", True, True)
            assert after[3][0] == "finished"
            from tools.verification.c_news_completion_cases import verify as completion

            completion_passed = completion(c, p)
            from tools.verification.c_news_publication_uow_cases import (
                verify as publish,
            )

            run = c.scalar(
                text(
                    "SELECT run_id FROM gmi.news_collection_runs "
                    "WHERE owner_user_id=:owner AND attempt_id=:request"
                ),
                p,
            )
            with factory(p["owner"]) as uow:
                journal = uow.news_collection.read(
                    precaptured.attempt.original.report_id, run
                )
            completion_passed.extend(publish(c, p, precaptured, journal, reviewed=True))
            lifecycle.rollback()
    assert snapshot(c, p) == before
    return [
        "C real UoWs atomically persist dispatch, request, phase and daily claim",
        "C post-write faults restore fees, receipts, job, journal and counters",
        "C real UoW settlement preserves root, one attempt and no final success",
        "C UoW catalog fixture is exact but not frozen successor/runtime admission",
    ] + completion_passed
