"""SC100. Bind one independently audited PDF delivery to its authenticated operation."""

# The predecessor definitions are admitted before either function body is extended.
# ruff: noqa: E501

import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    valley_review_manifest as study,
)
from game_market_intel.storage.postgresql import valley_redelivery_catalog as prior
from game_market_intel.storage.postgresql import valley_redelivery_upgrade as history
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

CONTRACT = "gml-security-v100-valley-pdf-delivery"
PREFIX = "valley_pdf_delivery_"
MAX_BYTES = 16_777_216
MAX_LINEAGE_LENGTH = len(PREFIX + "finalize//") + 64 + len(str(MAX_BYTES))
CLAIMS = {
    "valley_pdf/baseline/en": "b123410324fb742482509c5fb4896ba5597dbffb9492834ba9076e11297657a3",
    "valley_pdf/baseline/zh-CN": study.REDELIVERY_EDITION,
    "valley_pdf/baseline/zh-TW": "8190db6f986d4d2d6193148c6b8035198fa022df8ef2fc53e1f797ff250d4137",
    "valley_pdf/candidate/en": "24e71a604afae1bf3aac40d1e9685bc95475d3576b0ecddd16b71beded7acebb",
    "valley_pdf/candidate/zh-CN": "903eba7ae93ad0d709fb0d3b1d3630d1a31e491666dd483a638b0087739af54b",
    "valley_pdf/candidate/zh-TW": "510eee91d605de6b9ffa1f85298904b8e61f039ff37cf9f53c85dd97a8fdf874",
}
CHARGES = {"94": 5383050, "97": 5025800, "98": 4831300, "99": 5401300}
PREDECESSOR = f"""({history.EVIDENCE}
    AND r.redelivery_stopped_at IS NOT NULL AND r.redelivery_web_at IS NOT NULL AND r.redelivery_pdf_at IS NULL
    AND r.reading_claims-'valley_rebuild'='{json.dumps(CLAIMS, sort_keys=True)}'::jsonb
    AND (SELECT jsonb_object_agg(p.ordinal::text,p.actual_units) FROM gmi.paired_followup_cases p
        WHERE p.owner_id=p_owner AND p.ordinal BETWEEN 94 AND 99 AND p.settled_at IS NOT NULL)
        ='{json.dumps(CHARGES, sort_keys=True)}'::jsonb)"""
DEADLINE = "(r.pdf_delivery_audit->>'opened_at')::timestamptz+interval '30 minutes'"
AUDIT_KEYS = (
    "opened_at",
    "stopped_at",
    "claimed_at",
    "binding_sha256",
    "finalized_at",
    "content_sha256",
    "byte_length",
)
STATE = (
    "jsonb_build_object('edition_sha256','"
    + study.REDELIVERY_EDITION
    + "','deadline',"
    + DEADLINE
    + ","
    + ",".join(f"'{k}',r.pdf_delivery_audit->'{k}'" for k in AUDIT_KEYS)
    + ")"
)


def control_definition(source: str) -> str:
    branch = f"""IF p_action IN ('open_valley_pdf_delivery','read_valley_pdf_delivery','stop_valley_pdf_delivery') THEN
        IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{history.OWNER_HASH}'
            OR (p_action='open_valley_pdf_delivery' AND p_root IS DISTINCT FROM '{study.REDELIVERY_EDITION}')
            OR (p_action<>'open_valley_pdf_delivery' AND p_root IS NOT NULL)
        THEN RAISE EXCEPTION 'Invalid PDF delivery control'; END IF;
        IF p_action='read_valley_pdf_delivery' THEN
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99;
        ELSE
            PERFORM gmi.password_policy_lock();
            PERFORM pg_advisory_xact_lock(18413,14);
            PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99 FOR UPDATE;
            IF p_action='open_valley_pdf_delivery' THEN
                IF r.pdf_delivery_audit IS NOT NULL OR {PREDECESSOR} IS DISTINCT FROM true
                    OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {history.POLICY}
                THEN RAISE EXCEPTION 'PDF delivery opening unavailable'; END IF;
                previous_owner_setting:=current_setting('app.current_user_id',true);
                PERFORM set_config('app.current_user_id',p_owner::text,true);
                SELECT EXISTS ({original(study.SAMPLE)}) INTO original_visible;
                PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
                IF NOT original_visible THEN RAISE EXCEPTION 'PDF delivery original unavailable'; END IF;
                UPDATE gmi.paired_followup_cases SET pdf_delivery_audit=jsonb_build_object('opened_at',clock_timestamp())
                    WHERE owner_id=p_owner AND ordinal=99 RETURNING * INTO STRICT r;
            ELSIF r.pdf_delivery_audit IS NULL THEN
                RAISE EXCEPTION 'PDF delivery was never opened';
            ELSIF NOT r.pdf_delivery_audit ? 'stopped_at' THEN
                UPDATE gmi.paired_followup_cases SET pdf_delivery_audit=pdf_delivery_audit||jsonb_build_object('stopped_at',clock_timestamp())
                    WHERE owner_id=p_owner AND ordinal=99 RETURNING * INTO STRICT r;
            END IF;
        END IF;
        RETURN {STATE};
    END IF;"""
    return replace_once(source, "\nBEGIN\n", "\nBEGIN\n    " + branch + "\n")


def claim_definition(source: str) -> str:
    branch = f"""IF starts_with(p_lineage,'{PREFIX}') THEN
      DECLARE
        binding_digest text;
        session_id uuid := nullif(current_setting('app.password_session_id',true),'')::uuid;
        digest text;
        nbytes integer;
        allowed boolean := false;
      BEGIN
        IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{history.OWNER_HASH}'
            OR nullif(current_setting('app.current_user_id',true),'')::uuid IS DISTINCT FROM p_owner
            OR session_id IS NULL OR p_confirmation IS NULL OR p_hash IS DISTINCT FROM '{study.REDELIVERY_EDITION}'
            OR p_op IS DISTINCT FROM '{study.NODES[-1].operation}'::uuid
        THEN RAISE EXCEPTION 'Invalid PDF delivery request'; END IF;
        IF p_lineage NOT IN ('{PREFIX}check','{PREFIX}claim') THEN
            IF length(p_lineage)>{MAX_LINEAGE_LENGTH} OR p_lineage !~ '^{PREFIX}finalize/[0-9a-f]{{64}}/[1-9][0-9]{{0,7}}$'
            THEN RAISE EXCEPTION 'Invalid PDF delivery receipt'; END IF;
            digest:=split_part(p_lineage,'/',2);
            nbytes:=split_part(p_lineage,'/',3)::integer;
            IF nbytes>{MAX_BYTES} THEN RAISE EXCEPTION 'Oversized PDF delivery receipt'; END IF;
        END IF;
        IF p_lineage='{PREFIX}check' THEN
            IF gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'PDF delivery session unavailable'; END IF;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99;
        ELSE
            IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'PDF delivery session unavailable'; END IF;
            SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal=99 FOR UPDATE;
        END IF;
        IF gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {history.POLICY}
            OR {PREDECESSOR} IS DISTINCT FROM true OR NOT EXISTS ({original(study.SAMPLE)})
        THEN RAISE EXCEPTION 'PDF delivery evidence or authority unavailable'; END IF;
        stamp:=clock_timestamp();
        IF r.pdf_delivery_audit IS NULL OR r.pdf_delivery_audit ? 'stopped_at'
            OR stamp<(r.pdf_delivery_audit->>'opened_at')::timestamptz OR stamp>={DEADLINE}
        THEN RAISE EXCEPTION USING ERRCODE='GMV01', MESSAGE='PDF delivery window closed'; END IF;
        binding_digest:=encode(sha256(convert_to(jsonb_build_array(p_owner,session_id,p_op,'{PREFIX}claim',p_hash,p_confirmation)::text,'UTF8')),'hex');
        IF p_lineage='{PREFIX}check' THEN
            allowed:=NOT r.pdf_delivery_audit ? 'binding_sha256' OR r.pdf_delivery_audit->>'binding_sha256'=binding_digest;
        ELSIF p_lineage='{PREFIX}claim' THEN
            IF NOT r.pdf_delivery_audit ? 'binding_sha256' THEN
                UPDATE gmi.paired_followup_cases SET pdf_delivery_audit=pdf_delivery_audit||jsonb_build_object(
                    'binding_sha256',binding_digest,'claimed_at',stamp) WHERE owner_id=p_owner AND ordinal=99;
                allowed:=true;
            END IF;
        ELSIF r.pdf_delivery_audit->>'binding_sha256'=binding_digest THEN
            IF NOT r.pdf_delivery_audit ? 'finalized_at' THEN
                UPDATE gmi.paired_followup_cases SET pdf_delivery_audit=pdf_delivery_audit||jsonb_build_object(
                    'content_sha256',digest,'byte_length',nbytes,'finalized_at',stamp) WHERE owner_id=p_owner AND ordinal=99;
                allowed:=true;
            ELSE
                allowed:=r.pdf_delivery_audit->>'content_sha256'=digest AND (r.pdf_delivery_audit->>'byte_length')::integer=nbytes;
            END IF;
        END IF;
        RETURN jsonb_build_object('allowed',allowed,'deadline',{DEADLINE});
      END;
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
    if sql(
        "SELECT EXISTS(SELECT FROM gmi.paired_followup_cases WHERE redelivery_opened_at IS NOT NULL AND redelivery_stopped_at IS NULL)"
    ).scalar_one():
        raise ValueError("The prior redelivery is still open.")
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("ALTER TABLE gmi.paired_followup_cases ADD COLUMN pdf_delivery_audit jsonb")
    keys = ",".join(f"'{key}'" for key in AUDIT_KEYS)
    sql(f"""ALTER TABLE gmi.paired_followup_cases ADD CONSTRAINT paired_followup_pdf_delivery CHECK (
        pdf_delivery_audit IS NULL OR (ordinal=99 AND redelivery_stopped_at IS NOT NULL AND redelivery_web_at IS NOT NULL
        AND redelivery_pdf_at IS NULL AND jsonb_typeof(pdf_delivery_audit)='object'
        AND pdf_delivery_audit-ARRAY[{keys}]::text[]='{{}}'::jsonb AND octet_length(pdf_delivery_audit::text)<=768
        AND jsonb_typeof(pdf_delivery_audit->'opened_at')='string' AND isfinite((pdf_delivery_audit->>'opened_at')::timestamptz)
        AND (NOT pdf_delivery_audit ? 'stopped_at' OR (jsonb_typeof(pdf_delivery_audit->'stopped_at')='string' AND isfinite((pdf_delivery_audit->>'stopped_at')::timestamptz)))
        AND (pdf_delivery_audit->>'opened_at')::timestamptz>=redelivery_stopped_at
        AND (NOT pdf_delivery_audit ? 'stopped_at' OR (pdf_delivery_audit->>'stopped_at')::timestamptz>=
             coalesce((pdf_delivery_audit->>'finalized_at')::timestamptz,(pdf_delivery_audit->>'claimed_at')::timestamptz,(pdf_delivery_audit->>'opened_at')::timestamptz))
        AND ((NOT pdf_delivery_audit ?| ARRAY['claimed_at','binding_sha256']) OR
             (pdf_delivery_audit ?& ARRAY['claimed_at','binding_sha256']
              AND jsonb_typeof(pdf_delivery_audit->'claimed_at')='string' AND jsonb_typeof(pdf_delivery_audit->'binding_sha256')='string'
              AND pdf_delivery_audit->>'binding_sha256' ~ '^[0-9a-f]{{64}}$'
              AND (pdf_delivery_audit->>'claimed_at')::timestamptz>=(pdf_delivery_audit->>'opened_at')::timestamptz
              AND (pdf_delivery_audit->>'claimed_at')::timestamptz<(pdf_delivery_audit->>'opened_at')::timestamptz+interval '30 minutes'))
        AND ((NOT pdf_delivery_audit ?| ARRAY['finalized_at','content_sha256','byte_length']) OR
             (pdf_delivery_audit ?& ARRAY['claimed_at','finalized_at','content_sha256','byte_length']
              AND jsonb_typeof(pdf_delivery_audit->'finalized_at')='string' AND jsonb_typeof(pdf_delivery_audit->'content_sha256')='string'
              AND pdf_delivery_audit->>'content_sha256' ~ '^[0-9a-f]{{64}}$' AND jsonb_typeof(pdf_delivery_audit->'byte_length')='number'
              AND pdf_delivery_audit->>'byte_length' ~ '^[1-9][0-9]{{0,7}}$' AND (pdf_delivery_audit->>'byte_length')::integer<={MAX_BYTES}
              AND (pdf_delivery_audit->>'finalized_at')::timestamptz>=(pdf_delivery_audit->>'claimed_at')::timestamptz
              AND (pdf_delivery_audit->>'finalized_at')::timestamptz<(pdf_delivery_audit->>'opened_at')::timestamptz+interval '30 minutes'))) IS TRUE)""")
    sql(
        "GRANT UPDATE(pdf_delivery_audit) ON gmi.paired_followup_cases TO gmi_auth_function_owner"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
