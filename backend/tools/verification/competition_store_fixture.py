"""Synthetic source authority and actual registration on the SC30 predecessor.

No source HTTP, model, production database or runtime feature activation belongs
to this helper. The finite operator catalog is synthetic acceptance data only.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.sources.itad_history_contract import HistoryRequest
from game_market_intel.storage.postgresql import (
    competition_collection_authority as authority,
)
from game_market_intel.storage.postgresql import (
    competition_collection_publication as publication,
)
from game_market_intel.storage.postgresql import (
    competition_collection_registration as registration,
)
from game_market_intel.storage.postgresql import competition_collection_rules as rules
from game_market_intel.storage.postgresql import competition_collection_store as store
from game_market_intel.storage.postgresql import competition_source_schedule as schedule
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as queue
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    admit_completion_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)
from tests.unit.test_competition_transport import plan as template
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.strategy_cases import prepare as prepare_strategy


def install(connection):
    parent = schedule.parent_body(body(connection, binding.PARENT_SIGNATURE))
    command = schedule.command_body(body(connection, queue.SIGNATURE))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(store.DDL)
    connection.exec_driver_sql(registration.DDL)
    connection.exec_driver_sql(publication.DDL)
    for statement in (
        *store.security_statements(),
        *registration.security_statements(),
        *publication.security_statements(),
    ):
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql(schedule.STEP_CONSTRAINT)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (
        *rules.FUNCTIONS,
        authority.VALIDATE,
        registration.CONFIGURE,
        store.COMMAND,
        registration.REGISTER,
        publication.PUBLISH,
        publication.READ,
        publication.RETIRE,
        parent,
        command,
    ):
        connection.execute(text(definition))
    for signature in (
        *rules.SIGNATURES,
        store.SIGNATURE,
        "validate_competition_plan(jsonb)",
        registration.CONFIGURE_SIGNATURE,
        registration.REGISTER_SIGNATURE,
        publication.PUBLISH_SIGNATURE,
        publication.READ_SIGNATURE,
        "retire_competition_collection_bytes()",
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{store.SIGNATURE} TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{registration.CONFIGURE_SIGNATURE} "
        "TO gmi_operator_runtime"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{registration.REGISTER_SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    for signature in (publication.PUBLISH_SIGNATURE, publication.READ_SIGNATURE):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql(
        "GRANT EXECUTE ON FUNCTION gmi.retire_competition_collection_bytes() "
        "TO gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(publication.TRIGGERS)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql(
        "REVOKE EXECUTE ON FUNCTION gmi.retire_competition_collection_bytes() "
        "FROM gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")


def prepare(
    resources,
    output,
    *,
    register=True,
    publication_sources=False,
    successor=False,
    product=False,
):
    proofs, originals = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.exec_driver_sql(
                "CREATE ROLE gmi_administration_runtime NOLOGIN NOSUPERUSER "
                "NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r1bc0061")
        with admin.connect() as c:
            admit_completion_catalog(c)
        before = snapshot_data(admin)
        with admin.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
            admit_completion_catalog(c)
            assert (
                c.scalar(text("SELECT to_regclass('gmi.competition_collection_runs')"))
                is None
            )
        assert snapshot_data(admin) == before
        if successor or product:
            with migration.connect() as c:
                pg._run_alembic(c, "upgrade", "r6bp0063" if product else "r6bc0062")
        # Ordinary component checks retain SC30. Saved/admission checks use
        # their exact successor before any product reservation or binding.
    finally:
        migration.dispose()

    proofs, originals, model_plan, _ = prepare_strategy(resources)
    proof = proofs[0]
    now = datetime.now(UTC)
    document = template().model_dump(mode="json")
    document["model_plan"] = model_plan.model_dump(mode="json")
    document["version"] = "strategic-competition-plan-v2"
    document["model_plan"]["owner_user_id"] = str(proof.owner)
    document["model_plan"]["expires_at"] = (now + timedelta(hours=1)).isoformat()
    for grant in document["model_plan"]["source_grants"]:
        grant["expires_at"] = (now + timedelta(hours=1)).isoformat()
    for use in (*document["profiles"], *(x["use"] for x in document["histories"])):
        use["expires_at"] = (now + timedelta(hours=1)).isoformat()
        use["retention_until"] = (now + timedelta(days=1)).isoformat()
    if publication_sources:
        original = JointReportExport.model_validate_json(originals[0])
        assert original.pricing is not None
        history = HistoryRequest(
            binding=original.pricing.binding,
            window_start=now - timedelta(days=30),
            window_end=now,
        )
        document["profiles"][0]["igdb_id"] = 100
        document["histories"][0]["request"] = history.model_dump(mode="json")
        document["histories"][0]["use"]["request_sha256"] = history.sha256
    budget = CompetitionBudget(len(document["profiles"]), len(document["histories"]))
    document["deadline_seconds"] = budget.strategy_seconds
    plan = CompetitionPlan.model_validate_json(json.dumps(document))
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text("SELECT gmi.configure_strategy(:o,CAST(:p AS jsonb),true)"),
            dict(o=proof.owner, p=plan.model_plan.model_dump_json()),
        )

    def factory(owner):
        return PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )

    with admin.connect() as c:
        identity = c.execute(
            text(
                "SELECT external_identity_id,issuer,subject "
                "FROM gmi.external_identities WHERE user_id=:o"
            ),
            dict(o=proof.owner),
        ).one()
    with runtime.operator_engine.begin() as c:
        assert (
            c.scalar(
                text(
                    "SELECT gmi.configure_test_account("
                    "'grant',1,:o,:i,:issuer,:subject)"
                ),
                dict(
                    o=proof.owner,
                    i=identity[0],
                    issuer=identity[1],
                    subject=identity[2],
                ),
            )["enabled"]
            is True
        )
    context = ProductExecutionContext(proof.owner, uuid4(), "b" * 64)
    run = uuid4()
    charges = tuple(
        StageCharge(
            stage=name,
            cost_policy=plan.model_plan.cost,
            reserved_units=plan.model_plan.cost.reserve(stage),
            state="planned",
        )
        for name, stage in (
            ("strategic_synthesis", "extraction"),
            ("strategic_review", "synthesis"),
        )
    )
    with authorization_scope(proof), factory(proof.owner) as u:
        u.daily_products.reserve(
            context.attempt_id, context.request_sha256, "strategy", charges
        )
        u.daily_products.operation(context, "strategy", run, bind=True)
        u.commit()
    before = snapshot_data(admin)
    if not (successor or product):
        with admin.begin() as c:
            install(c)
    after = snapshot_data(admin)
    new_tables = (*store.TABLES, *registration.TABLES, *publication.TABLES)
    assert {k: v for k, v in after.items() if k not in new_tables} == {
        k: v for k, v in before.items() if k not in new_tables
    }
    report = json.loads(originals[0])["report"]["report_id"]
    rows = [CollectionReceipt(call=call).model_dump(mode="json") for call in plan.calls]
    with admin.begin() as c:
        original_hash = c.scalar(
            text(
                "SELECT sha256 FROM gmi.automatic_report_artifacts "
                "WHERE owner_user_id=:o AND report_id=:r AND artifact_kind='json'"
            ),
            dict(o=proof.owner, r=report),
        )
    with runtime.operator_engine.begin() as c:
        assert c.scalar(
            text(
                "SELECT gmi.configure_competition_collection("
                ":o,CAST(:p AS jsonb),CAST(:r AS jsonb),true)"
            ),
            dict(o=proof.owner, p=plan.model_dump_json(), r=json.dumps(rows)),
        )
    if register:
        with authorization_scope(proof), factory(proof.owner) as u:
            receipt = u.strategy.register_collection(
                report,
                run,
                context,
                original_sha256=original_hash,
                binding="c" * 64,
                plan=plan,
                translation_required=False,
            )
            assert receipt.state == "collecting"
            u.commit()
    prepared = (proof, proofs[1], factory, run, report, plan)
    if publication_sources:
        original_ids = tuple(
            json.loads(raw)["report"]["report_id"] for raw in originals
        )
        return (*prepared, original_ids)
    return prepared
