"""Original-only C custody through runtime registration; no private row seeding."""

import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    prepare_original,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.automatic_original import (
    REGISTER,
    register_original,
)
from tools.verification.c_phase_handoff_cases import ACCOUNTING, ROW, denied
from tools.verification.c_phase_model_cases import refused
from tools.verification.product_job_execution_cases import LEASE
from tools.verification.strategy_fixtures import request_for

INPUT = text("SELECT gmi.read_automatic_news_input(:owner,:request,:execution)")
COUNT = text(
    "SELECT (SELECT count(*) FROM gmi.automatic_strategy_originals "
    "WHERE attempt_id=:request),"
    "(SELECT count(*) FROM gmi.daily_product_operations "
    "WHERE attempt_id=:request AND kind='strategy'),"
    "(SELECT count(*) FROM gmi.model_queue WHERE operation_id=:run),"
    "(SELECT count(*) FROM gmi.model_executions WHERE operation_id=:run)"
)


def verify(c, p, checkpoint):
    if checkpoint.current.phase != "news":
        return []
    execution = AutomaticResearchPlan.model_validate_json(
        json.dumps(
            c.scalar(
                text(
                    "SELECT plan FROM gmi.automatic_research_plans "
                    "WHERE attempt_id=:request"
                ),
                p,
            )
        )
    )
    reference = checkpoint.completed[0].reference
    raw = bytes(
        c.scalar(
            text(
                "SELECT content FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:owner "
                "AND report_id=:report AND artifact_kind='json'"
            ),
            p | dict(report=reference.report_id),
        )
    )
    now = c.scalar(text("SELECT clock_timestamp()"))
    target = bind_target_collection(
        execution,
        ProductExecutionContext(p["owner"], p["request"], execution.request_sha256),
        execution.policy,
        report_id=reference.report_id,
        original_sha256=reference.content_sha256,
        original_bytes=raw,
        now=now,
    )
    assert target.plan is None
    cutoff = max(
        execution.created_at,
        JointReportExport.model_validate_json(raw).report.generated_at,
    )
    prepared = prepare_original(
        execution, target, request_for((raw,), cutoff), raw, now=now
    )
    run = uuid4()
    args = p | dict(
        attempt=p["request"],
        run=run,
        binding=canonical(target),
        subject=canonical(prepared.original.descriptor.scope.research_object),
        bundle=prepared.bundle.model_dump_json(),
    )
    accounting = c.execute(ACCOUNTING, p).one()
    job = c.scalar(ROW, p)
    with c.begin_nested() as batch:
        assert tuple(c.execute(COUNT, args).one()) == (0, 0, 0, 0)
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                refused(c, REGISTER, args, "execution lease")
                stale.rollback()
        denied(c, REGISTER, args | dict(owner=uuid4()), "identity unavailable")
        changed = target.model_dump(mode="json") | dict(original_sha256="0" * 64)
        denied(
            c,
            REGISTER,
            args | dict(binding=json.dumps(changed).encode()),
            "root publication",
        )
        invalid = prepared.bundle.model_dump(mode="json")
        invalid["evidence"][0]["statement"] = "Changed substantive evidence"
        denied(
            c, REGISTER, args | dict(bundle=json.dumps(invalid)), "evidence unavailable"
        )
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            refused(c, REGISTER, args, "authority unavailable")
            revoked.rollback()
        assert tuple(c.execute(COUNT, args).one()) == (0, 0, 0, 0)
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with Session(bind=c, join_transaction_mode="create_savepoint") as session:
            assert register_original(session, prepared, run) == target.sha256
            assert register_original(session, prepared, run) == target.sha256
            session.commit()
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert tuple(c.execute(COUNT, args).one()) == (1, 1, 0, 0)
        denied(c, REGISTER, args | dict(run=uuid4()), "binding unavailable")
        denied(c, REGISTER, args | dict(bundle=json.dumps(invalid)), "replay differs")
        for statement in (
            "SELECT gmi.require_product_job_operation(:owner,'strategy',:run,true)",
            "SELECT gmi.model_queue_command(:owner,'strategy',:run,'enter')",
        ):
            refused(c, text(statement), args, "not current")
        captured = AutomaticNewsInput.capture(
            c.scalar(INPUT, p | dict(execution=execution.sha256))
        )
        assert captured.target == target and captured.bundle is None
        assert c.scalar(ROW, p) == job
        assert c.execute(ACCOUNTING, p).one() == accounting
        from tools.verification.c_news_source_cases import verify as source_cases

        results = source_cases(c, p | dict(strategy_as_of=cutoff), captured, checkpoint)
        assert tuple(c.execute(COUNT, args).one()) == (1, 1, 0, 0)
        assert c.scalar(ROW, p) == job
        assert c.execute(ACCOUNTING, p).one() == accounting
        batch.rollback()
    assert tuple(c.execute(COUNT, args).one()) == (0, 0, 0, 0)
    return [
        "original-only custody uses restricted registration and immutable replay",
        "altered root/evidence, wrong owner, stale worker "
        "and revoked policy reject atomically",
        "original-only C binds one operation without model admission or fee changes",
        *results,
    ]
