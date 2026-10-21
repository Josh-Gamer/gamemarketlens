"""Atomic undispatched starts against real restricted SQL and synthetic inputs."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    compile_research_plan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.owner_context import (
    set_transaction_local_owner_context,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.automatic_plan_pg import transaction
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.product_job_claim_cases import ADMIT, CANCEL, CLAIM
from tools.verification.product_job_endpoint_cases import CONFIGURE, CONTROL
from tools.verification.product_job_execution_cases import verify as execution_cases
from tools.verification.product_job_publication_cases import verify as publication_cases
from tools.verification.product_job_recovery_cases import verify_started
from tools.verification.product_job_schema_cases import rejected
from tools.verification.product_job_source_cases import verify as source_cases
from tools.verification.product_job_worker_cases import verify as worker_cases

START = "SELECT gmi.start_product_job(:owner,:request,:worker,:fence,:started,:plan)"
FENCE = (
    "SELECT NULLIF(current_setting('app.product_job_worker',true),''),"
    "NULLIF(current_setting('app.product_job_fence',true),'')"
)


def verify(resources, proofs, parameters, cost):
    admin, runtime, *_ = resources
    proof = proofs[4]
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(
                    dict(
                        control,
                        revision=control["revision"] + 1,
                        accepting=True,
                        claiming=True,
                    )
                ),
            ),
        )
    p, quote = parameters(proof)
    stored = StoredProductCommand.model_validate_json(p["command"])
    assert stored.command.kind == "report"
    with transaction(runtime, proof) as s:
        assert s.scalar(text(ADMIT), p)["accepted"]
    with runtime.authenticated_engine.begin() as c:
        lease = c.scalar(text(CLAIM), dict(worker=uuid4()))
    assert lease["request_id"] == str(p["request"])
    with transaction(runtime, proof) as s:
        now = s.scalar(text("SELECT clock_timestamp()"))
        policy = UniformResearchPolicy.model_validate_json(
            s.scalar(text("SELECT gmi.read_uniform_research_policy(:owner)"), p)
        )
    plan = compile_research_plan(
        policy,
        ProductExecutionContext(proof.owner, p["request"], p["hash"]),
        stored.command.identity.scope.research_object,
        cost,
        translation_cost=None,
        authorization=proof,
        now=now,
    )
    quote.require_same_plan(ProductJobQuote.automatic(plan))
    args = dict(
        owner=proof.owner,
        request=p["request"],
        worker=lease["worker_id"],
        fence=lease["fence"],
        started=now,
        plan=canonical(plan),
    )
    before = snapshot_data(admin)
    for change in (
        dict(worker=uuid4()),
        dict(fence=lease["fence"] + 1),
        dict(started=now - timedelta(minutes=1)),
        dict(plan=None),
        dict(
            plan=canonical(plan.model_copy(update={"selected_object_sha256": "f" * 64}))
        ),
    ):
        with transaction(runtime, proof) as s:
            rejected(s, START, args | change, "P0001")
    for engine in (
        runtime.pre_auth_engine,
        runtime.auth_engine,
        runtime.operator_engine,
    ):
        with engine.begin() as c:
            rejected(c, START, args, "42501")
    with runtime.authenticated_engine.begin() as c:
        rejected(c, START, args, "P0001")
    with transaction(runtime, proofs[3]) as s:
        rejected(s, START, args, "P0001")
    assert snapshot_data(admin) == before

    # Fault injection adds a stricter temporary CHECK, never disables a guard.
    # It fails after plan/job/day writes. The function statement must undo them;
    # the outer transaction then removes the test-only constraint as well.
    with admin.connect() as c:
        c.exec_driver_sql(
            "ALTER TABLE gmi.daily_product_attempts ADD CONSTRAINT queue_test_fault "
            "CHECK(false) NOT VALID"
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with authorization_scope(proof), Session(bind=c) as s:
            set_transaction_local_owner_context(s, proof.owner)
            bind_transaction_authorization(s, proof.owner)
            context = s.execute(text(FENCE)).one()
            rejected(s, START, args, "23514")
            assert s.execute(text(FENCE)).one() == context
        c.exec_driver_sql("RESET ROLE")
        assert c.scalar(
            text(
                "SELECT reservation_pending FROM gmi.product_jobs "
                "WHERE request_id=:request"
            ),
            p,
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.automatic_research_plans "
                    "WHERE attempt_id=:request"
                ),
                p,
            )
            == 0
        )
        c.rollback()
    assert snapshot_data(admin) == before

    barrier = Barrier(2)

    def start(_):
        with transaction(runtime, proof) as s:
            context = s.execute(text(FENCE)).one()
            barrier.wait(timeout=10)
            result = s.scalar(text(START), args)
            assert s.execute(text(FENCE)).one() == context
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(start, range(2)))
    assert sorted(r["replayed"] for r in results) == [False, True]
    assert all(r["started"] for r in results)
    assert results[0]["attempt"] == results[1]["attempt"]
    attempt = ProductAttempt.model_validate_json(json.dumps(results[0]["attempt"]))
    assert attempt.attempt_id == p["request"] and attempt.created_at == now
    # Existing journal writes serialize the typed model; immutable bindings must
    # already use the same UTC representation, not PostgreSQL's +00:00 spelling.
    assert json.loads(attempt.model_dump_json()) == results[0]["attempt"]
    assert attempt.stages == quote.stages and attempt.execution_budget == plan.budget
    assert not attempt.dispatched and attempt.spent_units == 0
    assert attempt.expires_at == now + timedelta(seconds=quote.execution_seconds)
    with transaction(runtime, proof) as s:
        assert s.scalar(text("SELECT gmi.read_product_job_holds(:owner)"), p) == []
        usage = DailyUsage.model_validate_json(
            json.dumps(
                s.scalar(
                    text(
                        "SELECT usage FROM gmi.daily_product_days "
                        "WHERE owner_user_id=:owner AND day=:day"
                    ),
                    dict(owner=proof.owner, day=now.date()),
                )
            )
        )
        assert usage.reserved_reports == usage.reserved_attempts == 1
        assert usage.paid_attempts == usage.successful_reports == usage.spent_units == 0
        assert usage.held_units == quote.risk_units
    with admin.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.daily_product_events "
                    "WHERE attempt_id=:request"
                ),
                p,
            )
            == 1
        )
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM gmi.product_job_events "
                    "WHERE request_id=:request AND phase='preparation'"
                ),
                p,
            )
            == 1
        )
    after = snapshot_data(admin)
    changed = {
        "product_jobs",
        "product_job_events",
        "daily_product_attempts",
        "daily_product_days",
        "daily_product_events",
        "automatic_research_plans",
    }
    assert all(after[k] == v for k, v in before.items() if k not in changed)
    fenced = worker_cases(resources, proof, args, lease)
    fenced.extend(execution_cases(resources, proof, args, p["hash"]))
    fenced.extend(source_cases(resources, proof, args, p["hash"], stored, proofs[3]))
    fenced.extend(
        publication_cases(resources, proof, args, p["hash"], stored, proofs[3])
    )
    fenced.extend(verify_started(resources, proof, args))
    # Explicit authentication pause remains a fixture; orphan fencing above is real.
    # Reauthorization must retain its original clock and go to reconciliation,
    # never directly queue the paid/product work as a new execution.
    with admin.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(
            text(
                "UPDATE gmi.product_jobs SET revision=revision+1,"
                "state='awaiting_auth',fence=fence+1,worker_id=NULL,"
                "claimed_at=NULL,lease_expires_at=NULL "
                "WHERE owner_user_id=:owner AND request_id=:request"
            ),
            p,
        )
    paused = snapshot_data(admin)
    with transaction(runtime, proof) as s:
        resumed = s.scalar(
            text("SELECT gmi.reauthorize_product_job(:owner,:request)"), p
        )
        assert resumed["state"] == "recovering"
        for field in ("execution_started_at", "execution_deadline", "wait_deadline"):
            assert resumed[field] == results[0]["job"][field]
        rejected(s, START, args, "P0001")
    resumed_snapshot = snapshot_data(admin)
    assert all(
        resumed_snapshot[k] == v
        for k, v in paused.items()
        if k not in {"product_jobs", "product_job_events"}
    )
    with transaction(runtime, proof) as s:
        cancelled = s.scalar(text(CANCEL), p)
        assert cancelled["state"] == "recovering"
        rejected(s, START, args, "P0001")
    with runtime.operator_engine.begin() as c:
        control = c.scalar(text(CONTROL), dict(request=uuid4()))
        c.scalar(
            text(CONFIGURE),
            dict(
                request=uuid4(),
                expected=control["revision"],
                value=json.dumps(
                    dict(
                        control,
                        revision=control["revision"] + 1,
                        accepting=False,
                        claiming=False,
                    )
                ),
            ),
        )
    return fenced + [
        "start requires current owner/session/lease and unchanged accepted plan",
        "injected late INSERT failure rolls back plan, job, usage and journals",
        "concurrent start converts one pending hold into one daily attempt and plan",
        "start counts no paid attempt or success; fee/slot journals stay unchanged",
        "started reauthorization preserves execution time and returns to recovery",
        "cancelled start remains recovering and the former worker cannot restart",
    ]
