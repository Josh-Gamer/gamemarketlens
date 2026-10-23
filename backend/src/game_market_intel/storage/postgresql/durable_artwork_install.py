"""Install bounded artwork components only inside an admitted successor migration."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import durable_artwork_schema as schema
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

# Reviewed SQL literals.
# ruff: noqa: E501
CONFIGURE_SIGNATURE = "private_report_visual(uuid,text,text,integer)"
COMMAND_SIGNATURE = "saved_report_visual_command(jsonb,text,uuid,boolean)"
CACHE_SIGNATURE = "saved_report_visual_cache(jsonb,text,text,uuid,bytea)"


def configuration(previous: str) -> str:
    return replace_once(
        previous,
        "    -- Existing immutable grants require no owner-wide write lock.",
        """    IF gmi.require_saved_artwork_original(p_report,p_digest,true) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    -- Existing immutable grants require no owner-wide write lock.""",
    )


def command(previous: str) -> str:
    value = replace_once(
        previous,
        "    SELECT * INTO item FROM gmi.saved_report_visual_admissions",
        """    IF gmi.require_saved_artwork_original(p_document->>'report_id',
        p_document->>'canonical_sha256',true) IS DISTINCT FROM true
    THEN RETURN false; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions""",
    )
    value = replace_once(
        value,
        "    IF p_consume THEN\n        IF item.claims ? p_use THEN RETURN false; END IF;",
        """    IF NULLIF(current_setting('app.product_job_worker',true),'') IS NOT NULL THEN
        proof:=proof || jsonb_build_object('worker',current_setting('app.product_job_worker',true),
            'fence',current_setting('app.product_job_fence',true));
    END IF;
    IF p_consume THEN
        IF item.claims ? p_use THEN RETURN false; END IF;""",
    )
    return replace_once(
        value,
        "            jsonb_build_object(p_use,proof) WHERE admission_id=item.admission_id;",
        """            jsonb_build_object(p_use,proof),
            web_outcome=CASE WHEN p_use='web' THEN jsonb_build_object(
                'state','preparing','at',clock_timestamp(),'claim',p_claim,
                'deadline',least(item.ends_at,clock_timestamp()+interval '24 seconds')) ELSE web_outcome END,
            pdf_outcome=CASE WHEN p_use='pdf' THEN jsonb_build_object(
                'state','preparing','at',clock_timestamp(),'claim',p_claim,
                'deadline',least(item.ends_at,clock_timestamp()+interval '24 seconds')) ELSE pdf_outcome END
            WHERE admission_id=item.admission_id;""",
    )


def cache(previous: str) -> str:
    value = replace_once(
        previous,
        "    SELECT * INTO item FROM gmi.saved_report_visual_admissions",
        """    IF gmi.require_saved_artwork_original(p_document->>'report_id',
        p_document->>'canonical_sha256',true) IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions""",
    )
    return replace_once(
        value,
        "          pdf_cache=CASE WHEN p_use='pdf' THEN p_payload ELSE pdf_cache END",
        """          pdf_cache=CASE WHEN p_use='pdf' THEN p_payload ELSE pdf_cache END,
          web_outcome=CASE WHEN p_use='web' THEN jsonb_build_object(
            'state','ready','at',clock_timestamp(),'claim',p_claim) ELSE web_outcome END,
          pdf_outcome=CASE WHEN p_use='pdf' THEN jsonb_build_object(
            'state','ready','at',clock_timestamp(),'claim',p_claim) ELSE pdf_outcome END""",
    )


def install_components(connection: Connection) -> None:
    """Caller owns predecessor admission/transaction; never grants table access."""
    definitions = (
        configuration(body(connection, CONFIGURE_SIGNATURE)),
        command(body(connection, COMMAND_SIGNATURE)),
        cache(body(connection, CACHE_SIGNATURE)),
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.DDL))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (schema.GUARD, *definitions, schema.STATUS, schema.RECORD):
        connection.execute(text(definition))
    for signature in (
        schema.GUARD_SIGNATURE,
        schema.STATUS_SIGNATURE,
        schema.RECORD_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for signature in (schema.STATUS_SIGNATURE, schema.RECORD_SIGNATURE):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
