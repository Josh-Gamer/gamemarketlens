"""Native C source registration from a saved typed root; no source/model calls."""

import json
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import prepare_target
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql.automatic_collection import (
    REGISTER,
    canonical,
    register_target,
)
from game_market_intel.storage.postgresql.product_job_phase_source import PHASE
from tools.verification.c_phase_model_cases import refused
from tools.verification.c_phase_source_cases import BIND
from tools.verification.product_job_execution_cases import LEASE

ROWS = text(
    "SELECT (SELECT count(*) FROM gmi.automatic_collection_targets WHERE run_id=:run),"
    "(SELECT count(*) FROM gmi.competition_collection_runs WHERE run_id=:run),"
    "(SELECT count(*) FROM gmi.competition_collection_events WHERE run_id=:run)"
)


def verify(c, p, checkpoint, renewal_proof=None, *, downstream=True):
    if checkpoint.current.phase != "competition_collection":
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
    content = bytes(
        c.scalar(
            text(
                "SELECT content FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:owner AND report_id=:report "
                "AND artifact_kind='json'"
            ),
            p | dict(report=reference.report_id),
        )
    )
    target = bind_target_collection(
        execution,
        ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        ),
        execution.policy,
        report_id=reference.report_id,
        original_sha256=reference.content_sha256,
        original_bytes=content,
        now=c.scalar(text("SELECT clock_timestamp()")),
    )
    prepared = prepare_target(execution, target, content)
    run = uuid4()
    args = dict(
        owner=p["owner"],
        attempt=p["request"],
        run=run,
        binding=canonical(target),
        receipts=json.dumps([r.model_dump(mode="json") for r in prepared.receipts]),
        subject=canonical(prepared.original.descriptor.scope.research_object),
        history=canonical(target.plan.histories[0].request)
        if target.plan.histories
        else None,
    )
    bound = p | dict(operation=run, bind=True)
    with c.begin_nested() as batch:
        assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
        refused(c, REGISTER, args, "binding unavailable")
        assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
        assert c.scalar(BIND, bound)
        for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
            with c.begin_nested() as stale:
                c.execute(text(LEASE), dict(worker=str(worker), fence=str(fence)))
                refused(c, REGISTER, args, "execution lease")
                assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
                stale.rollback()
        # A failed final registration must undo the target inserted earlier in
        # the same call. Inject only the checked clock, never remove a guard.
        with c.begin_nested() as expired:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            definition = PHASE.replace(
                "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1
            )
            anchor = "    stamp:=clock_timestamp();"
            assert definition.count(anchor) == 1
            c.execute(
                text(
                    definition.replace(
                        anchor,
                        "    stamp:=(value#>>'{current,deadline_at}')::timestamptz;",
                        1,
                    )
                )
            )
            refused(c, REGISTER, args, "not current")
            assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
            expired.rollback()
        # The phase may still be live while only its settlement reserve remains.
        # Advancing this local registration clock must not buy another source turn.
        with c.begin_nested() as closing:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            definition = c.scalar(
                text(
                    "SELECT pg_get_functiondef("
                    "'gmi.register_competition_collection"
                    "(uuid,text,uuid,uuid,text,text,text,jsonb,boolean)'::regprocedure)"
                )
            )
            anchor = "    stamp:=clock_timestamp();"
            assert definition.count(anchor) == 1
            c.execute(
                text(
                    definition.replace(
                        anchor,
                        "    SELECT gmi.product_job_session_coverage_until(j,false)"
                        "-interval '15 seconds' INTO stamp FROM gmi.product_jobs j "
                        "WHERE j.owner_user_id=p_owner AND j.request_id=p_attempt;",
                        1,
                    )
                )
            )
            refused(c, REGISTER, args, "phase remaining time unavailable")
            assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
            closing.rollback()
        refused(
            c,
            REGISTER,
            args
            | dict(
                receipts=json.dumps(
                    [r.model_dump(mode="json") for r in prepared.receipts[:-1]]
                )
            ),
            "call inventory differs"
            if target.plan.histories
            else "receipt inventory unavailable",
        )
        assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
        with c.begin_nested() as revoked:
            c.execute(text("UPDATE gmi.uniform_research_control SET enabled=false"))
            refused(c, REGISTER, args, "authority unavailable")
            assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
            revoked.rollback()
        c.exec_driver_sql("SET LOCAL ROLE gmi_authenticated_runtime")
        with Session(bind=c, join_transaction_mode="create_savepoint") as session:
            receipt = register_target(session, prepared, run)
            session.commit()
        c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
        assert receipt.deadline_at == checkpoint.current.deadline_at
        assert receipt.created_at > checkpoint.current.started_at
        assert receipt.automatic_budget == execution.budget
        assert all(r.state == "reserved" for r in receipt.collection_receipts)
        row = c.execute(
            text(
                "SELECT source_deadline_at,deadline_at,created_at,session_id "
                "FROM gmi.competition_collection_runs WHERE run_id=:run"
            ),
            args,
        ).one()
        assert row.source_deadline_at == receipt.deadline_at - timedelta(seconds=30)
        assert row.created_at == receipt.created_at
        assert row.session_id == c.scalar(
            text("SELECT current_setting('app.password_session_id')::uuid")
        )
        counts = c.execute(ROWS, args).one()
        assert tuple(counts) == (1, 1, 1)
        with Session(bind=c, join_transaction_mode="create_savepoint") as session:
            replay = register_target(session, prepared, run)
            session.commit()
        assert replay == receipt and c.execute(ROWS, args).one() == counts
        altered = json.loads(args["binding"])
        altered["limitations"].append("synthetic altered replay")
        refused(
            c,
            REGISTER,
            args | dict(binding=json.dumps(altered).encode("utf-8")),
            "replay differs",
        )
        assert c.execute(ROWS, args).one() == counts
        for table, column in (
            ("model_queue", "operation_id"),
            ("model_executions", "operation_id"),
            ("strategy_attempts", "run_id"),
        ):
            assert (
                c.scalar(
                    text(f"SELECT count(*) FROM gmi.{table} WHERE {column}=:run"), args
                )
                == 0
            )
        from tools.verification.c_collection_handoff_cases import verify as handoff

        handoff_results = (
            handoff(
                c, p, execution, target, receipt, content, checkpoint, renewal_proof
            )
            if downstream
            else []
        )
        batch.rollback()
    assert tuple(c.execute(ROWS, args).one()) == (0, 0, 0)
    return [
        *handoff_results,
        "typed saved root registers v7 collection under the existing runtime grant",
        "registration uses fixed phase/source deadlines; replay adds no time/events",
        "unbound/stale/expired/revoked registration rolls back target, run and events",
        "missing call and changed replay reject; no model admission or dispatch",
    ]
