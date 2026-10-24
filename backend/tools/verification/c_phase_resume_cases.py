"""Saved-root reauthentication/continuation in rollback-only synthetic sessions."""

import json
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_job_phase_resume import ENTER
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.product_job_execution_cases import CANCEL, LEASE
from tools.verification.product_job_terminal_cases import write_fixture

RESUME = text("SELECT gmi.resume_product_job(:owner,:request,:worker,:fence)")
ELIGIBLE = text(
    "SELECT gmi.product_job_resumable(j) FROM gmi.product_jobs j "
    "WHERE request_id=:request"
)
EVENTS = text("SELECT count(*) FROM gmi.product_job_events WHERE request_id=:request")


def verify(c, p, proof, paused_content):
    prior = ProductJobCheckpoint.model_validate_json(paused_content)
    completed_count = len(prior.completed)
    paused = c.scalar(ROW, p)
    accounting = c.execute(ACCOUNTING, p).one()
    events = c.scalar(EVENTS, p)
    reauth = text("SELECT gmi.reauthorize_product_job(:owner,:request)")
    assert c.scalar(ELIGIBLE, p)
    with c.begin_nested() as point:
        c.execute(
            text("SELECT set_config('app.current_user_id',:other,true)"),
            dict(other=str(uuid4())),
        )
        denied(c, reauth, p, "access unavailable")
        assert c.scalar(ROW, p) == paused
        point.rollback()
    assert proof.session != UUID(paused["session_id"])
    with (
        authorization_scope(proof),
        Session(bind=c, join_transaction_mode="create_savepoint") as s,
    ):
        bind_transaction_authorization(s, proof.owner)
        s.commit()
    reauthorized = c.scalar(reauth, p)
    assert reauthorized["state"] == "recovering"
    rebound = c.scalar(ROW, p)
    assert rebound["session_id"] == str(proof.session)
    assert rebound["execution_deadline"] == paused["execution_deadline"]
    assert bytes(c.scalar(READ, p)) == paused_content
    assert c.scalar(reauth, p) == reauthorized
    assert c.scalar(EVENTS, p) == events + 1
    # Existing claim owns capacity, current authentication and a new fence.
    claim = c.scalar(
        text("SELECT gmi.claim_product_job(:worker)"), dict(worker=uuid4())
    )
    assert claim["request_id"] == str(p["request"])
    current = p | dict(worker=UUID(claim["worker_id"]), fence=claim["fence"])
    c.execute(
        text(LEASE), dict(worker=str(current["worker"]), fence=str(current["fence"]))
    )
    claimed = c.scalar(ROW, p)
    assert claimed["fence"] == paused["fence"] + 1
    denied(c, RESUME, p, "checkpoint is unavailable")
    assert c.scalar(ROW, p) == claimed
    before_events = c.scalar(EVENTS, p)
    # Exercise hard remaining-budget/session refusal and an error after writing.
    # No session row, real clock, lease duration or production guard is altered.
    original = ENTER.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    variants = (
        (
            "    stamp:=clock_timestamp();",
            "    stamp:=job.execution_deadline;",
            "Remaining phases no longer fit",
        ),
        (
            "    IF session_until IS NULL OR session_until<stamp+",
            "    session_until:=least(session_until,stamp+interval '1 second');\n"
            "    IF session_until IS NULL OR session_until<stamp+",
            "Authentication does not cover",
        ),
        (
            "    RETURN content;",
            "    RAISE EXCEPTION 'Injected phase entry failure';\n    RETURN content;",
            "Injected phase entry failure",
        ),
    )
    for old, new, message in variants:
        assert original.count(old) == 1
        with c.begin_nested() as point:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(text(original.replace(old, new, 1)))
            denied(c, RESUME, current, message)
            assert c.scalar(ROW, p) == claimed
            assert c.scalar(EVENTS, p) == before_events
            assert c.execute(ACCOUNTING, p).one() == accounting
            point.rollback()
    # A revoked uniform policy cannot become resumable.
    with c.begin_nested() as point:
        c.execute(
            text(
                "UPDATE gmi.uniform_research_control SET enabled=false "
                "WHERE singleton=1"
            )
        )
        assert c.scalar(ELIGIBLE, p) is False
        denied(c, RESUME, current, "checkpoint is unavailable")
        point.rollback()
    with c.begin_nested() as point:
        c.execute(text(CANCEL), p)
        assert c.scalar(ELIGIBLE, p) is False
        denied(c, RESUME, current, "checkpoint is unavailable")
        point.rollback()
    with c.begin_nested() as point:
        attempt = ProductAttempt.model_validate_json(json.dumps(accounting[0]))
        dispatched = attempt.dispatch(
            "news_research", c.scalar(text("SELECT clock_timestamp()"))
        )
        write_fixture(c, p, dispatched)
        assert c.scalar(ELIGIBLE, p) is False
        denied(c, RESUME, current, "checkpoint is unavailable")
        point.rollback()
    assert c.execute(ACCOUNTING, p).one() == accounting
    result = c.scalar(RESUME, current)
    assert result["started"] and result["replayed"]
    assert result["collection_run_id"] == (
        str(prior.completed[-1].reference.operation_id)
        if completed_count == 2
        else None
    )
    resumed = c.scalar(ROW, p)
    content = bytes(c.scalar(READ, p))
    receipt = ProductJobCheckpoint.model_validate_json(content)
    receipt.require_continuation(prior)
    assert receipt.completed == prior.completed
    assert receipt.current.phase == receipt.inventory.phases[completed_count].phase
    assert receipt.current.started_at >= prior.completed[-1].completed_at
    assert receipt.execution_deadline == prior.execution_deadline
    assert resumed["revision"] == claimed["revision"] + 1
    assert resumed["fence"] == claimed["fence"] and resumed["state"] == "processing"
    assert c.scalar(EVENTS, p) == before_events + 1
    assert c.execute(ACCOUNTING, p).one() == accounting
    assert c.scalar(RESUME, current) == result
    assert c.scalar(ROW, p) == resumed and bytes(c.scalar(READ, p)) == content
    assert c.scalar(EVENTS, p) == before_events + 1
    assert (
        c.scalar(
            text(
                "SELECT count(*) FROM gmi.daily_product_operations "
                "WHERE attempt_id=:request"
            ),
            p,
        )
        == completed_count
    )
    denied(
        c,
        text(
            "UPDATE gmi.product_jobs SET revision=revision+1,"
            "execution_checkpoint_content=execution_checkpoint_content || "
            "convert_to(' ','UTF8'),"
            "execution_checkpoint_sha256=encode(sha256(execution_checkpoint_content || "
            "convert_to(' ','UTF8')),'hex') WHERE request_id=:request"
        ),
        p,
        "rewrites history",
    )
    assert c.scalar(ROW, p) == resumed
    from tools.verification.c_phase_collection_cases import verify as verify_collection

    # Prove registration after reauthentication here. The primary collection
    # branch covers the entire C/strategy/translation tail once; replaying that
    # unrelated tail inside this savepoint restores an elapsed outer lease.
    registered = verify_collection(c, current, receipt, downstream=False)
    assert c.scalar(ROW, p) == resumed
    assert c.execute(ACCOUNTING, p).one() == accounting
    return [
        *(f"after reauthentication: {item}" for item in registered),
        "new synthetic session rebinds paused task; repeat is idempotent",
        "new worker enters next phase; old fence and history rewrite rejected",
        "phase replay preserves bytes/clocks/events without repeating root",
        "budget/session refusal and late failure conserve receipt and journals",
        "revoked policy, cancellation, dispatched tail and wrong owner rejected",
        "product attempt, success, daily/shared spend and held risk remain unchanged",
    ]
