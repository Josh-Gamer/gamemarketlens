"""Restricted SC19 calibration with synthetic accounts and no provider calls."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.cost_input_catalog import (
    admit_cost_input_catalog,
)
from game_market_intel.storage.postgresql.cost_input_schema import (
    NEW_POLICY,
    NEW_TRANSLATION,
    OLD_POLICY,
    OLD_TRANSLATION,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_cases import prepare

CALIBRATE = text("SELECT gmi.calibrate_model_cost_policy(:r)")
INSPECT = text("SELECT gmi.inspect_model_cost_calibration(:r)")
CONFIGURE = text(
    "SELECT gmi.configure_research_cost(CAST(:p AS jsonb),50000000000,2,"
    ":enabled,NULL,0,1,false)"
)
TRANSLATION = text("SELECT gmi.configure_report_translation(CAST(:p AS jsonb),true)")
STRATEGY = text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),:enabled)")


def denied(engine, statement, parameters):
    try:
        with engine.begin() as c:
            c.execute(statement, parameters)
    except DBAPIError:
        return
    raise AssertionError("Restricted cost calibration accepted an invalid request.")


def verify(resources, output):
    admin, runtime, _, _, receiver, checker, owners = resources
    proofs, _, plan, _ = prepare(resources)
    # Only the disposable task administrator establishes published-price fixtures.
    # All accounts, content, usage and grants here are fictional; no SDK is called.
    with admin.begin() as c:
        c.execute(
            text(
                "UPDATE gmi.research_cost_control SET policy=CAST(:p AS jsonb),"
                "enabled=false,limit_units=50000000000,max_active=2"
            ),
            dict(p=json.dumps(OLD_POLICY)),
        )
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET eligible=true,"
                "limit_units=50000000000,max_active=1"
            )
        )
        c.execute(text("UPDATE gmi.strategy_control SET enabled=false"))
    with runtime.operator_engine.begin() as c:
        prior_hash = c.scalar(
            text(
                "SELECT encode(sha256(convert_to(coalesce("
                "(SELECT to_jsonb(t)::text FROM gmi.model_risk_control t "
                "WHERE singleton=1),'null'),'UTF8')),'hex')"
            )
        )
        c.scalar(
            text("SELECT gmi.configure_model_risk(:h,true,2,3,20000000000)"),
            dict(h=prior_hash),
        )
        assert c.scalar(TRANSLATION, dict(p=json.dumps(OLD_TRANSLATION)))
        assert c.scalar(CONFIGURE, dict(p=json.dumps(OLD_POLICY), enabled=True))
    factory = partial(
        PostgresqlAuthenticatedPersistenceUnitOfWork, runtime.factories.authenticated
    )

    def uow(owner):
        return factory(owner_user_id=owner)

    admission = ResearchCostAdmission(
        uow,
        queue=PostgresqlModelQueue(uow),
        execution_factory=lambda operation, owner, proof: BoundModelExecution(
            uow, "research", operation, owner, proof
        ),
    )
    # Unknown old-model outcome retains the original reserve after slot isolation.
    with authorization_scope(proofs[0]):
        old_operation = admission.reserve(owners[0], "gpt-6-luna")
        admission.dispatch(old_operation, "extraction")
        admission.close(old_operation)
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=json.dumps(OLD_POLICY), enabled=False))
    before = snapshot_data(admin)
    old_control = before["research_cost_control"][0]
    assert old_control["active_count"] == 0
    assert old_control["held_units"] == 265572000
    assert before["model_risk_isolations"][0]["resolved_at"] is None
    request = uuid4()
    with runtime.operator_engine.connect() as c:
        assert c.scalar(INSPECT, dict(r=request))["outcome"] == "not_committed"
    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        receiver,
        checker,
        admin,
    ):
        denied(engine, CALIBRATE, dict(r=request))
        denied(engine, INSPECT, dict(r=request))
    for identifier in (None, UUID(int=0)):
        denied(runtime.operator_engine, CALIBRATE, dict(r=identifier))
    assert snapshot_data(admin) == before
    for fault in (
        "UPDATE gmi.research_cost_control SET enabled=true",
        "UPDATE gmi.research_cost_control SET active_count=1",
        "UPDATE gmi.research_cost_owners SET active_count=1",
        "UPDATE gmi.strategy_control SET enabled=true",
        "UPDATE gmi.report_translation_control SET policy=policy || "
        "jsonb_build_object('translation_output',16384)",
    ):
        with admin.begin() as c:
            c.execute(text(fault))
        denied(runtime.operator_engine, CALIBRATE, dict(r=request))
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.research_cost_control SET enabled=false,active_count=0"
                )
            )
            c.execute(text("UPDATE gmi.research_cost_owners SET active_count=0"))
            c.execute(text("UPDATE gmi.strategy_control SET enabled=false"))
            c.execute(
                text(
                    "UPDATE gmi.report_translation_control SET policy=CAST(:p AS jsonb)"
                ),
                dict(p=json.dumps(OLD_TRANSLATION)),
            )
        assert snapshot_data(admin) == before
    # Interrupted transaction leaves both controls and all historical rows exact.
    with runtime.operator_engine.connect() as c:
        transaction = c.begin()
        receipt = c.scalar(CALIBRATE, dict(r=request))
        assert receipt["held_units"] == old_control["held_units"]
        transaction.rollback()
    assert snapshot_data(admin) == before

    def apply_same_request():
        with runtime.operator_engine.begin() as c:
            return c.scalar(CALIBRATE, dict(r=request))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(apply_same_request)
        second = pool.submit(apply_same_request)
        receipt = first.result(timeout=10)
        assert second.result(timeout=10) == receipt
    after = snapshot_data(admin)
    exceptions = {
        "research_cost_control",
        "report_translation_control",
        "research_cost_policy_transitions",
    }
    assert {k: v for k, v in before.items() if k not in exceptions} == {
        k: v for k, v in after.items() if k not in exceptions
    }
    assert after["research_cost_control"] == [{**old_control, "policy": NEW_POLICY}]
    assert after["report_translation_control"] == [
        {**before["report_translation_control"][0], "policy": NEW_TRANSLATION}
    ]
    assert len(after["research_cost_policy_transitions"]) == (
        len(before["research_cost_policy_transitions"]) + 1
    )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(INSPECT, dict(r=request)) == receipt
        assert c.scalar(CALIBRATE, dict(r=request)) == receipt
    assert snapshot_data(admin) == after
    denied(runtime.operator_engine, CALIBRATE, dict(r=uuid4()))
    # Rollback-safe caller restore uses the unchanged exact-policy configuration API.
    with runtime.operator_engine.begin() as c:
        assert c.scalar(CONFIGURE, dict(p=json.dumps(NEW_POLICY), enabled=True))
        assert c.scalar(TRANSLATION, dict(p=json.dumps(NEW_TRANSLATION)))
    denied(
        runtime.operator_engine, CONFIGURE, dict(p=json.dumps(OLD_POLICY), enabled=True)
    )
    with authorization_scope(proofs[1]):
        new_operation = admission.reserve(owners[1], "gpt-6-luna")
        assert new_operation.policy == calibrated_cost_policy()
        admission.close(new_operation)
    # New strategic plan still requires an explicit source-use grant.
    next_plan = plan.model_dump(mode="json")
    next_plan["cost"] = {
        **NEW_POLICY,
        "version": "strategic-core-gpt6-v2",
        "extraction_output": 16384,
        "synthesis_output": 8192,
        "request_bytes": 1048576,
    }
    for grant in next_plan["source_grants"]:
        grant["synthetic"] = False
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            STRATEGY, dict(o=owners[0], p=json.dumps(next_plan), enabled=True)
        )
    mixed_plan = {
        **next_plan,
        "cost": {**next_plan["cost"], "version": "strategic-core-gpt6-v1"},
    }
    denied(
        runtime.operator_engine,
        STRATEGY,
        dict(o=owners[0], p=json.dumps(mixed_plan), enabled=True),
    )
    # Monetary protection remains enforced, regardless of the smaller reserve.
    with admin.begin() as c:
        c.execute(text("UPDATE gmi.research_cost_control SET limit_units=held_units"))
    with authorization_scope(proofs[2]):
        try:
            admission.reserve(owners[2], "gpt-6-luna")
        except ResearchCostUnavailable:
            pass
        else:
            raise AssertionError("Calibrated request bypassed platform money guard.")
    with admin.connect() as c:
        admit_cost_input_catalog(c)
        for name in ("calibrate_model_cost_policy", "inspect_model_cost_calibration"):
            transaction = c.begin_nested()
            c.execute(text(f"GRANT EXECUTE ON FUNCTION gmi.{name}(uuid) TO PUBLIC"))
            try:
                admit_cost_input_catalog(c)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded calibration capability was admitted.")
            transaction.rollback()
        admit_cost_input_catalog(c)
        assert (
            c.scalar(text("SELECT held_units FROM gmi.research_cost_control"))
            == 265572000
        )
        assert (
            c.scalar(
                text(
                    "SELECT policy FROM gmi.research_cost_operations "
                    "WHERE operation_id=:o"
                ),
                dict(o=old_operation.operation_id),
            )
            == OLD_POLICY
        )
    result = dict(
        policy_transition="passed",
        original_hold_units=265572000,
        rollback=True,
        idempotence=True,
        stale_request_rejected=True,
        role_denial=True,
        new_root_reserve_units=468680000,
        new_translation_configuration=True,
        new_strategy_configuration=True,
        platform_money_guard=True,
        production_sql=0,
        provider_calls=0,
    )
    (output / "acceptance.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
