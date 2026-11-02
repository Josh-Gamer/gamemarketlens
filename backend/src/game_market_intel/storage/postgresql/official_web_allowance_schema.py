"""Private shared supplier-credit admission; inactive until catalog adoption.

The evidenced supplier quota window is distinct from the continuing product
policy. Configuration appends audit; every revision counts existing account-wide
usage and unresolved holds. Money, execution rights and source turns still have
their own guards. No tariff, grants, migration or production default is added.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Fixed SQL only. Integer/decimal limits are representation bounds, not tariffs.
# ruff: noqa: E501
CONFIGURE_SIGNATURE = "configure_official_web_allowance_internal(uuid,integer,bytea)"
REQUIRE_SIGNATURE = "require_official_web_allowance_internal(uuid,jsonb,boolean)"
IMMUTABLE_SIGNATURE = "immutable_official_web_allowance_internal()"

DDL = """
CREATE TABLE gmi.official_web_allowance_policies (
    account_sha256 text NOT NULL CHECK(account_sha256 ~ '^[0-9a-f]{64}$'),
    revision integer NOT NULL CHECK(revision>0),
    actor_user_id uuid NOT NULL,
    policy_sha256 text NOT NULL UNIQUE CHECK(policy_sha256 ~ '^[0-9a-f]{64}$'),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 4096),
    policy jsonb NOT NULL CHECK(policy=convert_from(content,'UTF8')::jsonb),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(account_sha256,revision),
    CHECK(policy->>'account_sha256' IS NOT DISTINCT FROM account_sha256),
    CHECK(policy->>'revision' IS NOT DISTINCT FROM revision::text),
    CHECK(policy_sha256=encode(sha256(content),'hex'))
);
"""

CONFIGURE = """
CREATE FUNCTION gmi.configure_official_web_allowance_internal(p_actor uuid,p_expected integer,p_content bytea)
RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_allowance_configure$
DECLARE v jsonb; previous gmi.official_web_allowance_policies%ROWTYPE;
    account text; hash text; revision integer; starts timestamptz; ends timestamptz; verified timestamptz;
BEGIN
    IF p_actor IS NULL OR p_actor='00000000-0000-0000-0000-000000000000'
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.operator_user_id',true),'')::uuid
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
       OR p_expected IS NULL OR p_expected<0 OR p_content IS NULL
       OR octet_length(p_content) NOT BETWEEN 1 AND 4096
    THEN RAISE EXCEPTION 'Web allowance configuration authority unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb;
    IF p_content IS DISTINCT FROM gmi.news_binding_canonical(v,0)
       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(v) key)
          IS DISTINCT FROM ARRAY['account_sha256','allocated_credits','authority_sha256','enabled','period_ends_at','period_starts_at','request_limit','revision','verified_at','version']
       OR v->>'version' IS DISTINCT FROM 'official-web-allowance-v1'
       OR COALESCE(v->>'account_sha256','') !~ '^[0-9a-f]{64}$'
       OR COALESCE(v->>'authority_sha256','') !~ '^[0-9a-f]{64}$'
       OR jsonb_typeof(v->'enabled') IS DISTINCT FROM 'boolean'
       OR jsonb_typeof(v->'revision') IS DISTINCT FROM 'number'
       OR COALESCE(v->>'revision','') !~ '^[0-9]+$'
       OR (v->>'revision')::bigint NOT BETWEEN 1 AND 2147483647
       OR jsonb_typeof(v->'request_limit') IS DISTINCT FROM 'number'
       OR COALESCE(v->>'request_limit','') !~ '^[0-9]+$'
       OR (v->>'request_limit')::bigint NOT BETWEEN 1 AND 1000000000
       OR jsonb_typeof(v->'allocated_credits') IS DISTINCT FROM 'string'
       OR COALESCE(v->>'allocated_credits','') !~ '^[0-9]+([.][0-9]{1,6})?$'
       OR (v->>'allocated_credits')::numeric NOT BETWEEN 0 AND 1000000000
    THEN RAISE EXCEPTION 'Web allowance policy shape differs.'; END IF;
    starts:=(v->>'period_starts_at')::timestamptz;
    ends:=(v->>'period_ends_at')::timestamptz;
    verified:=(v->>'verified_at')::timestamptz;
    IF starts IS NULL OR ends IS NULL OR verified IS NULL OR NOT isfinite(starts)
       OR NOT isfinite(ends) OR NOT isfinite(verified)
       OR NOT (starts<=verified AND verified<=clock_timestamp() AND clock_timestamp()<ends)
    THEN RAISE EXCEPTION 'Web allowance supplier period unavailable.'; END IF;
    -- Same pre-journal order as reservation/settlement. No network work occurs here.
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web allowance control unavailable.'; END IF;
    account:=v->>'account_sha256'; revision:=(v->>'revision')::integer;
    hash:=encode(sha256(p_content),'hex');
    SELECT a.* INTO previous FROM gmi.official_web_allowance_policies a
      WHERE a.account_sha256=account ORDER BY a.revision DESC LIMIT 1;
    IF FOUND THEN
        IF previous.revision=revision AND previous.content=p_content AND previous.actor_user_id=p_actor
        THEN RETURN previous.policy_sha256; END IF;
        IF previous.revision<>p_expected
           OR NOT ((starts=(previous.policy->>'period_starts_at')::timestamptz
                     AND ends=(previous.policy->>'period_ends_at')::timestamptz)
                OR starts>=(previous.policy->>'period_ends_at')::timestamptz)
           OR verified<(previous.policy->>'verified_at')::timestamptz
        THEN RAISE EXCEPTION 'Web allowance revision or supplier period conflicts.'; END IF;
    ELSIF p_expected<>0 THEN
        RAISE EXCEPTION 'Web allowance predecessor unavailable.';
    END IF;
    IF revision<>p_expected+1 THEN RAISE EXCEPTION 'Web allowance revision differs.'; END IF;
    INSERT INTO gmi.official_web_allowance_policies
      (account_sha256,revision,actor_user_id,policy_sha256,content,policy)
      VALUES(account,revision,p_actor,hash,p_content,v);
    RETURN hash;
END;
$web_allowance_configure$;
"""

REQUIRE = """
CREATE FUNCTION gmi.require_official_web_allowance_internal(p_owner uuid,p_binding jsonb,p_dispatch boolean)
RETURNS void LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_allowance_require$
DECLARE policy jsonb; hash text; quote jsonb; operation uuid; own jsonb;
    starts timestamptz; ends timestamptz; stamp timestamptz;
    requests bigint; spent numeric; held numeric; overage boolean;
BEGIN
    PERFORM gmi.lock_official_web_money_internal(p_owner);
    quote:=p_binding->'supplier_quote'; operation:=(p_binding->>'operation_id')::uuid;
    IF p_dispatch IS NULL OR operation IS NULL
       OR p_binding->>'owner_user_id' IS DISTINCT FROM p_owner::text
    THEN RAISE EXCEPTION 'Web allowance request owner unavailable.'; END IF;
    SELECT a.policy,a.policy_sha256 INTO policy,hash FROM gmi.official_web_allowance_policies a
      WHERE a.account_sha256=quote->>'account_sha256' ORDER BY a.revision DESC LIMIT 1;
    stamp:=clock_timestamp();
    IF NOT FOUND OR policy->>'enabled' IS DISTINCT FROM 'true'
       OR quote->>'allowance_sha256' IS DISTINCT FROM hash
       OR quote->>'maximum_requests' IS DISTINCT FROM '1'
       OR quote->>'maximum_credits' IS DISTINCT FROM '1'
       OR NOT ((policy->>'period_starts_at')::timestamptz<=stamp
            AND stamp<(policy->>'period_ends_at')::timestamptz)
    THEN RAISE EXCEPTION 'Web supplier allowance unavailable.'; END IF;
    starts:=(policy->>'period_starts_at')::timestamptz;
    ends:=(policy->>'period_ends_at')::timestamptz;
    SELECT record INTO own FROM gmi.official_web_collection_records WHERE operation_id=operation;
    IF (p_dispatch AND (own IS NULL OR own->>'state' IS DISTINCT FROM 'reserved'
            OR own->'binding' IS DISTINCT FROM p_binding))
       OR (NOT p_dispatch AND own IS NOT NULL)
    THEN RAISE EXCEPTION 'Web allowance dispatch state differs.'; END IF;
    SELECT count(*) FILTER(WHERE r.record->>'credits' IS NULL
                 OR ((r.record->>'dispatched_at')::timestamptz>=starts
                   AND (r.record->>'dispatched_at')::timestamptz<ends)),
        COALESCE(sum((r.record#>>'{credits,charged_credits}')::numeric)
          FILTER(WHERE (r.record->>'dispatched_at')::timestamptz>=starts
            AND (r.record->>'dispatched_at')::timestamptz<ends),0),
        COALESCE(sum((r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric)
          FILTER(WHERE r.record->>'credits' IS NULL),0),
        COALESCE(bool_or((r.record#>>'{credits,charged_credits}')::numeric
          >(r.record#>>'{binding,supplier_quote,maximum_credits}')::numeric),false)
      INTO requests,spent,held,overage
      FROM gmi.official_web_collection_records r
      WHERE r.record#>>'{binding,supplier_quote,account_sha256}'=quote->>'account_sha256'
        AND r.record->>'state'<>'released' AND r.operation_id<>operation;
    IF overage OR requests+1>(policy->>'request_limit')::bigint
       OR spent+held+1>(policy->>'allocated_credits')::numeric
    THEN RAISE EXCEPTION 'Web supplier allocation exhausted or needs review.'; END IF;
END;
$web_allowance_require$;
"""

IMMUTABLE = """
CREATE FUNCTION gmi.immutable_official_web_allowance_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_allowance_immutable$
BEGIN
    RAISE EXCEPTION 'Web allowance audit is append-only.';
END;
$web_allowance_immutable$;
"""

TRIGGER = """
CREATE TRIGGER official_web_allowance_immutable BEFORE UPDATE OR DELETE
ON gmi.official_web_allowance_policies FOR EACH ROW
EXECUTE FUNCTION gmi.immutable_official_web_allowance_internal();
"""

FUNCTIONS = (
    (CONFIGURE_SIGNATURE, CONFIGURE),
    (REQUIRE_SIGNATURE, REQUIRE),
    (IMMUTABLE_SIGNATURE, IMMUTABLE),
)


def register(previous: str) -> str:
    return replace_once(
        previous,
        "    INSERT INTO gmi.official_web_collection_records\n",
        "    PERFORM gmi.require_official_web_allowance_internal(p_owner,b,false);\n"
        "    INSERT INTO gmi.official_web_collection_records\n",
    )


def command(previous: str, *, budget_assessment: bool = False) -> str:
    extra = ",'assessment'" if budget_assessment else ""
    value = replace_once(
        previous,
        f"    IF p_action IN('release','money'{extra}) THEN",
        f"    IF p_action IN('release','money','dispatch','credits'{extra}) THEN",
    )
    return replace_once(
        value,
        "    UPDATE gmi.official_web_collection_records SET revision=p_revision+1,content=p_content,record=v",
        "    IF p_action='dispatch' THEN\n"
        "        PERFORM gmi.require_official_web_allowance_internal(p_owner,v->'binding',true);\n"
        "    END IF;\n"
        "    UPDATE gmi.official_web_collection_records SET revision=p_revision+1,content=p_content,record=v",
    )


def security_statements() -> tuple[str, ...]:
    return (
        "ALTER TABLE gmi.official_web_allowance_policies ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.official_web_allowance_policies FORCE ROW LEVEL SECURITY",
        "REVOKE ALL ON gmi.official_web_allowance_policies FROM PUBLIC",
        "GRANT SELECT,INSERT ON gmi.official_web_allowance_policies TO gmi_auth_function_owner",
        "CREATE POLICY web_allowance_internal ON gmi.official_web_allowance_policies "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature, _ in FUNCTIONS
        ),
    )
