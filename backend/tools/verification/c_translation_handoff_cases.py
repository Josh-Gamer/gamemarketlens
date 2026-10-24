"""Native final translation checkpoint; real SQL, fees and owned phase adapter."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import StoredProductCommand
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.services.owned_product_phase import OwnedProductPhase
from game_market_intel.storage.postgresql.product_job_translation_handoff import HANDOFF
from tools.verification.c_news_model_cost_cases import COST
from tools.verification.c_phase_handoff_cases import ACCOUNTING, READ, ROW, denied
from tools.verification.c_phase_resume_cases import ELIGIBLE, EVENTS, RESUME
from tools.verification.c_strategy_handoff_cases import COVERAGE
from tools.verification.product_job_execution_cases import CANCEL, LEASE

CALL = text("SELECT gmi.handoff_product_job_translation(:owner,:request)")


def verify(c, p, factory, quote):
    before = c.scalar(ROW, p)
    raw = bytes(c.scalar(READ, p))
    prior = ProductJobCheckpoint.model_validate_json(raw)
    assert prior.current.phase == "translation"
    accounting = c.execute(ACCOUNTING, p).one()
    costs = c.execute(COST, p).one()
    events = c.scalar(EVENTS, p)
    coverage = c.scalar(COVERAGE, p)
    # The saved artifact may predate the checkpoint after a lost worker/response.
    # Real resume must return the same phase, not a new model or refreshed clock.
    assert c.scalar(ELIGIBLE, p) is True
    replay = c.scalar(RESUME, p)
    assert replay["started"] and replay["replayed"]
    assert replay["collection_run_id"] is None
    assert c.scalar(ROW, p) == before and bytes(c.scalar(READ, p)) == raw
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
    definition = HANDOFF.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    for anchor, replacement, message in (
        (
            "    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz",
            "    stamp:=(value#>>'{current,deadline_at}')::timestamptz;\n"
            "    IF stamp>=(value#>>'{current,deadline_at}')::timestamptz",
            "Translation handoff deadline elapsed",
        ),
        (
            "    INSERT INTO gmi.product_job_events(",
            "    RAISE EXCEPTION 'Injected translation event failure';\n"
            "    INSERT INTO gmi.product_job_events(",
            "Injected translation event failure",
        ),
    ):
        assert definition.count(anchor) == 1
        with c.begin_nested() as point:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(text(definition.replace(anchor, replacement, 1)))
            denied(c, CALL, p, message)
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
    for control in ("uniform_research_control", "report_translation_control"):
        with c.begin_nested() as point:
            c.exec_driver_sql(f"UPDATE gmi.{control} SET enabled=false")
            assert c.scalar(ELIGIBLE, p) is False
            denied(c, CALL, p, "policy or saved continuation unavailable")
            assert c.scalar(ROW, p) == before
            point.rollback()
    with c.begin_nested() as point:
        c.execute(text(CANCEL), p)
        assert c.scalar(ELIGIBLE, p) is False
        denied(c, RESUME, p, "checkpoint is unavailable")
        point.rollback()
    service = OwnedProductPhase(factory, clock=lambda: datetime.now(UTC))
    previous = service.read(claim)
    advanced = service.advance(claim, previous, "translation")
    final = advanced.checkpoint
    final.require_continuation(prior)
    assert final.current is None and final.next_phase is None
    assert not advanced.awaiting_authentication
    assert final.completed[:-1] == prior.completed
    assert final.completed[-1].phase == "translation"
    assert final.completed[-1].deadline_at == prior.current.deadline_at
    assert final.execution_deadline == prior.execution_deadline
    assert advanced.attempt == previous.attempt
    assert not advanced.attempt.successful_report
    after = c.scalar(ROW, p)
    saved = bytes(c.scalar(READ, p))
    assert after["state"] == "processing" and after["fence"] == before["fence"]
    assert after["worker_id"] == before["worker_id"]
    assert after["execution_deadline"] == before["execution_deadline"]
    assert after["session_deadline"] == before["session_deadline"]
    assert after["revision"] == before["revision"] + 1
    assert c.scalar(EVENTS, p) == events + 1
    assert c.scalar(COVERAGE, p) == coverage == final.completed[-1].deadline_at
    assert c.scalar(ELIGIBLE, p) is True
    assert bytes(c.scalar(CALL, p)) == saved
    assert c.scalar(RESUME, p)["replayed"] is True
    assert c.scalar(ROW, p) == after and bytes(c.scalar(READ, p)) == saved
    assert c.scalar(EVENTS, p) == events + 1
    for kind in ("research", "news", "strategy", "translation"):
        denied(
            c,
            text("SELECT gmi.require_product_job_model_phase(:owner,:request,:kind)"),
            p | dict(kind=kind),
            "model phase is not current",
        )
    assert c.execute(ACCOUNTING, p).one() == accounting
    assert c.execute(COST, p).one() == costs
    return (
        "paid translation final handoff: saved-result resume, atomic receipt, "
        "fixed clocks, stale/revoked/cancelled refusal, no redispatch or success count"
    )
