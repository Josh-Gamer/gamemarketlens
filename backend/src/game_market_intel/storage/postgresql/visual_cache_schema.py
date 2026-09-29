"""Explicit, all-closed forward upgrade of the independent visual catalog.

No startup migration, Alembic/security change, role creation or research grant.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.visual_schema import CONFIGURE as V1_CONFIGURE

DDL = """
ALTER TABLE gmi.saved_report_visual_admissions
 ADD COLUMN display_ends_at timestamptz,
 ADD COLUMN web_cache bytea CHECK(octet_length(web_cache)<=8400908),
 ADD COLUMN pdf_cache bytea CHECK(octet_length(pdf_cache)<=8400908),
 ADD CONSTRAINT saved_visual_display_window CHECK(
    display_ends_at IS NULL OR (
      isfinite(display_ends_at) AND ends_at<=display_ends_at
      AND display_ends_at<=starts_at+interval '30 days'));
"""

# Preserve the reviewed v1 validation verbatim; only explicit v2 adds a cutoff.
CONFIGURE = (
    V1_CONFIGURE.replace("CREATE FUNCTION", "CREATE OR REPLACE FUNCTION", 1)
    .replace(
        "    field_name text;", "    field_name text;\n    display_time timestamptz;"
    )
    .replace("SET closed=true", "SET closed=true,web_cache=NULL,pdf_cache=NULL")
    .replace(
        "IF (SELECT count(*) FROM jsonb_object_keys(p_document))<>13",
        "IF (SELECT count(*) FROM jsonb_object_keys(p_document))<>\n"
        "       (CASE WHEN p_document->>'version'='saved-report-visual-v2' "
        "THEN 14 ELSE 13 END)",
    )
    .replace(
        "'pdf_preparations','bytes_per_preparation','delivery','use_basis']",
        "'pdf_preparations','bytes_per_preparation','delivery','use_basis','display_ends_at']",
    )
    .replace(
        "IF p_document->>'version'<>'saved-report-visual-v1'",
        """IF p_document->>'version' NOT IN
       ('saved-report-visual-v1','saved-report-visual-v2')
       OR (p_document->>'version'='saved-report-visual-v1'
           AND p_document ? 'display_ends_at')""",
    )
    .replace(
        "    -- No upsert, reset, replacement, reopening or deletion.",
        """    IF p_document->>'version'='saved-report-visual-v2' THEN
        IF jsonb_typeof(p_document->'display_ends_at') IS DISTINCT FROM 'string'
           OR p_document->>'display_ends_at' !~
           '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
        THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
        display_time:=(p_document->>'display_ends_at')::timestamptz;
    END IF;
    -- No upsert, reset, replacement, reopening or deletion.""",
    )
    .replace(
        "(admission_id,owner_user_id,report_id,configuration,starts_at,ends_at)",
        "(admission_id,owner_user_id,report_id,configuration,starts_at,ends_at,display_ends_at)",
    )
    .replace(
        "p_document->>'report_id',p_document,start_time,end_time);",
        "p_document->>'report_id',p_document,start_time,end_time,display_time);",
    )
)

CACHE = """
CREATE FUNCTION gmi.saved_report_visual_cache(
    p_document jsonb,p_use text,p_action text,p_claim uuid,p_payload bytea
) RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $visual_cache$
DECLARE
    item gmi.saved_report_visual_admissions%ROWTYPE;
    owner_id uuid;
    payload bytea;
BEGIN
    IF p_document IS NULL OR jsonb_typeof(p_document)<>'object'
       OR octet_length(p_document::text)>2048
       OR p_use IS NULL OR p_use NOT IN ('web','pdf')
       OR p_action IS NULL OR p_action NOT IN ('load','check','store')
       OR (p_action<>'store' AND (p_claim IS NOT NULL OR p_payload IS NOT NULL))
    THEN RETURN NULL; END IF;
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF owner_id IS NULL OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
       OR NULLIF(current_setting('app.password_session_id',true),'') IS NULL
       OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NULL
    THEN RETURN NULL; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
      WHERE admission_id=(p_document->>'admission_id')::uuid FOR UPDATE;
    IF NOT FOUND OR item.configuration IS DISTINCT FROM p_document
       OR item.owner_user_id IS DISTINCT FROM owner_id OR item.closed
       OR item.configuration->>'version' IS DISTINCT FROM 'saved-report-visual-v2'
       OR item.display_ends_at IS NULL
       OR clock_timestamp()<item.starts_at OR clock_timestamp()>=item.display_ends_at
       OR item.configuration->>(p_use || '_preparations') IS DISTINCT FROM '1'
    THEN RETURN NULL; END IF;
    payload:=CASE WHEN p_use='web' THEN item.web_cache ELSE item.pdf_cache END;
    IF p_action='store' THEN
        IF p_payload IS NULL OR octet_length(p_payload) NOT BETWEEN 13 AND 8400908
           OR payload IS NOT NULL
           OR gmi.saved_report_visual_command(p_document,p_use,p_claim,false)
                IS DISTINCT FROM true
        THEN RETURN NULL; END IF;
        UPDATE gmi.saved_report_visual_admissions SET
          web_cache=CASE WHEN p_use='web' THEN p_payload ELSE web_cache END,
          pdf_cache=CASE WHEN p_use='pdf' THEN p_payload ELSE pdf_cache END
          WHERE admission_id=item.admission_id;
        RETURN decode('01','hex');
    END IF;
    IF payload IS NULL OR NOT item.claims ? p_use THEN RETURN NULL; END IF;
    IF p_action='check' THEN RETURN decode('01','hex'); END IF;
    RETURN payload;
END;
$visual_cache$;
"""

EXPIRE = """
CREATE FUNCTION gmi.expire_saved_report_visual_cache(p_id uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $visual_expire$
BEGIN
    -- May only remove already closed/expired bytes. Never read, close early,
    -- renew, reset claims or scan another admission.
    UPDATE gmi.saved_report_visual_admissions SET web_cache=NULL,pdf_cache=NULL
      WHERE admission_id=p_id AND
        (closed OR clock_timestamp()>=display_ends_at)
        AND (web_cache IS NOT NULL OR pdf_cache IS NOT NULL);
    RETURN FOUND;
END;
$visual_expire$;
"""

DELETE = """
CREATE FUNCTION gmi.delete_saved_report_visual_cache(p_report text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $visual_delete$
DECLARE owner_id uuid;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF owner_id IS NULL OR p_report IS NULL
       OR p_report !~ '^report-[0-9a-f]{12}$'
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
    THEN RETURN false; END IF;
    UPDATE gmi.saved_report_visual_admissions
      SET closed=true,web_cache=NULL,pdf_cache=NULL
      WHERE owner_user_id=owner_id AND report_id=p_report AND NOT closed;
    RETURN FOUND;
END;
$visual_delete$;
"""

SIGNATURES = (
    "saved_report_visual_cache(jsonb,text,text,uuid,bytea)",
    "expire_saved_report_visual_cache(uuid)",
    "delete_saved_report_visual_cache(text)",
)


def upgrade_visual_cache_schema(connection: Connection) -> None:
    from game_market_intel.storage.postgresql.password_recovery_catalog import (
        admit_password_catalog,
    )
    from game_market_intel.storage.postgresql.research_cost_catalog import (
        catalog_fingerprint,
    )
    from game_market_intel.storage.postgresql.visual_catalog import (
        VISUAL_CATALOG_SHA256,
        admit_visual_catalog,
        visual_catalog_snapshot,
    )

    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
    connection.exec_driver_sql("SET LOCAL lock_timeout = '1s'")
    from game_market_intel.storage.postgresql.security_contract import (
        SECURITY_PROFILES,
        latest_security_profile,
    )

    profile = latest_security_profile(connection)
    if profile not in SECURITY_PROFILES:
        raise ValueError("Private cache requires an admitted security profile.")
    admit_password_catalog(connection, revision=profile)
    connection.exec_driver_sql(
        "LOCK TABLE gmi.saved_report_visual_admissions IN ACCESS EXCLUSIVE MODE"
    )
    if (
        catalog_fingerprint(visual_catalog_snapshot(connection))
        != VISUAL_CATALOG_SHA256
    ):
        raise ValueError("Private cache requires the exact prior visual catalog.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_report_visual_admissions "
            "WHERE NOT closed)"
        )
    ):
        raise ValueError("Close every visual admission before upgrading.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(DDL)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (CONFIGURE, CACHE, EXPIRE, DELETE):
        connection.execute(text(statement))
    for signature in SIGNATURES:
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    admit_visual_catalog(connection, durable=True)
