"""Private bounded receipt-wait metadata; inactive until full successor install.

Only frozen references and at most four lookup receipts are stored here. No
source body, credential, model permission, additional reservation or new clock.
"""

# Reviewed fixed SQL; application roles receive no direct table access.
# ruff: noqa: E501

TABLES = ("official_web_accounting_waits", "official_web_accounting_lookups")
DDL = """
CREATE TABLE gmi.official_web_accounting_waits (
    owner_user_id uuid NOT NULL,
    request_id uuid NOT NULL,
    scope_content bytea NOT NULL CHECK(octet_length(scope_content) BETWEEN 1 AND 4096),
    scope_sha256 text NOT NULL CHECK(scope_sha256=encode(sha256(scope_content),'hex')),
    scope jsonb NOT NULL CHECK(scope=convert_from(scope_content,'UTF8')::jsonb),
    original_worker_id uuid NOT NULL CHECK(original_worker_id<>'00000000-0000-0000-0000-000000000000'),
    original_fence bigint NOT NULL CHECK(original_fence>0),
    opened_at timestamptz NOT NULL CHECK(isfinite(opened_at)),
    deadline_at timestamptz NOT NULL CHECK(isfinite(deadline_at)
        AND deadline_at>opened_at AND deadline_at<=opened_at+interval '1800 seconds'),
    closed_at timestamptz CHECK(isfinite(closed_at) AND closed_at>=opened_at),
    close_reason text CHECK(close_reason IN('ready','expired','cancelled','unavailable')),
    PRIMARY KEY(owner_user_id,request_id),
    FOREIGN KEY(owner_user_id,request_id) REFERENCES gmi.product_jobs(owner_user_id,request_id),
    CHECK((closed_at IS NULL)=(close_reason IS NULL)),
    CHECK(scope->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(scope->>'request_id' IS NOT DISTINCT FROM request_id::text),
    CHECK((scope->>'opened_at')::timestamptz IS NOT DISTINCT FROM opened_at),
    CHECK((scope->>'deadline_at')::timestamptz IS NOT DISTINCT FROM deadline_at)
);
CREATE TABLE gmi.official_web_accounting_lookups (
    owner_user_id uuid NOT NULL,
    request_id uuid NOT NULL,
    ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 4),
    lookup_id uuid NOT NULL UNIQUE CHECK(lookup_id<>'00000000-0000-0000-0000-000000000000'),
    worker_id uuid NOT NULL CHECK(worker_id<>'00000000-0000-0000-0000-000000000000'),
    claimed_at timestamptz NOT NULL CHECK(isfinite(claimed_at)),
    lease_expires_at timestamptz NOT NULL CHECK(isfinite(lease_expires_at)
        AND lease_expires_at>claimed_at AND lease_expires_at<=claimed_at+interval '120 seconds'),
    finished_at timestamptz CHECK(isfinite(finished_at) AND finished_at>=claimed_at),
    outcome text CHECK(outcome IN('missing','matched','unavailable','abandoned')),
    log_response_sha256 text CHECK(log_response_sha256 ~ '^[0-9a-f]{64}$'),
    matched_operations uuid[] NOT NULL DEFAULT '{}' CHECK(cardinality(matched_operations)<=2
        AND array_position(matched_operations,NULL) IS NULL),
    PRIMARY KEY(owner_user_id,request_id,ordinal),
    FOREIGN KEY(owner_user_id,request_id) REFERENCES gmi.official_web_accounting_waits(owner_user_id,request_id),
    CHECK((finished_at IS NULL)=(outcome IS NULL)),
    CHECK((outcome IS NOT DISTINCT FROM 'matched')=(log_response_sha256 IS NOT NULL)),
    CHECK((outcome IS NOT DISTINCT FROM 'matched')=(cardinality(matched_operations)>0)),
    CHECK(outcome<>'abandoned' OR finished_at>=lease_expires_at)
);
CREATE INDEX official_web_open_wait_deadline ON gmi.official_web_accounting_waits(deadline_at)
    WHERE closed_at IS NULL;
CREATE UNIQUE INDEX official_web_one_lookup_worker ON gmi.official_web_accounting_lookups(worker_id)
    WHERE finished_at IS NULL;
CREATE UNIQUE INDEX official_web_one_pending_lookup ON gmi.official_web_accounting_lookups(owner_user_id,request_id)
    WHERE finished_at IS NULL;
"""

READ_SIGNATURE = "read_official_web_accounting_wait_internal(uuid,uuid)"
READ = """
CREATE FUNCTION gmi.read_official_web_accounting_wait_internal(p_owner uuid,p_request uuid)
RETURNS bytea LANGUAGE plpgsql STABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_read$
DECLARE item gmi.official_web_accounting_waits%ROWTYPE; lookups jsonb;
BEGIN
    SELECT * INTO item FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=p_owner AND request_id=p_request;
    IF item.request_id IS NULL THEN RETURN NULL; END IF;
    IF item.scope_content IS DISTINCT FROM gmi.news_binding_canonical(item.scope,0)
       OR item.scope_sha256 IS DISTINCT FROM encode(sha256(item.scope_content),'hex')
    THEN RAISE EXCEPTION 'Web wait original scope differs.'; END IF;
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'ordinal',ordinal,'lookup_id',lookup_id,'worker_id',worker_id,
        'claimed_at',gmi.news_binding_time(claimed_at),
        'lease_expires_at',gmi.news_binding_time(lease_expires_at),
        'finished_at',CASE WHEN finished_at IS NULL THEN NULL
            ELSE gmi.news_binding_time(finished_at) END,'outcome',outcome,
        'log_response_sha256',log_response_sha256,'matched_operations',matched_operations)
        ORDER BY ordinal),'[]'::jsonb) INTO lookups
        FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND request_id=p_request;
    RETURN gmi.news_binding_canonical(item.scope||jsonb_build_object('lookups',lookups,
        'closed_at',CASE WHEN item.closed_at IS NULL THEN NULL
            ELSE gmi.news_binding_time(item.closed_at) END,'close_reason',item.close_reason),0);
END;
$web_wait_read$;
"""

GUARD_SIGNATURE = "guard_official_web_accounting_wait_internal()"
GUARD = """
CREATE FUNCTION gmi.guard_official_web_accounting_wait_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_guard$
BEGIN
    IF TG_OP<>'UPDATE' OR OLD.closed_at IS NOT NULL
       OR (to_jsonb(OLD)-ARRAY['closed_at','close_reason'])
            IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['closed_at','close_reason'])
       OR NEW.closed_at IS NULL OR NEW.closed_at>clock_timestamp()
       OR EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups l
            WHERE l.owner_user_id=OLD.owner_user_id AND l.request_id=OLD.request_id
                AND (l.finished_at IS NULL OR l.finished_at>NEW.closed_at))
       OR (NEW.close_reason='expired' AND NEW.closed_at<OLD.deadline_at)
       OR (NEW.close_reason='ready' AND (NEW.closed_at>=OLD.deadline_at
            OR EXISTS(SELECT 1 FROM jsonb_array_elements(OLD.scope->'sources') s
                WHERE NOT EXISTS(SELECT 1 FROM gmi.official_web_accounting_lookups l
                    WHERE l.owner_user_id=OLD.owner_user_id AND l.request_id=OLD.request_id
                        AND l.outcome='matched' AND (s->>'operation_id')::uuid=ANY(l.matched_operations)))))
    THEN RAISE EXCEPTION 'Web wait closure rewrites scope or unresolved lookup.'; END IF;
    RETURN NEW;
END;
$web_wait_guard$;
"""

LOOKUP_GUARD_SIGNATURE = "guard_official_web_accounting_lookup_internal()"
LOOKUP_GUARD = """
CREATE FUNCTION gmi.guard_official_web_accounting_lookup_internal()
RETURNS trigger LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_lookup_guard$
DECLARE waiting gmi.official_web_accounting_waits%ROWTYPE;
    previous gmi.official_web_accounting_lookups%ROWTYPE; due timestamptz; ordinal_value integer;
BEGIN
    IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Web lookup history is immutable.'; END IF;
    SELECT * INTO waiting FROM gmi.official_web_accounting_waits
        WHERE owner_user_id=NEW.owner_user_id AND request_id=NEW.request_id FOR UPDATE;
    IF waiting.request_id IS NULL OR waiting.closed_at IS NOT NULL
    THEN RAISE EXCEPTION 'Web lookup wait unavailable.'; END IF;
    IF TG_OP='INSERT' THEN
        SELECT * INTO previous FROM gmi.official_web_accounting_lookups
            WHERE owner_user_id=NEW.owner_user_id AND request_id=NEW.request_id
            ORDER BY ordinal DESC LIMIT 1;
        ordinal_value:=COALESCE(previous.ordinal,0)+1;
        IF ordinal_value>4 OR NEW.ordinal<>ordinal_value
           OR (previous.lookup_id IS NOT NULL AND previous.finished_at IS NULL)
           OR NEW.finished_at IS NOT NULL OR NEW.claimed_at>clock_timestamp()
        THEN RAISE EXCEPTION 'Web lookup does not follow bounded history.'; END IF;
        due:=waiting.opened_at+make_interval(secs=>(ARRAY[0,300,900,1500])[ordinal_value]);
        IF previous.lookup_id IS NOT NULL THEN
            due:=greatest(due,previous.finished_at+interval '300 seconds');
        END IF;
        IF NEW.claimed_at<due OR NEW.claimed_at>=waiting.deadline_at
           OR NEW.lease_expires_at>waiting.deadline_at
        THEN RAISE EXCEPTION 'Web lookup is outside its fixed schedule.'; END IF;
    ELSE
        IF OLD.finished_at IS NOT NULL OR NEW.finished_at IS NULL OR NEW.finished_at>clock_timestamp()
           OR (to_jsonb(OLD)-ARRAY['finished_at','outcome','log_response_sha256','matched_operations'])
                IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['finished_at','outcome','log_response_sha256','matched_operations'])
        THEN RAISE EXCEPTION 'Web lookup completion rewrites history.'; END IF;
    END IF;
    IF cardinality(NEW.matched_operations)<>(SELECT count(DISTINCT id) FROM unnest(NEW.matched_operations) id)
       OR EXISTS(SELECT 1 FROM unnest(NEW.matched_operations) id WHERE NOT EXISTS(
            SELECT 1 FROM jsonb_array_elements(waiting.scope->'sources') s WHERE s->>'operation_id'=id::text))
    THEN RAISE EXCEPTION 'Web lookup matched operations differ from scope.'; END IF;
    RETURN NEW;
END;
$web_lookup_guard$;
"""

FUNCTIONS = (
    (READ_SIGNATURE, READ),
    (GUARD_SIGNATURE, GUARD),
    (LOOKUP_GUARD_SIGNATURE, LOOKUP_GUARD),
)
TRIGGERS = """
CREATE TRIGGER official_web_accounting_wait_immutable BEFORE UPDATE OR DELETE
ON gmi.official_web_accounting_waits
FOR EACH ROW EXECUTE FUNCTION gmi.guard_official_web_accounting_wait_internal();
CREATE TRIGGER official_web_accounting_lookup_immutable BEFORE INSERT OR UPDATE OR DELETE
ON gmi.official_web_accounting_lookups
FOR EACH ROW EXECUTE FUNCTION gmi.guard_official_web_accounting_lookup_internal();
"""


def security_statements() -> tuple[str, ...]:
    return (
        *(
            statement
            for table in TABLES
            for statement in (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_auth_function_owner",
                f"CREATE POLICY web_accounting_internal ON gmi.{table} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        ),
        "GRANT UPDATE(closed_at,close_reason) ON gmi.official_web_accounting_waits TO gmi_auth_function_owner",
        "GRANT UPDATE(finished_at,outcome,log_response_sha256,matched_operations) "
        "ON gmi.official_web_accounting_lookups TO gmi_auth_function_owner",
        *(
            f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner"
            for signature, _ in FUNCTIONS
        ),
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature, _ in FUNCTIONS
        ),
    )
