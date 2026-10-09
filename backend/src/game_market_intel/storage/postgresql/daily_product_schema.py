"""Daily product ledger DDL; no public limits are activated by installation.

This module is consumed by the controlled schema adoption and native verifier.
Application writes are owner/password guarded. Policy versions and receipts are
append-only; the app has no policy activation, deletion or fee-ledger privilege.
"""

TABLES = (
    "daily_product_policies",
    "daily_product_control",
    "daily_product_days",
    "daily_product_attempts",
    "daily_product_events",
)

DDL = """
CREATE TABLE gmi.daily_product_policies (
    version text COLLATE "C" PRIMARY KEY,
    limits jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK (version ~ '^[a-z0-9][a-z0-9_.-]{0,63}$'),
    CHECK (jsonb_typeof(limits)='object' AND octet_length(limits::text)<=2048),
    CHECK ((limits->>'version') IS NOT DISTINCT FROM version),
    CHECK ((limits->>'timezone') IS NOT DISTINCT FROM 'UTC'),
    CHECK (isfinite(created_at))
);
CREATE TABLE gmi.daily_product_control (
    singleton smallint PRIMARY KEY CHECK(singleton=1),
    active_version text REFERENCES gmi.daily_product_policies(version)
);
INSERT INTO gmi.daily_product_control(singleton,active_version) VALUES(1,NULL);
CREATE TABLE gmi.daily_product_days (
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    day date NOT NULL CHECK(isfinite(day)),
    usage jsonb NOT NULL,
    PRIMARY KEY(owner_user_id,day),
    CHECK (jsonb_typeof(usage)='object' AND octet_length(usage::text)<=2048),
    CHECK ((usage->>'owner_user_id') IS NOT DISTINCT FROM owner_user_id::text),
    CHECK ((usage#>>'{window,day}') IS NOT DISTINCT FROM to_char(day,'YYYY-MM-DD'))
);
CREATE TABLE gmi.daily_product_attempts (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL CHECK(attempt_id<>'00000000-0000-0000-0000-000000000000'),
    day date NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 64),
    state jsonb NOT NULL,
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    updated_at timestamptz NOT NULL
        CHECK(isfinite(updated_at) AND updated_at>=created_at),
    PRIMARY KEY(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,day) REFERENCES gmi.daily_product_days(owner_user_id,day),
    CHECK (jsonb_typeof(state)='object' AND octet_length(state::text)<=16384),
    CHECK ((state->>'owner_user_id') IS NOT DISTINCT FROM owner_user_id::text),
    CHECK ((state->>'attempt_id') IS NOT DISTINCT FROM attempt_id::text),
    CHECK ((state#>>'{window,day}') IS NOT DISTINCT FROM to_char(day,'YYYY-MM-DD')),
    CHECK ((state->>'created_at')::timestamptz IS NOT DISTINCT FROM created_at),
    CHECK (jsonb_typeof(state->'request_sha256')='string'
        AND state->>'request_sha256' ~ '^[0-9a-f]{64}$'),
    CHECK (jsonb_typeof(state->'stages')='array'
        AND jsonb_array_length(state->'stages') BETWEEN 1 AND 5)
);
CREATE INDEX daily_product_attempts_owner_day
    ON gmi.daily_product_attempts(owner_user_id,day,attempt_id);
CREATE INDEX daily_product_attempts_pending
    ON gmi.daily_product_attempts(created_at,owner_user_id,attempt_id)
    WHERE state->>'closed_at' IS NULL;
CREATE INDEX daily_product_attempts_execution ON gmi.daily_product_attempts
    USING gin(state jsonb_path_ops);
CREATE TABLE gmi.daily_product_events (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 64),
    action text NOT NULL CHECK(action IN(
        'reserve','claim','dispatch','settle','fence','complete','reconcile','abandon','expire','late',
        'publish','native_language')),
    state jsonb NOT NULL,
    occurred_at timestamptz NOT NULL CHECK(isfinite(occurred_at)),
    PRIMARY KEY(owner_user_id,attempt_id,revision),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id),
    CHECK (jsonb_typeof(state)='object' AND octet_length(state::text)<=16384),
    CHECK ((state->>'owner_user_id') IS NOT DISTINCT FROM owner_user_id::text),
    CHECK ((state->>'attempt_id') IS NOT DISTINCT FROM attempt_id::text)
);
"""

IMMUTABLE = """
CREATE FUNCTION gmi.daily_product_attempt_immutable()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $daily_immutable$
DECLARE field text; i integer;
BEGIN
    IF NEW.owner_user_id<>OLD.owner_user_id OR NEW.attempt_id<>OLD.attempt_id
       OR NEW.day<>OLD.day OR NEW.created_at<>OLD.created_at
       OR NEW.revision<>OLD.revision+1 OR NEW.updated_at<OLD.updated_at
    THEN RAISE EXCEPTION 'Daily product revision conflict.'; END IF;
    FOREACH field IN ARRAY ARRAY[
        'owner_user_id','attempt_id','request_sha256','policy_version',
        'kind','window','created_at'
    ] LOOP
        IF (NEW.state->field) IS DISTINCT FROM (OLD.state->field)
        THEN RAISE EXCEPTION 'Daily product binding conflict.'; END IF;
    END LOOP;
    IF jsonb_array_length(NEW.state->'stages')<>jsonb_array_length(OLD.state->'stages')
    THEN RAISE EXCEPTION 'Daily product plan conflict.'; END IF;
    FOR i IN 0..jsonb_array_length(OLD.state->'stages')-1 LOOP
        IF (NEW.state->'stages'->i->'stage')
                IS DISTINCT FROM (OLD.state->'stages'->i->'stage')
           OR (NEW.state->'stages'->i->'reserved_units')
                IS DISTINCT FROM (OLD.state->'stages'->i->'reserved_units')
           OR (NEW.state->'stages'->i->'cost_policy')
                IS DISTINCT FROM (OLD.state->'stages'->i->'cost_policy')
        THEN RAISE EXCEPTION 'Daily product stage conflict.'; END IF;
        FOREACH field IN ARRAY ARRAY[
            'execution','claimed_at','dispatched_at','settled_at',
            'actual_units','reconciled_at','abandonment','late_invocation_observed_at',
            'native_language'
        ] LOOP
            IF COALESCE(OLD.state->'stages'->i->field,'null'::jsonb)<>'null'::jsonb
               AND (NEW.state->'stages'->i->field)
                    IS DISTINCT FROM (OLD.state->'stages'->i->field)
            THEN RAISE EXCEPTION 'Daily product evidence is immutable.'; END IF;
        END LOOP;
    END LOOP;
    IF OLD.state->>'closed_at' IS NOT NULL THEN
        IF NEW.state->>'closed_at' IS NULL
           OR NEW.state->'result' IS DISTINCT FROM OLD.state->'result'
           OR NEW.state->'original' IS DISTINCT FROM OLD.state->'original'
        THEN RAISE EXCEPTION 'Closed product cannot resume publication.'; END IF;
        FOR i IN 0..jsonb_array_length(OLD.state->'stages')-1 LOOP
            IF NEW.state->'stages'->i->'dispatched_at'
                    IS DISTINCT FROM OLD.state->'stages'->i->'dispatched_at'
               OR NEW.state->'stages'->i->'native_language'
                    IS DISTINCT FROM OLD.state->'stages'->i->'native_language'
               OR NEW.state->'stages'->i->>'state' IN ('planned','claimed','dispatched')
            THEN RAISE EXCEPTION 'Closed product cannot resume execution.'; END IF;
        END LOOP;
    END IF;
    FOREACH field IN ARRAY ARRAY['closed_at','result','original'] LOOP

        IF COALESCE(OLD.state->field,'null'::jsonb)<>'null'::jsonb
           AND (NEW.state->field) IS DISTINCT FROM (OLD.state->field)
        THEN RAISE EXCEPTION 'Daily product closure is immutable.'; END IF;
    END LOOP;
    RETURN NEW;
END;
$daily_immutable$;
REVOKE ALL ON FUNCTION gmi.daily_product_attempt_immutable() FROM PUBLIC;
CREATE TRIGGER daily_product_attempt_immutable
    BEFORE UPDATE ON gmi.daily_product_attempts
    FOR EACH ROW EXECUTE FUNCTION gmi.daily_product_attempt_immutable();
"""

_OWNER = (
    "owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid "
    "AND gmi.password_business_guard(owner_user_id)"
)


def security_statements() -> tuple[str, ...]:
    """Fixed identifiers only; no request or deployment input becomes SQL."""
    statements: list[str] = []
    for table in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
                f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime",
                f"CREATE POLICY {table}_operator ON gmi.{table} "
                "FOR SELECT TO gmi_operator_runtime USING(true)",
            )
        )
        if table in ("daily_product_policies", "daily_product_control"):
            statements.extend(
                (
                    f"GRANT SELECT ON gmi.{table} TO gmi_authenticated_runtime",
                    f"CREATE POLICY {table}_read ON gmi.{table} "
                    "FOR SELECT TO gmi_authenticated_runtime USING(true)",
                )
            )
            continue
        statements.extend(
            (
                f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_authenticated_runtime",
                f"CREATE POLICY {table}_owned ON gmi.{table} "
                f"TO gmi_authenticated_runtime USING({_OWNER}) WITH CHECK({_OWNER})",
            )
        )
        if table == "daily_product_days":
            statements.append(
                f"GRANT UPDATE(usage) ON gmi.{table} TO gmi_authenticated_runtime"
            )
        elif table == "daily_product_attempts":
            statements.append(
                f"GRANT UPDATE(revision,state,updated_at) ON gmi.{table} "
                "TO gmi_authenticated_runtime"
            )
    return tuple(statements)
