"""SC73. A single fixed manifest and an operator-controlled execution window."""

import json

from game_market_intel.research_reports.quality_review_manifest import (
    CASES,
    OWNER_SHA256,
    POLICY_SHA256,
)

CONTRACT = "gml-security-v73-quality-study"
CONTROL = "quality_study_control(uuid,text)"
CLAIM = "quality_study_claim(uuid,uuid,text,uuid)"
RECEIPT = "quality_study_receipt(uuid,uuid,jsonb,jsonb)"

_MANIFEST = json.dumps(
    [[str(c.operation), c.request_sha256, c.purpose, c.edition_sha256] for c in CASES],
    separators=(",", ":"),
)

# ruff: noqa: E501
TABLE = """
CREATE TABLE gmi.quality_study_cases (
    ordinal smallint PRIMARY KEY CHECK(ordinal BETWEEN 1 AND 17),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    operation_id uuid NOT NULL UNIQUE,
    request_hash text NOT NULL UNIQUE CHECK(request_hash ~ '^[0-9a-f]{64}$'),
    purpose text NOT NULL CHECK(purpose IN ('final_review','content_review')),
    edition_hash text NOT NULL CHECK(edition_hash ~ '^[0-9a-f]{64}$'),
    opened_at timestamptz NOT NULL CHECK(isfinite(opened_at)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>opened_at AND deadline<=opened_at+interval '3 hours'),
    stopped_at timestamptz, reserved_at timestamptz, account_day date, reserved_session uuid,
    confirmation uuid, invoked_at timestamptz, released_at timestamptz,
    response_id text UNIQUE CHECK(response_id ~ '^resp_[A-Za-z0-9_-]{1,160}$'),
    receipt jsonb CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    actual_units bigint CHECK(actual_units BETWEEN 0 AND 236644000), settled_at timestamptz,
    CHECK ((reserved_at IS NULL)=(account_day IS NULL) AND (reserved_at IS NULL)=(reserved_session IS NULL)
        AND (reserved_at IS NULL)=(confirmation IS NULL)),
    CHECK (invoked_at IS NULL OR reserved_at IS NOT NULL),
    CHECK (released_at IS NULL OR (reserved_at IS NOT NULL AND invoked_at IS NULL)),
    CHECK (response_id IS NULL OR invoked_at IS NOT NULL),
    CHECK ((actual_units IS NULL)=(settled_at IS NULL) AND (actual_units IS NULL)=(receipt IS NULL)),
    CHECK (actual_units IS NULL OR response_id IS NOT NULL)
);
ALTER TABLE gmi.quality_study_cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.quality_study_cases FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.quality_study_cases FROM PUBLIC;
GRANT SELECT,INSERT ON gmi.quality_study_cases TO gmi_auth_function_owner;
GRANT UPDATE(stopped_at,reserved_at,account_day,reserved_session,confirmation,invoked_at,released_at,response_id,receipt,actual_units,settled_at)
    ON gmi.quality_study_cases TO gmi_auth_function_owner;
CREATE POLICY quality_study_internal ON gmi.quality_study_cases TO gmi_auth_function_owner USING(true) WITH CHECK(true);
"""

# Both transitions consume the same holds in the same order. An unsent release
# is explicitly identified by released_at with actual_units left NULL.
CONSUME_HOLD = """
    UPDATE gmi.research_cost_control SET held_units=held_units-due,active_count=active_count-1,spent_units=spent_units+amount
        WHERE singleton=1 AND held_units>=due AND active_count>0;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing shared study reservation'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units-due,active_count=active_count-1,spent_units=spent_units+amount
        WHERE owner_user_id=p_owner AND held_units>=due AND active_count>0;
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing account study reservation'; END IF;
    UPDATE gmi.daily_product_days SET usage=jsonb_set(jsonb_set(usage,'{held_units}',to_jsonb((usage->>'held_units')::bigint-due)),
        '{spent_units}',to_jsonb((usage->>'spent_units')::bigint+amount))
        WHERE owner_user_id=p_owner AND day=r.account_day AND (usage->>'held_units')::bigint>=due
        AND jsonb_typeof(usage->'spent_units')='number';
    IF NOT FOUND THEN RAISE EXCEPTION 'Missing daily study reservation'; END IF;
"""

ACTIVE_POLICY = f"""
    EXISTS(SELECT 1 FROM gmi.uniform_research_control c JOIN gmi.uniform_research_policies p USING(revision)
        WHERE c.enabled AND p.revision=38 AND p.sha256='{POLICY_SHA256}' AND p.sha256=encode(sha256(p.content),'hex')
        AND p.policy->>'audience'='all_admitted' AND (p.policy->>'expires_at' IS NULL
        OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
"""

CONTROL_SQL = f"""
CREATE FUNCTION gmi.quality_study_control(p_owner uuid,p_action text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $f$
DECLARE stamp timestamptz; r gmi.quality_study_cases%ROWTYPE; amount bigint:=0; due constant bigint:=236644000;
BEGIN
    IF p_owner IS NULL OR encode(sha256(convert_to(p_owner::text,'UTF8')),'hex')<>'{OWNER_SHA256}'
        OR p_action IS NULL OR p_action NOT IN ('open','stop','read')
    THEN RAISE EXCEPTION 'Invalid quality study scope'; END IF;
    IF p_action<>'read' THEN
        PERFORM gmi.password_policy_lock();
        PERFORM pg_advisory_xact_lock(18413,14);
        PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        PERFORM 1 FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    END IF;
    IF p_action='open' AND NOT EXISTS(SELECT 1 FROM gmi.quality_study_cases) THEN
        IF gmi.designated_test_account(p_owner) IS DISTINCT FROM true OR NOT ({ACTIVE_POLICY})
        THEN RAISE EXCEPTION 'Quality study owner or policy unavailable'; END IF;
        stamp:=clock_timestamp();
        INSERT INTO gmi.quality_study_cases(ordinal,owner_id,operation_id,request_hash,purpose,edition_hash,opened_at,deadline)
            SELECT i,p_owner,(v->>0)::uuid,v->>1,v->>2,v->>3,stamp,stamp+interval '3 hours'
            FROM jsonb_array_elements('{_MANIFEST}'::jsonb) WITH ORDINALITY AS x(v,i);
    ELSIF p_action='stop' THEN
        UPDATE gmi.quality_study_cases SET stopped_at=clock_timestamp() WHERE owner_id=p_owner AND stopped_at IS NULL;
        FOR r IN SELECT * FROM gmi.quality_study_cases WHERE owner_id=p_owner AND reserved_at IS NOT NULL
                AND invoked_at IS NULL AND released_at IS NULL FOR UPDATE LOOP
            {CONSUME_HOLD}
            UPDATE gmi.quality_study_cases SET released_at=clock_timestamp() WHERE ordinal=r.ordinal;
        END LOOP;
    END IF;
    RETURN jsonb_build_object(
        'cases',coalesce((SELECT jsonb_agg(jsonb_build_object('ordinal',ordinal,'operation',operation_id,'request_sha256',request_hash,
            'purpose',purpose,'opened_at',opened_at,'deadline',deadline,'stopped_at',stopped_at,'reserved_at',reserved_at,
            'account_day',account_day,'invoked_at',invoked_at,'released_at',released_at,'response_id',response_id,
            'receipt',receipt,'actual_units',actual_units,'settled_at',settled_at,
            'confirmation',CASE WHEN p_action='read' AND invoked_at IS NULL AND stopped_at IS NULL AND deadline>clock_timestamp()
                THEN confirmation END) ORDER BY ordinal) FROM gmi.quality_study_cases WHERE owner_id=p_owner),'[]'::jsonb),
        'account',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_owners WHERE owner_user_id=p_owner),
        'shared',(SELECT jsonb_build_array(held_units,spent_units,assessed_units,active_count) FROM gmi.research_cost_control WHERE singleton=1),
        'days',(SELECT coalesce(jsonb_object_agg(day::text,usage-'owner_user_id'),'{{}}'::jsonb)
            FROM gmi.daily_product_days WHERE owner_user_id=p_owner AND (day=(now() AT TIME ZONE 'UTC')::date
            OR day IN (SELECT account_day FROM gmi.quality_study_cases WHERE owner_id=p_owner AND account_day IS NOT NULL))));
END;
$f$;
"""
