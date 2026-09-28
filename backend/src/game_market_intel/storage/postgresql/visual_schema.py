"""Explicit forward-only visual extension; never invoked by application startup.

The base Alembic revision remains r5na0027. This separate catalog changes no
existing function or grant and is installed only by an authorized migration login.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

DDL = """
CREATE TABLE gmi.saved_report_visual_admissions (
    admission_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL,
    report_id text COLLATE "C" NOT NULL CHECK(report_id ~ '^report-[0-9a-f]{12}$'),
    configuration jsonb NOT NULL CHECK(jsonb_typeof(configuration)='object'
        AND octet_length(configuration::text)<=2048),
    starts_at timestamptz NOT NULL CHECK(isfinite(starts_at)),
    ends_at timestamptz NOT NULL CHECK(isfinite(ends_at)),
    closed boolean NOT NULL DEFAULT false,
    claims jsonb NOT NULL DEFAULT '{}'::jsonb CHECK(jsonb_typeof(claims)='object'
        AND octet_length(claims::text)<=1024 AND claims - 'web' - 'pdf'='{}'::jsonb),
    UNIQUE(owner_user_id,report_id),
    CHECK(starts_at<ends_at AND ends_at<=starts_at+interval '1 hour')
);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_saved_report_visual(p_action text,p_document jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $visual_config$
DECLARE
    start_time timestamptz;
    end_time timestamptz;
    field_name text;
BEGIN
    IF p_action IS NULL OR p_action NOT IN ('adopt','close')
       OR jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>2048 THEN
        RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    IF p_action='close' THEN
        IF p_document - 'admission_id'<>'{}'::jsonb
           OR jsonb_typeof(p_document->'admission_id') IS DISTINCT FROM 'string'
        THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
        UPDATE gmi.saved_report_visual_admissions SET closed=true
            WHERE admission_id=(p_document->>'admission_id')::uuid;
        RETURN FOUND;
    END IF;
    IF (SELECT count(*) FROM jsonb_object_keys(p_document))<>13
       OR p_document - ARRAY['version','admission_id','owner_user_id','report_id',
           'canonical_sha256','game_id','starts_at','ends_at','web_preparations',
           'pdf_preparations','bytes_per_preparation','delivery','use_basis']<>'{}'::jsonb
    THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    FOREACH field_name IN ARRAY ARRAY['version','admission_id','owner_user_id',
        'report_id','canonical_sha256','starts_at','ends_at','delivery','use_basis'] LOOP
        IF jsonb_typeof(p_document->field_name) IS DISTINCT FROM 'string'
        THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    END LOOP;
    IF p_document->>'version'<>'saved-report-visual-v1'
       OR p_document->>'delivery'<>'private-owner'
       OR (p_document->>'admission_id')::uuid::text<>p_document->>'admission_id'
       OR (p_document->>'owner_user_id')::uuid::text<>p_document->>'owner_user_id'
       OR p_document->>'canonical_sha256' !~ '^[0-9a-f]{64}$'
       OR p_document->>'report_id' !~ '^report-[0-9a-f]{12}$'
       OR p_document->>'starts_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
       OR p_document->>'ends_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$'
       OR jsonb_typeof(p_document->'game_id') IS DISTINCT FROM 'number'
       OR p_document->>'game_id' !~ '^[1-9][0-9]{0,9}$'
       OR (p_document->>'game_id')::bigint>2147483647
       OR p_document->'web_preparations' NOT IN ('0'::jsonb,'1'::jsonb)
       OR p_document->'pdf_preparations' NOT IN ('0'::jsonb,'1'::jsonb)
       OR (p_document->>'web_preparations')::int+(p_document->>'pdf_preparations')::int<1
       OR p_document->'bytes_per_preparation'<>'8388608'::jsonb
       OR length(btrim(p_document->>'use_basis')) NOT BETWEEN 1 AND 500
       OR p_document->>'use_basis' ~ '[[:cntrl:]]'
    THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    start_time:=(p_document->>'starts_at')::timestamptz;
    end_time:=(p_document->>'ends_at')::timestamptz;
    IF end_time<=clock_timestamp() THEN
        RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    -- No upsert, reset, replacement, reopening or deletion. A different ID
    -- cannot replenish the same owner/report. Repeated adoption is an error.
    INSERT INTO gmi.saved_report_visual_admissions
        (admission_id,owner_user_id,report_id,configuration,starts_at,ends_at)
    VALUES ((p_document->>'admission_id')::uuid,(p_document->>'owner_user_id')::uuid,
        p_document->>'report_id',p_document,start_time,end_time);
    RETURN true;
END;
$visual_config$;
"""  # noqa: E501 - frozen SQL, reviewed by exact catalog.

COMMAND = """
CREATE FUNCTION gmi.saved_report_visual_command(
    p_document jsonb,p_use text,p_claim uuid,p_consume boolean
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $visual_command$
DECLARE
    item gmi.saved_report_visual_admissions%ROWTYPE;
    owner_id uuid;
    proof jsonb;
BEGIN
    IF p_claim IS NULL OR p_consume IS NULL OR p_use IS NULL
       OR p_use NOT IN ('web','pdf') OR p_document IS NULL
       OR octet_length(p_document::text)>2048 THEN RETURN false; END IF;
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF owner_id IS NULL OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
    THEN RETURN false; END IF;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
        WHERE admission_id=(p_document->>'admission_id')::uuid FOR UPDATE;
    IF NOT FOUND OR item.configuration IS DISTINCT FROM p_document
       OR item.owner_user_id IS DISTINCT FROM owner_id OR item.closed
       OR clock_timestamp()<item.starts_at OR clock_timestamp()>=item.ends_at
       OR item.configuration->>(p_use || '_preparations') IS DISTINCT FROM '1'
    THEN RETURN false; END IF;
    IF NULLIF(current_setting('app.password_session_id',true),'') IS NULL
       OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NULL
    THEN RETURN false; END IF;
    proof:=jsonb_build_object('claim',p_claim,'session',
        current_setting('app.password_session_id',true),'credential',
        current_setting('app.password_credential_digest',true),'policy',
        current_setting('app.password_policy_version',true));
    IF p_consume THEN
        IF item.claims ? p_use THEN RETURN false; END IF;
        UPDATE gmi.saved_report_visual_admissions SET claims=claims ||
            jsonb_build_object(p_use,proof) WHERE admission_id=item.admission_id;
        RETURN true;
    END IF;
    RETURN item.claims->p_use IS NOT DISTINCT FROM proof;
END;
$visual_command$;
"""


def _install_visual_schema_v1(connection: Connection) -> None:
    """Frozen initial catalog, retained for exact forward-upgrade verification."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
    connection.exec_driver_sql("SET LOCAL lock_timeout = '1s'")
    if connection.execute(
        text("SELECT version_num FROM public.gmi_alembic_version")
    ).scalars().all() != ["r5na0027"]:
        raise ValueError("Visual extension requires the exact base revision.")
    connection.exec_driver_sql(DDL)
    table = "gmi.saved_report_visual_admissions"
    connection.exec_driver_sql(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    connection.exec_driver_sql(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    connection.exec_driver_sql(f"REVOKE ALL ON {table} FROM PUBLIC")
    connection.exec_driver_sql(
        f"GRANT SELECT,INSERT,UPDATE ON {table} TO gmi_auth_function_owner"
    )
    connection.exec_driver_sql(
        f"CREATE POLICY saved_visual_functions ON {table} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(CONFIGURE))
    connection.execute(text(COMMAND))
    for signature, role in (
        ("configure_saved_report_visual(text,jsonb)", "gmi_operator_runtime"),
        (
            "saved_report_visual_command(jsonb,text,uuid,boolean)",
            "gmi_authenticated_runtime",
        ),
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role}"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )


def install_visual_schema(connection: Connection) -> None:
    """Fresh installation includes explicit operator retry, within one transaction."""
    from game_market_intel.storage.postgresql.visual_retry_schema import (
        upgrade_visual_retry_schema,
    )

    _install_visual_schema_v1(connection)
    upgrade_visual_retry_schema(connection)
