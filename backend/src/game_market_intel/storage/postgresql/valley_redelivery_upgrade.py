"""A single, separately audited delivery of the already claimed Stardew edition."""

# The SQL body substitutions are checked against the exact SC98 catalog.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as study,
)
from game_market_intel.storage.postgresql import valley_review_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.cohort_study_upgrade import original
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import CLAIM, CONTROL
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v99-valley-redelivery"
OWNER_HASH = "e0794eb8449ac3660678f985071a6847ee03f6cdcdb9ccc29a1ca8e33bea3ffd"
CLOSED_LINEAGE = "d8b10616415681fe65b05e96b5fe18e0d189465a6335bf8132ec0aaa2dd45ae4"
POLICY_HASH = "1ec7ad61e27b5b8ef351950196580a65f24ed560683b025ff3c9981ae4910161"
PREFIX = "valley_redelivery_"
POLICY = f"""EXISTS (SELECT FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
    WHERE c.enabled AND p.revision=39 AND p.sha256='{POLICY_HASH}' AND p.sha256=encode(sha256(p.content),'hex')
    AND p.policy->>'audience'='all_admitted' AND (p.policy->>'expires_at' IS NULL OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))"""

# The same tuple serialization as the original independent operator lineage. No
# provider text or credentials are returned. Never reopen the paid graph.
EVIDENCE = f"""(r.ordinal=99 AND r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL AND r.verdict='usable'
    AND r.reading_claims->>'valley_pdf/baseline/zh-CN'='{study.REDELIVERY_EDITION}'
    AND (SELECT count(*) FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner AND p.ordinal BETWEEN 94 AND 99
        AND p.opened_at=r.opened_at AND p.deadline=r.deadline AND p.stopped_at IS NOT NULL
        AND (p.reserved_at IS NULL OR (p.invoked_at IS NOT NULL AND p.settled_at IS NOT NULL AND p.actual_units IS NOT NULL
            AND p.released_at IS NULL AND p.verdict='usable'))) = 6
    AND (SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.ordinal,p.request_hash,p.response_id,
            p.receipt#>>'{{observation,response_sha256}}',p.parsed_sha256,p.verdict,p.next_ordinal) ORDER BY p.ordinal)::text,'[]'),'UTF8')),'hex')
        FROM gmi.paired_followup_cases p WHERE p.owner_id=p_owner AND p.ordinal BETWEEN 94 AND 99
        AND p.settled_at IS NOT NULL)='{CLOSED_LINEAGE}')"""

STATE = f"""jsonb_build_object('edition_sha256','{study.REDELIVERY_EDITION}','opened_at',r.redelivery_opened_at,
    'deadline',r.redelivery_opened_at+interval '30 minutes','web_at',r.redelivery_web_at,
    'pdf_at',r.redelivery_pdf_at,'stopped_at',r.redelivery_stopped_at)"""


def control_definition(source: str) -> str:
    branch = f"""IF p_action IN ('open_valley_redelivery','read_valley_redelivery','stop_valley_redelivery') THEN
        IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{OWNER_HASH}'
            OR (p_action='open_valley_redelivery' AND p_root IS DISTINCT FROM '{study.REDELIVERY_EDITION}')
            OR (p_action<>'open_valley_redelivery' AND p_root IS NOT NULL)
        THEN RAISE EXCEPTION 'Invalid redelivery control'; END IF;
        IF p_action='read_valley_redelivery' THEN
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE ordinal=99 AND owner_id=p_owner;
        ELSE
            PERFORM gmi.password_policy_lock();
            PERFORM pg_advisory_xact_lock(18413,14);
            PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE ordinal=99 AND owner_id=p_owner FOR UPDATE;
            IF p_action='open_valley_redelivery' THEN
                IF r.redelivery_opened_at IS NOT NULL OR {EVIDENCE} IS DISTINCT FROM true
                    OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {POLICY}
                THEN RAISE EXCEPTION 'Redelivery opening unavailable'; END IF;
                previous_owner_setting:=current_setting('app.current_user_id',true);
                PERFORM set_config('app.current_user_id',p_owner::text,true);
                SELECT EXISTS ({original(study.SAMPLE)}) INTO original_visible;
                PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
                IF NOT original_visible THEN RAISE EXCEPTION 'Redelivery original unavailable'; END IF;
                UPDATE gmi.paired_followup_cases SET redelivery_opened_at=clock_timestamp()
                    WHERE ordinal=99 AND owner_id=p_owner RETURNING * INTO STRICT r;
            ELSIF r.redelivery_opened_at IS NULL THEN
                RAISE EXCEPTION 'Redelivery was never opened';
            ELSIF r.redelivery_stopped_at IS NULL THEN
                UPDATE gmi.paired_followup_cases SET redelivery_stopped_at=clock_timestamp()
                    WHERE ordinal=99 AND owner_id=p_owner RETURNING * INTO STRICT r;
            END IF;
        END IF;
        RETURN {STATE};
    END IF;"""
    return replace_once(source, "\nBEGIN\n", "\nBEGIN\n    " + branch + "\n")


def claim_definition(source: str) -> str:
    branch = f"""IF p_lineage IN ('{PREFIX}check','{PREFIX}web','{PREFIX}pdf') THEN
        IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{OWNER_HASH}'
            OR nullif(current_setting('app.current_user_id',true),'')::uuid IS DISTINCT FROM p_owner
            OR nullif(current_setting('app.password_session_id',true),'') IS NULL
            OR p_confirmation IS NOT NULL OR p_hash IS DISTINCT FROM '{study.REDELIVERY_EDITION}'
            OR p_op IS DISTINCT FROM '{study.NODES[-1].operation}'::uuid
        THEN RAISE EXCEPTION 'Invalid redelivery request'; END IF;
        IF p_lineage='{PREFIX}check' THEN
            IF gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Redelivery session unavailable'; END IF;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE ordinal=99 AND owner_id=p_owner;
        ELSE
            IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Redelivery session unavailable'; END IF;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE ordinal=99 AND owner_id=p_owner FOR UPDATE;
        END IF;
        IF gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {POLICY}
            OR {EVIDENCE} IS DISTINCT FROM true OR NOT EXISTS ({original(study.SAMPLE)})
        THEN RAISE EXCEPTION 'Redelivery original or authority unavailable'; END IF;
        stamp:=clock_timestamp();
        IF r.redelivery_opened_at IS NULL OR r.redelivery_stopped_at IS NOT NULL
            OR stamp<r.redelivery_opened_at OR stamp>=r.redelivery_opened_at+interval '30 minutes'
        THEN RAISE EXCEPTION USING ERRCODE='GMV01', MESSAGE='Redelivery window closed'; END IF;
        IF p_lineage='{PREFIX}web' AND r.redelivery_web_at IS NULL THEN
            UPDATE gmi.paired_followup_cases SET redelivery_web_at=stamp WHERE ordinal=99 AND owner_id=p_owner;
        ELSIF p_lineage='{PREFIX}pdf' AND r.redelivery_web_at IS NOT NULL AND r.redelivery_pdf_at IS NULL THEN
            UPDATE gmi.paired_followup_cases SET redelivery_pdf_at=stamp WHERE ordinal=99 AND owner_id=p_owner;
        ELSIF p_lineage<>'{PREFIX}check' THEN
            RETURN jsonb_build_object('allowed',false,'deadline',r.redelivery_opened_at+interval '30 minutes');
        END IF;
        RETURN jsonb_build_object('allowed',true,'deadline',r.redelivery_opened_at+interval '30 minutes');
    END IF;"""
    return replace_once(source, "\nBEGIN\n", "\nBEGIN\n    " + branch + "\n")


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS(SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("A quality study is still open or unresolved.")
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    columns = (
        "redelivery_opened_at",
        "redelivery_web_at",
        "redelivery_pdf_at",
        "redelivery_stopped_at",
    )
    sql(
        "ALTER TABLE gmi.paired_followup_cases "
        + ", ".join(f"ADD COLUMN {c} timestamptz" for c in columns)
    )
    sql("""ALTER TABLE gmi.paired_followup_cases ADD CONSTRAINT paired_followup_redelivery_sequence CHECK (
        (redelivery_opened_at IS NULL AND redelivery_web_at IS NULL AND redelivery_pdf_at IS NULL AND redelivery_stopped_at IS NULL) OR
        (ordinal=99 AND redelivery_opened_at IS NOT NULL AND stopped_at IS NOT NULL AND redelivery_opened_at>=stopped_at
        AND (redelivery_web_at IS NULL OR (redelivery_web_at>=redelivery_opened_at AND redelivery_web_at<redelivery_opened_at+interval '30 minutes'))
        AND (redelivery_pdf_at IS NULL OR (redelivery_web_at IS NOT NULL AND redelivery_pdf_at>=redelivery_web_at AND redelivery_pdf_at<redelivery_opened_at+interval '30 minutes'))
        AND (redelivery_stopped_at IS NULL OR redelivery_stopped_at>=coalesce(redelivery_pdf_at,redelivery_web_at,redelivery_opened_at))))""")
    sql(
        f"GRANT UPDATE({','.join(columns)}) ON gmi.paired_followup_cases TO gmi_auth_function_owner"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
