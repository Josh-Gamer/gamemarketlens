"""Read the real post-C clock and exercise its SQL boundary without models."""

import json
from datetime import timedelta

from sqlalchemy import text

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.automatic_strategy_phase import (
    read_strategy_phase_deadline,
    strategy_phase_deadline,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from tools.verification.c_phase_handoff_cases import ACCOUNTING
from tools.verification.c_phase_model_cases import refused
from tools.verification.product_jobs_pg import function_inventory

GUARD = "competition_model_guard(uuid,text,uuid,text,text,jsonb,jsonb,bytea)"
CALL = text(
    "SELECT gmi.competition_model_guard(:owner,:report,:run,'reserve',:binding,"
    "CAST(:plan AS jsonb),CAST(:inputs AS jsonb),NULL)"
)


def verify(c, p, captured, phase, factory, quote):
    context = ProductExecutionContext(
        p["owner"], captured.execution.attempt_id, captured.execution.request_sha256
    )
    operation = ResearchCostOperation(
        captured.run_id,
        p["owner"],
        captured.execution.model_plan.cost,
        authorization=current_authorization(),
        execution=BoundModelExecution(
            factory, "strategy", captured.run_id, p["owner"], current_authorization()
        ),
        product=context,
    )
    before = c.execute(ACCOUNTING, p).one()
    deadline = read_strategy_phase_deadline(
        factory, operation, captured.execution, quote, cancelled=lambda: False
    )
    assert phase.current is not None and deadline == phase.current.deadline_at
    assert (
        read_strategy_phase_deadline(
            factory, operation, captured.execution, quote, cancelled=lambda: False
        )
        == deadline
    )
    with factory(p["owner"]) as work:
        attempt = work.daily_products.read(context.attempt_id)
    assert attempt is not None
    assert (
        strategy_phase_deadline(
            captured.execution,
            context,
            attempt,
            ProductJobCheckpoint.model_validate_json(phase.model_dump_json()),
            quote,
            now=deadline - timedelta(seconds=300),
        )
        == deadline
    )
    assert c.execute(ACCOUNTING, p).one() == before
    if captured.collection is None:
        return
    collection = captured.collection
    inputs = [
        {"report_id": report_id, "original_sha256": digest}
        for report_id, digest in c.execute(
            text(
                "SELECT report_id,original_sha256 "
                "FROM gmi.competition_collection_inputs WHERE run_id=:run"
            ),
            {"run": captured.run_id},
        )
    ]
    parameters = p | dict(
        report=collection.report_id,
        run=captured.run_id,
        binding=collection.binding_sha256,
        plan=captured.execution.model_plan.model_dump_json(),
        inputs=json.dumps(inputs),
    )
    assert c.scalar(CALL, parameters) is True
    original = function_inventory(c)[GUARD]
    definition = body(c, GUARD)
    anchor = "    stamp:=clock_timestamp();"
    assert definition.count(anchor) == 1
    # Fault-injected comparator clock; no task/session/lease or stored clock is
    # rewritten. Real current authority is still independently required first.
    for seconds, accepted in ((1, True), (0, False)):
        with c.begin_nested() as probe:
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            c.execute(
                text(
                    definition.replace(
                        anchor,
                        "    stamp:=TIMESTAMPTZ '"
                        + (deadline - timedelta(seconds=seconds)).isoformat()
                        + "';",
                        1,
                    )
                )
            )
            if accepted:
                assert c.scalar(CALL, parameters) is True
            else:
                refused(c, CALL, parameters, "Competitive model authority expired")
            probe.rollback()
    assert function_inventory(c)[GUARD] == original
    assert c.execute(ACCOUNTING, p).one() == before
