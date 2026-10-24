"""Rollback-only strategy handoff; real owned transactions and stored accounting."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.services.owned_product_phase import OwnedProductPhase
from game_market_intel.storage.postgresql.product_job_strategy_handoff import HANDOFF
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.c_phase_resume_cases import ELIGIBLE, EVENTS
from tools.verification.product_job_execution_cases import LEASE

CALL = text("SELECT gmi.handoff_product_job_strategy(:owner,:request)")
COVERAGE = text(
    "SELECT gmi.product_job_session_coverage_until(j,false) "
    "FROM gmi.product_jobs j WHERE request_id=:request"
)


def paused_translation(c, p, definition, prior, accounting):
    """Narrow coverage only inside a rolled-back function fault fixture."""
    anchor = "        paused:=session_until IS NULL OR session_until<stamp+"
    assert definition.count(anchor) == 1
    with c.begin_nested() as point:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(
            text(
                definition.replace(
                    anchor,
                    "        session_until:=least(session_until,"
                    "stamp+interval '120 seconds');\n" + anchor,
                    1,
                )
            )
        )
        saved = bytes(c.scalar(CALL, p))
        paused = ProductJobCheckpoint.model_validate_json(saved)
        row = c.scalar(ROW, p)
        assert row["state"] == "awaiting_auth"
        assert row["worker_id"] is row["lease_expires_at"] is None
        assert row["fence"] == p["fence"] + 1
        assert paused.current is None and paused.next_phase == "translation"
        assert paused.execution_deadline == prior.execution_deadline
        assert c.scalar(ELIGIBLE, p) is True
        denied(c, CALL, p, "execution lease")
        c.execute(text(LEASE), dict(worker="", fence=""))
        assert bytes(c.scalar(READ, p)) == saved
        # The real session remains valid in this narrow fault fixture.
        # Reauthorization checks it again; no session row/expiry is extended.
        reauthorized = c.scalar(
            text("SELECT gmi.reauthorize_product_job(:owner,:request)"), p
        )
        assert reauthorized["state"] == "recovering"
        claim = c.scalar(
            text("SELECT gmi.claim_product_job(:worker)"), dict(worker=uuid4())
        )
        assert claim["request_id"] == str(p["request"])
        current = p | dict(worker=claim["worker_id"], fence=claim["fence"])
        c.execute(
            text(LEASE),
            dict(worker=str(current["worker"]), fence=str(current["fence"])),
        )
        resume = text("SELECT gmi.resume_product_job(:owner,:request,:worker,:fence)")
        recovered = c.scalar(resume, current)
        assert recovered["started"] and recovered["replayed"]
        entered = bytes(c.scalar(READ, p))
        checkpoint = ProductJobCheckpoint.model_validate_json(entered)
        assert checkpoint.completed == paused.completed
        assert checkpoint.current.phase == "translation"
        assert checkpoint.execution_deadline == prior.execution_deadline
        assert c.scalar(resume, current) == recovered
        assert bytes(c.scalar(READ, p)) == entered
        assert c.execute(ACCOUNTING, p).one() == accounting
        point.rollback()


def verify(c, p, factory, quote, *, partial):
    before = c.scalar(ROW, p)
    raw = bytes(c.scalar(READ, p))
    prior = ProductJobCheckpoint.model_validate_json(raw)
    assert prior.current.phase == "strategy"
    translated = prior.inventory.phases[-1].phase == "translation"
    accounting = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    events = c.scalar(EVENTS, p)
    coverage = c.scalar(COVERAGE, p)
    command, digest = c.execute(
        text(
            "SELECT command_content,command_sha256 FROM gmi.product_jobs "
            "WHERE owner_user_id=:owner AND request_id=:request"
        ),
        p,
    ).one()
    proof = current_authorization()
    assert proof is not None
    claim = ProductJobClaim(
        ProductJobLease(
            owner_user_id=p["owner"],
            request_id=p["request"],
            request_sha256=p["hash"],
            worker_id=p["worker"],
            fence=p["fence"],
            claimed_at=datetime.fromisoformat(before["claimed_at"]),
            expires_at=datetime.fromisoformat(before["lease_expires_at"]),
        ),
        StoredProductCommand.decode(bytes(command), digest),
        quote,
        proof,
    )
    # A late event failure must roll back the checkpoint revision and its bytes.
    definition = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    anchor = "    INSERT INTO gmi.product_job_events("
    assert definition.count(anchor) == 1
    with c.begin_nested() as point:
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(
            text(
                definition.replace(
                    anchor,
                    "    RAISE EXCEPTION 'Injected strategy handoff event failure';\n"
                    + anchor,
                    1,
                )
            )
        )
        denied(c, CALL, p, "Injected strategy handoff event failure")
        assert c.scalar(ROW, p) == before and c.scalar(EVENTS, p) == events
        assert c.execute(ACCOUNTING, p).one() == accounting
        assert c.execute(COST, p).one() == costs
        point.rollback()
    for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
        with c.begin_nested() as point:
            c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
            denied(c, CALL, p, "execution lease")
            assert c.scalar(ROW, p) == before
            point.rollback()
    with c.begin_nested() as point:
        c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
        denied(c, CALL, p, "policy or saved continuation unavailable")
        assert c.scalar(ROW, p) == before
        point.rollback()
    if translated:
        paused_translation(c, p, definition, prior, accounting)
        with c.begin_nested() as point:
            c.execute(text("UPDATE gmi.report_translation_control SET enabled=false"))
            denied(c, CALL, p, "policy or saved continuation unavailable")
            assert c.scalar(ROW, p) == before
            point.rollback()
    service = OwnedProductPhase(factory, clock=lambda: datetime.now(UTC))
    progress = service.read(claim)
    advanced = service.advance(claim, progress, "strategy")
    final = advanced.checkpoint
    final.require_continuation(prior)
    after = c.scalar(ROW, p)
    saved = bytes(c.scalar(READ, p))
    assert len(final.completed) == len(prior.completed) + 1
    assert final.completed[-1].reference.kind == "strategy"
    assert final.completed[-1].deadline_at == prior.current.deadline_at
    assert final.execution_deadline == prior.execution_deadline
    if translated:
        assert final.current.phase == "translation"
        assert final.current.started_at == final.completed[-1].completed_at
        assert final.next_phase == "translation"
    else:
        assert final.current is None and final.next_phase is None
    assert not advanced.awaiting_authentication
    assert after["state"] == "processing" and after["fence"] == before["fence"]
    assert after["worker_id"] == before["worker_id"]
    assert after["execution_deadline"] == before["execution_deadline"]
    assert after["session_deadline"] == before["session_deadline"]
    assert after["revision"] == before["revision"] + 1
    assert c.scalar(EVENTS, p) == events + 1
    assert coverage == final.completed[-1].deadline_at
    assert c.scalar(COVERAGE, p) == (
        final.current.deadline_at if translated else coverage
    )
    assert c.scalar(ELIGIBLE, p) is True
    assert bytes(c.scalar(CALL, p)) == saved
    assert (
        bytes(
            c.scalar(
                text("SELECT gmi.enter_product_job_next_phase(:owner,:request)"), p
            )
        )
        == saved
    )
    assert c.scalar(ROW, p) == after and c.scalar(EVENTS, p) == events + 1
    for kind in ("research", "news", "strategy", "translation"):
        if kind == "translation" and translated:
            assert (
                c.scalar(
                    text(
                        "SELECT gmi.require_product_job_model_phase("
                        ":owner,:request,:kind)"
                    ),
                    p | dict(kind=kind),
                )
                is True
            )
            continue
        denied(
            c,
            text("SELECT gmi.require_product_job_model_phase(:owner,:request,:kind)"),
            p | dict(kind=kind),
            "model phase is not current",
        )
    # Final validation coverage cannot borrow from unused outer-budget headroom.
    with c.begin_nested() as point:
        signature = "gmi.product_job_session_coverage_until(gmi.product_jobs,boolean)"
        definition = c.scalar(
            text("SELECT pg_get_functiondef(CAST(:signature AS regprocedure))"),
            dict(signature=signature),
        )
        anchor = "    IF completed=jsonb_array_length(inventory->'phases') THEN"
        assert definition.count(anchor) == 1
        definition = definition.replace(
            anchor,
            "    stamp:=(value#>>'{completed,-1,deadline_at}')::timestamptz;\n"
            + anchor,
            1,
        )
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        c.execute(text(definition))
        if not translated:
            denied(c, COVERAGE, p, "Final product phase coverage expired")
        else:
            # An entered translation retains its own fixed coverage.
            assert c.scalar(COVERAGE, p) == final.current.deadline_at
        point.rollback()
    assert c.execute(ACCOUNTING, p).one() == accounting
    assert c.execute(COST, p).one() == costs
    attempt = ProductAttempt.model_validate_json(json.dumps(accounting[0]))
    assert attempt.result is None and not attempt.successful_report
    return (
        f"native strategy handoff partial={partial} translation={translated}: "
        "owned atomic receipt, fixed clocks, stale/revoked/redispatch refusals, "
        "translation pause/resume when planned, idempotent read/entry, "
        "exact unchanged fees and no success count"
    )
