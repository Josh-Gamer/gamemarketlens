"""Restricted SC62 fixture and independent readback of the reviewed event boundary."""

from contextlib import contextmanager
from functools import partial
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import event_funding_catalog
from tools.verification import (
    commercial_product_pipeline,
    event_product_pipeline_fixture,
    event_semantic_pipeline,
    product_queue_pipeline,
)
from tools.verification import (
    postgresql_foundation as pg,
)


@contextmanager
def funded_event_fixture():
    """Use the normal policy configuration and application dispatch paths."""
    qualify = product_queue_pipeline.qualify_with_adoption

    def migrate(resources, *args, **kwargs):
        admin, _runtime, url, roles, *_ = resources
        migration = pg.create_postgresql_engine(
            pg._role_specific_url(url, pg._principal(roles, "migration"))
        )
        try:
            with migration.connect() as connection:
                pg._run_alembic(connection, "upgrade", event_funding_catalog.REVISION)
            with admin.connect() as reader:
                event_funding_catalog.admit_event_funding_catalog(reader)
                assert reader.scalar(
                    text("SELECT gmi.security_contract_version()")
                ) == (event_funding_catalog.CONTRACT)
        finally:
            migration.dispose()
        return qualify(resources, *args, **kwargs)

    event_semantic_pipeline.SemanticWire.named_requests = []
    with (
        patch.object(product_queue_pipeline, "qualify_with_adoption", migrate),
        patch.object(
            event_product_pipeline_fixture,
            "activate_events",
            partial(event_product_pipeline_fixture.activate_events, funded_events=True),
        ),
        patch.object(
            commercial_product_pipeline,
            "NewsWire",
            event_semantic_pipeline.SemanticWire,
        ),
    ):
        yield


def check_pending_guards(admin, owner, request):
    """Exercise the native source prerequisite. Each fictional fault rolls back."""
    scope = dict(owner=owner, request=request)
    sql = text("SELECT gmi.read_official_web_event_input_internal(:owner,:request)")
    short_hold = "Account or site lost the original source holds."
    with admin.connect() as c, c.begin() as transaction:
        c.execute(
            text("SELECT set_config('app.current_user_id',:u,true)"), {"u": str(owner)}
        )
        assert c.scalar(sql, scope)
        for mutation, error in (
            (
                "UPDATE gmi.research_cost_control SET held_units=held_units-1 "
                "WHERE singleton=1 AND held_units=16000000",
                short_hold,
            ),
            (
                "UPDATE gmi.research_cost_owners SET held_units=held_units-1 "
                "WHERE owner_user_id=:owner AND held_units=16000000",
                short_hold,
            ),
            (
                "UPDATE gmi.research_cost_owners SET eligible=false "
                "WHERE owner_user_id=:owner AND eligible",
                short_hold,
            ),
            (
                "WITH source AS (SELECT operation_id,owner_user_id,binding_sha256 "
                "FROM gmi.official_web_collection_records WHERE owner_user_id=:owner "
                "AND attempt_id=:request ORDER BY operation_id LIMIT 1), receipt AS ("
                "SELECT source.*,jsonb_build_object('binding_sha256',binding_sha256,"
                "'actual_usd_nano',123,'verified_at',clock_timestamp(),"
                "'evidence_sha256',repeat('a',64)) AS evidence FROM source) "
                "INSERT INTO gmi.official_web_money_receipts("
                "operation_id,owner_user_id,"
                "binding_sha256,content,evidence,receipt_sha256) SELECT operation_id,"
                "owner_user_id,binding_sha256,bytes,evidence,"
                "encode(sha256(bytes),'hex') "
                "FROM receipt CROSS JOIN LATERAL (SELECT gmi.news_binding_canonical("
                "evidence,0) AS bytes) raw",
                "Original source reservations unavailable.",
            ),
        ):
            savepoint = c.begin_nested()
            try:
                assert c.execute(text(mutation), scope).rowcount == 1
                try:
                    c.scalar(sql, scope)
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "P0001"
                    assert exc.orig.diag.message_primary == error
                else:
                    raise AssertionError(
                        "The native event prerequisite accepted the fault"
                    )
            finally:
                savepoint.rollback()
            assert c.scalar(sql, scope)
        transaction.rollback()


def reviewed_boundary(
    admin, owner, *, before_accounting, version="reviewed-event-accounting-wait-v1"
):
    """Reconcile the task, immutable news, two source holds, and both model stages."""
    with admin.connect() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        row = (
            connection.execute(
                text(
                    "SELECT w.scope,convert_from(j.execution_checkpoint_content,'UTF8')"
                    "::jsonb AS checkpoint,convert_from(s.content,'UTF8')"
                    "::jsonb AS saved,"
                    "s.sha256,encode(sha256(s.content),'hex') AS observed,a.state "
                    "FROM gmi.official_web_accounting_waits w JOIN gmi.product_jobs j "
                    "USING(owner_user_id,request_id) JOIN gmi.saved_news_outcomes s "
                    "ON (s.owner_user_id,s.attempt_id)=(w.owner_user_id,w.request_id) "
                    "JOIN gmi.daily_product_attempts a "
                    "ON (a.owner_user_id,a.attempt_id)="
                    "(w.owner_user_id,w.request_id) WHERE w.owner_user_id=:owner"
                ),
                dict(owner=owner),
            )
            .mappings()
            .one()
        )
        journals = connection.scalars(
            text(
                "SELECT record FROM gmi.official_web_collection_records "
                "WHERE owner_user_id=:owner AND attempt_id=:request"
            ),
            dict(owner=owner, request=row["scope"]["request_id"]),
        ).all()
    assert row["sha256"] == row["observed"]
    assert row["scope"]["version"] == version
    web = row["saved"]["web"]
    assert {source["kind"] for source in web} == {"search", "extract"} and len(web) == 2
    assert all(
        source["reservation_at_review"]["reserved_usd_nano"] == 8_000_000
        for source in web
    )
    assert {source["operation_id"] for source in web} == {
        ref["operation_id"] for ref in row["scope"]["sources"]
    }
    assert len(journals) == 2 and all(j["state"] == "finished" for j in journals)
    assert row["saved"]["kind"] == "reviewed"
    if before_accounting:
        checkpoint = row["checkpoint"]
        assert checkpoint["current"] is None
        assert checkpoint["completed"][-1]["phase"] == "news"
        assert row["state"]["result"] is None
        assert all(
            j["money"] is None and j["credits"] is None and "budget_assessment" not in j
            for j in journals
        )
        assert all(
            charge["receipt"]["money"] is None
            and "budget_assessment" not in charge["receipt"]
            for charge in row["state"]["source_charges"]
        )
    else:
        charges = sorted(float(j["credits"]["charged_credits"]) for j in journals)
        assert charges == [0, 1]
        assert all(j["money"] is None and "budget_assessment" in j for j in journals)
    return row["sha256"]
