"""SC104. One reading window for two arms of four already settled finals."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import (
    scoped_passage_finals as scope,
)
from game_market_intel.research_reports.quality_pair.scoped_reading_manifest import (
    SETTLED,
)
from game_market_intel.storage.postgresql import scoped_final_catalog as prior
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
from game_market_intel.storage.postgresql.valley_redelivery_upgrade import (
    OWNER_HASH,
    POLICY,
)

CONTRACT = "gml-security-v104-scoped-reading"
ORDINALS = "111,112,113,114"
FIXED = " OR ".join(
    f"""(r.ordinal={f.node.ordinal} AND r.operation_id='{f.node.operation}'::uuid
    AND r.request_hash='{SETTLED[f.node.ordinal][0]}' AND r.parsed_sha256='{SETTLED[f.node.ordinal][2]}'
    AND r.receipt#>>'{{observation,response_sha256}}'='{SETTLED[f.node.ordinal][1]}')"""
    for f in scope.FINALS
)
CLOSED = f"""r.stopped_at IS NOT NULL AND r.settled_at IS NOT NULL AND r.released_at IS NULL
    AND r.actual_units IS NOT NULL AND r.response_id IS NOT NULL AND r.verdict='usable' AND ({FIXED})"""
ACTIVE = """r.reading_claims ? 'opened' AND NOT (r.reading_claims ? 'stopped')
    AND clock_timestamp()>=(r.reading_claims->>'opened')::timestamptz
    AND clock_timestamp()<(r.reading_claims->>'opened')::timestamptz+interval '3 hours'"""
ORIGINAL = f"""((r.ordinal=114 AND EXISTS ({original(scope.FINALS[-1].sample)}))
          OR (r.ordinal<>114 AND EXISTS ({original(scope.FINALS[0].sample)})))"""


def control_definition(source: str) -> str:
    branch = f"""IF p_action IN ('open_scoped_reading','stop_scoped_reading','read_scoped_reading') THEN
      IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{OWNER_HASH}'
         OR (p_action='open_scoped_reading' AND p_root IS DISTINCT FROM '{scope.ROOT}')
         OR (p_action<>'open_scoped_reading' AND p_root IS NOT NULL)
      THEN RAISE EXCEPTION 'Invalid comparison control'; END IF;
      IF p_action<>'read_scoped_reading' THEN
        PERFORM gmi.password_policy_lock();
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
        PERFORM 1 FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND ordinal IN ({ORDINALS}) ORDER BY ordinal FOR UPDATE;
        stamp:=clock_timestamp();
        IF p_action='open_scoped_reading' THEN
          IF gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {POLICY}
             OR (SELECT count(*) FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({ORDINALS}))<>4
          THEN RAISE EXCEPTION 'Comparison evidence unavailable'; END IF;
          previous_owner_setting:=current_setting('app.current_user_id',true);
          PERFORM set_config('app.current_user_id',p_owner::text,true);
          FOR r IN SELECT * FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({ORDINALS}) LOOP
            IF r.reading_claims IS NOT NULL OR ({CLOSED}) IS DISTINCT FROM true OR NOT {ORIGINAL}
            THEN RAISE EXCEPTION 'Closed review or original differs'; END IF;
          END LOOP;
          PERFORM set_config('app.current_user_id',coalesce(previous_owner_setting,''),true);
          UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_build_object('opened',stamp)
            WHERE owner_id=p_owner AND ordinal IN ({ORDINALS});
        ELSE
          UPDATE gmi.paired_followup_cases SET reading_claims=reading_claims||jsonb_build_object('stopped',stamp)
            WHERE owner_id=p_owner AND ordinal IN ({ORDINALS}) AND reading_claims ? 'opened' AND NOT reading_claims ? 'stopped';
        END IF;
      END IF;
      RETURN (SELECT coalesce(jsonb_object_agg(x.ordinal::text,x.reading_claims),'{{}}'::jsonb)
        FROM gmi.paired_followup_cases x WHERE x.owner_id=p_owner AND x.ordinal IN ({ORDINALS}));
    END IF;"""
    return replace_once(source, "\nBEGIN\n", "\nBEGIN\n    " + branch + "\n")


def claim_definition(source: str) -> str:
    source = replace_once(
        source,
        "r.ordinal IN (78,82,83,84,99) AND r.settled_at",
        f"(r.ordinal IN (78,82,83,84,99) OR (r.ordinal IN ({ORDINALS}) AND ({ACTIVE}))) AND r.settled_at",
    )
    branch = f"""IF starts_with(p_lineage,'pair_read/') THEN
      DECLARE
        fields text[]:=string_to_array(p_lineage,'/'); entry text; details jsonb; binding text;
        session_id uuid:=nullif(current_setting('app.password_session_id',true),'')::uuid;
      BEGIN
        IF cardinality(fields) NOT IN (3,5) OR fields[2] NOT IN ('check','web','pdf','finish')
           OR fields[3] NOT IN ('baseline','candidate') OR (fields[2]='finish')<>(cardinality(fields)=5)
           OR (fields[2]='finish' AND (fields[4] !~ '^[a-f0-9]{{64}}$' OR fields[5] !~ '^[1-9][0-9]{{0,7}}$' OR fields[5]::integer>16777216))
           OR (fields[2]='check' AND (p_hash IS NOT NULL OR p_confirmation IS NOT NULL))
           OR (fields[2]<>'check' AND (p_confirmation IS NULL OR p_hash IS NULL OR p_hash !~ '^[a-f0-9]{{64}}$'))
           OR p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{OWNER_HASH}'
           OR nullif(current_setting('app.current_user_id',true),'')::uuid IS DISTINCT FROM p_owner OR session_id IS NULL
        THEN RAISE EXCEPTION 'Invalid comparison request'; END IF;
        IF fields[2]='check' THEN
          IF gmi.password_saved_read_guard(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Invalid session'; END IF;
          SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND operation_id=p_op AND ordinal IN ({ORDINALS});
        ELSE
          IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN RAISE EXCEPTION 'Invalid session'; END IF;
          SELECT * INTO STRICT r FROM gmi.paired_followup_cases WHERE owner_id=p_owner AND operation_id=p_op AND ordinal IN ({ORDINALS}) FOR UPDATE;
        END IF;
        IF ({ACTIVE}) IS DISTINCT FROM true OR ({CLOSED}) IS DISTINCT FROM true OR NOT {ORIGINAL}
           OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT {POLICY}
        THEN RAISE EXCEPTION USING ERRCODE='GMV01', MESSAGE='Comparison unavailable'; END IF;
        IF fields[2]<>'check' THEN
          entry:=fields[3]||'_'||CASE WHEN fields[2]='web' THEN 'web' ELSE 'pdf' END;
          details:=r.reading_claims->entry;
          binding:=encode(sha256(convert_to(session_id::text||'/'||p_confirmation::text,'UTF8')),'hex');
          IF fields[2]<>'web' AND r.reading_claims->(fields[3]||'_web')->>'edition' IS DISTINCT FROM p_hash
          THEN RAISE EXCEPTION 'Web edition must match PDF'; END IF;
          IF details IS NULL THEN
            IF fields[2]='finish' THEN RAISE EXCEPTION 'Missing delivery claim'; END IF;
            details:=jsonb_build_object('edition',p_hash,'binding',binding,'claimed',clock_timestamp());
          ELSIF details->>'binding' IS DISTINCT FROM binding OR details->>'edition' IS DISTINCT FROM p_hash THEN
            RAISE EXCEPTION 'Edition already claimed';
          END IF;
          IF fields[2]='finish' THEN
            IF details ? 'file' AND (details->>'file'<>fields[4] OR details->>'bytes'<>fields[5]) THEN RAISE EXCEPTION 'Different PDF receipt'; END IF;
            IF NOT details ? 'file' THEN details:=details||jsonb_build_object('file',fields[4],'bytes',fields[5]::integer,'delivered',clock_timestamp()); END IF;
          END IF;
          IF details IS DISTINCT FROM r.reading_claims->entry THEN
            UPDATE gmi.paired_followup_cases SET reading_claims=jsonb_set(reading_claims,ARRAY[entry],details) WHERE ordinal=r.ordinal AND owner_id=p_owner;
          END IF;
        END IF;
        RETURN jsonb_build_object('allowed',true,'deadline',(r.reading_claims->>'opened')::timestamptz+interval '3 hours');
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
    definitions = [
        control_definition(body(connection, CONTROL)),
        claim_definition(body(connection, CLAIM)),
        *(
            replace_once(body(connection, sig), prior.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    name = "paired_followup_reading_claims"
    old = sql(
        f"SELECT pg_get_expr(conbin,conrelid) FROM pg_constraint WHERE conrelid='gmi.paired_followup_cases'::regclass AND conname='{name}'"
    ).scalar_one()
    slots = [
        f"{arm}_{kind}" for arm in ("baseline", "candidate") for kind in ("web", "pdf")
    ]
    keys = ",".join(f"'{k}'" for k in ("opened", "stopped", *slots))
    shape = " AND ".join(
        f"(NOT reading_claims ? '{k}' OR (jsonb_typeof(reading_claims->'{k}')='object' AND "
        f"(reading_claims->'{k}') ?& ARRAY['edition','binding','claimed'] AND "
        f"(reading_claims->'{k}')-ARRAY['edition','binding','claimed'{extra}]::text[]='{{}}'::jsonb AND "
        f"reading_claims#>>'{{{k},edition}}' ~ '^[0-9a-f]{{64}}$' AND reading_claims#>>'{{{k},binding}}' ~ '^[0-9a-f]{{64}}$'))"
        for k in slots
        for extra in [",'file','bytes','delivered'" if k.endswith("_pdf") else ""]
    )
    sql(f"""ALTER TABLE gmi.paired_followup_cases DROP CONSTRAINT {name}, ADD CONSTRAINT {name} CHECK (
        ({old}) OR (ordinal IN ({ORDINALS}) AND stopped_at IS NOT NULL AND settled_at IS NOT NULL AND verdict='usable'
        AND jsonb_typeof(reading_claims)='object' AND reading_claims ? 'opened' AND octet_length(reading_claims::text)<=4096
        AND reading_claims-ARRAY[{keys}]::text[]='{{}}'::jsonb AND {shape}) IS TRUE)""")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
