"""Native C start/root continuation; no provider or final C publication proof."""

from __future__ import annotations

import json
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import DailyUsage, ProductAttempt
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostPolicy
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_job_phase_start import INITIALIZE
from tests.unit.test_joint_game_evidence import manifest
from tools.verification import c_phase_coverage_cases, c_phase_handoff_cases
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.c_policy_cases import current_policy
from tools.verification.c_quote_cases import TOGGLE

ADMIT = text("SELECT gmi.admit_product_job(:owner,:request,:hash,:command,:quote)")
START = text(
    "SELECT gmi.start_product_job(:owner,:request,:worker,:fence,:started,:plan)"
)
READ = text("SELECT gmi.read_product_job_checkpoint(:owner,:request)")


def unchanged(c, p):
    return c.execute(
        text(
            "SELECT (SELECT count(*) FROM gmi.automatic_research_plans "
            "WHERE attempt_id=:request),"
            "(SELECT count(*) FROM gmi.daily_product_attempts "
            "WHERE attempt_id=:request),"
            "revision,reservation_pending,execution_started_at,execution_deadline,"
            "execution_checkpoint_sha256,(SELECT count(*) FROM gmi.product_job_events "
            "WHERE request_id=:request),"
            "(SELECT usage FROM gmi.daily_product_days WHERE owner_user_id=:owner "
            "AND day=(CAST(:started AS timestamptz) AT TIME ZONE 'UTC')::date),"
            "(SELECT count(*) FROM gmi.daily_product_events WHERE attempt_id=:request),"
            "(SELECT jsonb_build_array(spent_units,held_units,active_count) "
            "FROM gmi.research_cost_control) "
            "FROM gmi.product_jobs WHERE request_id=:request"
        ),
        p,
    ).one()


def verify(
    c, proof, root_fixture, renewal_proof, *, profiles=0, histories=0, translate=False
):
    saved = c.begin_nested()
    c.execute(TOGGLE, dict(enabled=False))
    policy, _ = current_policy(ongoing=True, profiles=profiles, histories=histories)
    data = policy.model_dump(mode="json")
    data["revision"] = c.scalar(
        text("SELECT COALESCE(max(revision),0)+1 FROM gmi.uniform_research_policies")
    )
    policy = type(policy).model_validate_json(json.dumps(data))
    c.scalar(
        text("SELECT gmi.configure_uniform_research_policy(:p,true)"),
        dict(p=canonical(policy)),
    )
    c.execute(TOGGLE, dict(enabled=True))
    # Synthetic fixture only; production configuration remains operator-only.
    # The whole transaction rolls back, including these test admission controls.
    c.execute(
        text(
            "UPDATE gmi.product_queue_control SET accepting=true,claiming=true,"
            "maximum_nonterminal=20,maximum_progress=2,accepted_per_minute=20,"
            "accepted_per_owner_minute=3,wait_seconds=1800,lease_seconds=30,"
            "recovery_batch=10 WHERE singleton=1"
        )
    )
    with (
        authorization_scope(proof),
        Session(bind=c, join_transaction_mode="create_savepoint") as s,
    ):
        bind_transaction_authorization(s, proof.owner)
        assert s.scalar(
            text("SELECT gmi.password_business_guard(:owner)"), dict(owner=proof.owner)
        )
        s.commit()
    cost = ResearchCostPolicy.model_validate(
        c.scalar(text("SELECT policy FROM gmi.research_cost_control"))
    )
    limits = dict(
        version="synthetic-c-start-v1",
        timezone="UTC",
        successful_reports=5,
        paid_attempts=8,
        risk_units=10_000_000_000,
    )
    c.execute(
        text(
            "INSERT INTO gmi.daily_product_policies(version,limits) "
            "VALUES(:version,CAST(:limits AS jsonb))"
        ),
        dict(version=limits["version"], limits=json.dumps(limits)),
    )
    c.execute(
        text("UPDATE gmi.daily_product_control SET active_version=:version"),
        dict(version=limits["version"]),
    )
    now = c.scalar(text("SELECT clock_timestamp()"))
    original = JointReportExport.model_validate_json(
        next(a["content"] for a in root_fixture[1] if a["artifact_kind"] == "json")
    )
    identity = manifest(original.descriptor.scope).model_copy(
        update=dict(verified_at=now, expires_at=now + timedelta(hours=1))
    )
    translation_cost = None
    if translate:
        assert cost.synthetic
        translation_cost = ResearchCostPolicy.model_validate(
            {
                **cost.model_dump(),
                "version": cost.version + ".translation-v1",
                "translation_output": 512,
            }
        )
        assert c.scalar(
            text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)"),
            dict(p=translation_cost.model_dump_json()),
        )
        assert c.scalar(text("SELECT policy FROM gmi.report_translation_control")) == (
            translation_cost.model_dump(mode="json")
        )
    command = StoredProductCommand(
        command=ReportJobCommand(
            identity=identity, report_language="zh-CN" if translate else None
        )
    )
    plan = AutomaticResearchPlan(
        version="automatic-research-plan-v5",
        policy=policy,
        owner_user_id=proof.owner,
        attempt_id=uuid4(),
        request_sha256=command.sha256,
        selected_object_sha256=fingerprint(
            identity.scope.research_object.model_dump(mode="json")
        ),
        created_at=now,
        model_plan=policy.model_plan(proof.owner, now),
        root_cost=cost,
        translation_cost=translation_cost,
    )
    quote = ProductJobQuote.automatic(plan)
    p = dict(
        owner=proof.owner,
        request=plan.attempt_id,
        hash=command.sha256,
        command=command.encoded(),
        quote=canonical(quote),
    )
    assert c.scalar(ADMIT, p)["accepted"]
    assert c.scalar(ADMIT, p)["accepted"]
    coverage_result = c_phase_coverage_cases.initial(c, p, quote)
    if profiles == 4 and histories == 1:
        assert quote.execution_seconds == 3602
        assert (proof.admission_deadline - now).total_seconds() <= 3600
    lease = c.scalar(
        text("SELECT gmi.claim_product_job(:worker)"), dict(worker=uuid4())
    )
    assert lease["request_id"] == str(plan.attempt_id)
    began = c.scalar(text("SELECT clock_timestamp()"))
    plan = AutomaticResearchPlan.model_validate(
        {
            **plan.model_dump(),
            "created_at": began,
            "model_plan": policy.model_plan(proof.owner, began),
        }
    )
    quote.require_same_plan(ProductJobQuote.automatic(plan))
    p |= dict(
        worker=UUID(lease["worker_id"]),
        fence=lease["fence"],
        started=began,
        plan=canonical(plan),
    )
    before = unchanged(c, p)
    assert before[8] is None and before[9] == 0
    # Late failure occurs after plan/daily reservation writes and the first job
    # event; the entire start and temporary fault definition must roll back.
    try:
        with c.begin_nested():
            c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
            c.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
            c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
            fault = INITIALIZE.replace(
                "CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1
            )
            anchor = "    UPDATE gmi.product_jobs SET revision=revision+1,"
            assert fault.count(anchor) == 1
            fault = fault.replace(
                anchor,
                "    RAISE EXCEPTION 'Injected checkpoint write failure';\n" + anchor,
                1,
            )
            c.execute(text(fault))
            c.execute(START, p)
    except DBAPIError as error:
        assert error.orig.sqlstate == "P0001" and "Injected checkpoint" in str(
            error.orig
        )
    else:
        raise AssertionError("Checkpoint fault failed to abort the start")
    assert unchanged(c, p) == before
    result = c.scalar(START, p)
    assert result["started"] and not result["replayed"]
    attempt = ProductAttempt.model_validate_json(json.dumps(result["attempt"]))
    assert len(attempt.stages) == 6 + int(translate)
    assert attempt.original is None and attempt.result is None
    content = bytes(c.scalar(READ, p))
    checkpoint = ProductJobCheckpoint.model_validate_json(content)
    checkpoint.require_bound(
        ProductExecutionContext(proof.owner, plan.attempt_id, command.sha256),
        quote,
        plan,
        attempt,
    )
    assert checkpoint.current.phase == "research" and not checkpoint.completed
    assert checkpoint.current.started_at == began
    from tools.verification.c_runtime_interface_cases import checkpoint as runtime_read

    runtime_result = runtime_read(c, p, content)
    assert checkpoint.current.deadline_at == began + timedelta(seconds=630)
    assert c.scalar(c_phase_coverage_cases.BOUND, p) == checkpoint.current.deadline_at
    after = unchanged(c, p)
    assert after[0:2] == (1, 1) and after[3] is False
    # Parse required stored fields; computed ProductAttempt properties are not
    # read from JSON, and absent day/usage fields cannot silently become zero.
    usage = DailyUsage.model_validate_json(json.dumps(after[8]))
    assert usage.reserved_reports == usage.reserved_attempts == 1
    assert usage.paid_attempts == usage.successful_reports == usage.spent_units == 0
    assert usage.held_units == quote.risk_units == attempt.held_units
    assert not attempt.dispatched and not attempt.successful_report
    assert attempt.spent_units == 0 and after[9] == 1 and after[10] == before[10]
    assert c.scalar(START, p)["replayed"]
    assert unchanged(c, p) == after and bytes(c.scalar(READ, p)) == content
    for worker, fence in ((uuid4(), p["fence"]), (p["worker"], p["fence"] + 1)):
        try:
            with c.begin_nested():
                c.execute(START, p | dict(worker=worker, fence=fence))
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Stale worker could replay C start")
        assert unchanged(c, p) == after
    # Direct mutation still meets all digest/shape checks, but must not reset the
    # first clock or clear the initial receipt after an already committed start.
    for change in ("NULL", "execution_checkpoint_content || convert_to(' ','UTF8')"):
        try:
            with c.begin_nested():
                c.execute(
                    text(
                        "SELECT set_config('app.product_job_worker',:w,true),"
                        "set_config('app.product_job_fence',:f,true)"
                    ),
                    dict(w=str(p["worker"]), f=str(p["fence"])),
                )
                c.execute(
                    text(
                        "UPDATE gmi.product_jobs SET revision=revision+1,"
                        f"execution_checkpoint_content={change},"
                        f"execution_checkpoint_sha256=encode(sha256({change}),'hex') "
                        "WHERE owner_user_id=:owner AND request_id=:request"
                    ),
                    p,
                )
        except DBAPIError as error:
            assert error.orig.sqlstate == "P0001"
        else:
            raise AssertionError("Initialized checkpoint was rewritten")
        assert unchanged(c, p) == after
    assert (
        c.scalar(
            text(
                "SELECT count(*) FROM gmi.daily_product_operations "
                "WHERE attempt_id=:request"
            ),
            p,
        )
        == 0
    )
    from tools.verification.c_phase_model_cases import before_root

    model_results = before_root(c, p)
    assert unchanged(c, p) == after
    handoff_results = c_phase_handoff_cases.verify(
        c, p, command, attempt, root_fixture, renewal_proof
    )
    saved.rollback()
    return [
        coverage_result,
        runtime_result,
        *model_results,
        *handoff_results,
        f"C acceptance/claim/start binds {len(attempt.stages)} stages and checkpoint",
        "late checkpoint fault rolls back plan, reservation, task clock and events",
        "replay preserves bytes; stale worker/fence and checkpoint rewrite rejected",
        "one reservation; no paid attempt, success or spend; global risk unchanged",
        "start has no operation; synthetic handoff has no full success; rollback",
    ]
