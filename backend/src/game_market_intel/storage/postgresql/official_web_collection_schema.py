"""Atomic private web-call journal, pending full product admission integration.

No migration/route imports this candidate. The owned caller must atomically admit
the current plan, lease, rights, supplier allowance and money before registration
and recheck execution/scheduling before new work. This module alone is not that
authority. Provider I/O must occur after commit, outside every transaction.
"""
# ruff: noqa: E501

from game_market_intel.storage.postgresql.official_web_collection_values import (
    VALIDATE,
    VALIDATE_SIGNATURE,
)

TABLES = ("official_web_collection_records", "official_web_collection_events")
READ_SIGNATURE = "read_official_web_collection_internal(uuid,uuid,text)"
REGISTER_SIGNATURE = "register_official_web_collection_internal(uuid,bytea)"
COMMAND_SIGNATURE = (
    "official_web_collection_command_internal(uuid,uuid,text,integer,text,bytea)"
)
FUNCTION_SIGNATURES = (
    VALIDATE_SIGNATURE,
    READ_SIGNATURE,
    REGISTER_SIGNATURE,
    COMMAND_SIGNATURE,
)
# 32 KiB exact binding + three retained 4,000-character pages and bounded
# metadata. This is a journal bound, not a change to HTTP or retained-text limits.
MAX_RECORD_BYTES = 262144

DDL = """
CREATE TABLE gmi.official_web_collection_records (
    operation_id uuid PRIMARY KEY,
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    binding_sha256 text NOT NULL CHECK(binding_sha256 ~ '^[0-9a-f]{64}$'),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 6),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 262144),
    record jsonb NOT NULL CHECK(record=convert_from(content,'UTF8')::jsonb),
    UNIQUE(owner_user_id,operation_id),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    CHECK(record#>>'{binding,owner_user_id}' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(record#>>'{binding,attempt_id}' IS NOT DISTINCT FROM attempt_id::text),
    CHECK(record#>>'{binding,operation_id}' IS NOT DISTINCT FROM operation_id::text),
    CHECK(record->>'revision' IS NOT DISTINCT FROM revision::text),
    CHECK(binding_sha256=encode(sha256(gmi.news_binding_canonical(record->'binding',0)),'hex'))
);
CREATE TABLE gmi.official_web_collection_events (
    owner_user_id uuid NOT NULL,
    operation_id uuid NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 6),
    action text NOT NULL CHECK(action IN('register','dispatch','observe','project','fail','release','money','credits')),
    previous_sha256 text CHECK(previous_sha256 ~ '^[0-9a-f]{64}$'),
    record_sha256 text NOT NULL CHECK(record_sha256 ~ '^[0-9a-f]{64}$'),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    PRIMARY KEY(owner_user_id,operation_id,revision),
    FOREIGN KEY(owner_user_id,operation_id) REFERENCES gmi.official_web_collection_records(owner_user_id,operation_id),
    CHECK((revision=1)=(previous_sha256 IS NULL))
);
"""

READ = """
CREATE FUNCTION gmi.read_official_web_collection_internal(p_owner uuid,p_operation uuid,p_binding text)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_read$
DECLARE value bytea;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Web journal owner unavailable.'; END IF;
    SELECT content INTO value FROM gmi.official_web_collection_records
      WHERE operation_id=p_operation AND owner_user_id=p_owner AND binding_sha256=p_binding;
    IF value IS NULL THEN RAISE EXCEPTION 'Web journal unavailable.'; END IF;
    RETURN value;
END;
$web_read$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_official_web_collection_internal(p_owner uuid,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_register$
DECLARE v jsonb; b jsonb; h text; operation uuid;
    item gmi.official_web_collection_records%ROWTYPE; inserted boolean; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web registration unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.validate_official_web_journal_internal(v);
    IF p_content<>gmi.news_binding_canonical(v,0)
       OR b->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR v->>'state' IS DISTINCT FROM 'reserved' OR v->>'revision' IS DISTINCT FROM '1'
       OR v->>'updated_at' IS DISTINCT FROM b->>'created_at'
    THEN RAISE EXCEPTION 'Web registration differs from its binding.'; END IF;
    h:=encode(sha256(gmi.news_binding_canonical(b,0)),'hex'); operation:=(b->>'operation_id')::uuid;
    SELECT * INTO item FROM gmi.official_web_collection_records WHERE operation_id=operation;
    IF FOUND THEN
        IF item.owner_user_id<>p_owner OR item.binding_sha256<>h OR item.record->'binding'<>b
        THEN RAISE EXCEPTION 'Web operation binding conflict.'; END IF;
        RETURN item.content;
    END IF;
    stamp:=clock_timestamp();
    IF stamp<(b->>'created_at')::timestamptz OR stamp>=(b->>'deadline_at')::timestamptz
    THEN RAISE EXCEPTION 'Web registration deadline elapsed.'; END IF;
    INSERT INTO gmi.official_web_collection_records
      VALUES(operation,p_owner,(b->>'attempt_id')::uuid,h,1,p_content,v)
      ON CONFLICT(operation_id) DO NOTHING;
    inserted:=FOUND;
    SELECT * INTO item FROM gmi.official_web_collection_records WHERE operation_id=operation FOR UPDATE;
    IF item.owner_user_id<>p_owner OR item.binding_sha256<>h OR item.record->'binding'<>b
    THEN RAISE EXCEPTION 'Web operation binding conflict.'; END IF;
    IF inserted THEN
        INSERT INTO gmi.official_web_collection_events VALUES(p_owner,operation,1,'register',NULL,
            encode(sha256(p_content),'hex'),v-ARRAY['binding','snapshot']);
    END IF;
    RETURN item.content;
END;
$web_register$;
"""

COMMAND = """
CREATE FUNCTION gmi.official_web_collection_command_internal(
    p_owner uuid,p_operation uuid,p_binding text,p_revision integer,p_action text,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_command$
DECLARE item gmi.official_web_collection_records%ROWTYPE; v jsonb; old jsonb;
    fields text[]; valid boolean:=false; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation')<>'read committed'
       OR p_revision IS NULL OR p_revision NOT BETWEEN 1 AND 5
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
       OR p_action IS NULL OR p_action NOT IN('dispatch','observe','project','fail','release','money','credits')
    THEN RAISE EXCEPTION 'Web command unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb;
    PERFORM gmi.validate_official_web_journal_internal(v);
    IF p_content<>gmi.news_binding_canonical(v,0)
    THEN RAISE EXCEPTION 'Web canonical content differs.'; END IF;
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web journal unavailable.'; END IF;
    -- Dispatch replay must never return permission to send HTTP a second time.
    IF p_action<>'dispatch' AND item.revision=p_revision+1 AND item.content=p_content
       AND EXISTS(SELECT 1 FROM gmi.official_web_collection_events
          WHERE owner_user_id=p_owner AND operation_id=p_operation AND revision=item.revision AND action=p_action)
    THEN RETURN item.content; END IF;
    old:=item.record;
    IF item.revision<>p_revision OR v->>'revision' IS DISTINCT FROM (p_revision+1)::text
       OR (v->>'updated_at')::timestamptz<(old->>'updated_at')::timestamptz
    THEN RAISE EXCEPTION 'Web journal revision conflict.'; END IF;
    fields:=ARRAY['revision','updated_at'];
    CASE p_action
      WHEN 'dispatch' THEN
        fields:=fields||ARRAY['state','dispatched_at'];
        valid:=old->>'state'='reserved' AND v->>'state'='dispatched'
            AND v->>'dispatched_at'=v->>'updated_at';
      WHEN 'observe' THEN
        fields:=fields||ARRAY['state','observation'];
        valid:=old->>'state'='dispatched' AND v->>'state'='returned';
      WHEN 'project' THEN
        fields:=fields||ARRAY['state','snapshot','completed_at'];
        valid:=old->>'state'='returned' AND v->>'state'='finished' AND v->>'snapshot' IS NOT NULL
            AND v->>'completed_at'=v->>'updated_at';
      WHEN 'fail' THEN
        fields:=fields||ARRAY['state','failure','completed_at'];
        valid:=old->>'state' IN('dispatched','returned') AND v->>'state'='finished' AND v->>'failure' IS NOT NULL
            AND v->>'completed_at'=v->>'updated_at';
      WHEN 'release' THEN
        fields:=fields||ARRAY['state','release_reason','completed_at'];
        valid:=old->>'state'='reserved' AND v->>'state'='released'
            AND v->>'completed_at'=v->>'updated_at';
      WHEN 'money' THEN
        fields:=fields||ARRAY['money'];
        valid:=old->>'state' NOT IN('reserved','released') AND old->>'money' IS NULL AND v->>'money' IS NOT NULL;
      WHEN 'credits' THEN
        fields:=fields||ARRAY['credits'];
        valid:=old->>'state' NOT IN('reserved','released') AND old->>'credits' IS NULL AND v->>'credits' IS NOT NULL;
    END CASE;
    IF valid IS DISTINCT FROM true OR v-fields IS DISTINCT FROM old-fields
    THEN RAISE EXCEPTION 'Web transition changed unrelated or immutable data.'; END IF;
    stamp:=clock_timestamp();
    IF (v->>'updated_at')::timestamptz>stamp
       OR (p_action IN('dispatch','project') AND stamp>=(v#>>'{binding,deadline_at}')::timestamptz)
    THEN RAISE EXCEPTION 'Web command deadline elapsed.'; END IF;
    UPDATE gmi.official_web_collection_records SET revision=p_revision+1,content=p_content,record=v
      WHERE operation_id=p_operation;
    INSERT INTO gmi.official_web_collection_events VALUES(p_owner,p_operation,p_revision+1,p_action,
        encode(sha256(item.content),'hex'),encode(sha256(p_content),'hex'),v-ARRAY['binding','snapshot']);
    RETURN p_content;
END;
$web_command$;
"""

FUNCTIONS = (VALIDATE, READ, REGISTER, COMMAND)


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY web_journal_internal ON gmi.{name} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT UPDATE(revision,content,record) "
        "ON gmi.official_web_collection_records TO gmi_auth_function_owner"
    )
    statements.extend(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
    return tuple(statements)
