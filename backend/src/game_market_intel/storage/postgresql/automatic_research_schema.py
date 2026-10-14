"""Candidate uniform policy and per-product journal; imports activate nothing.

A successor migration must install/fingerprint these objects before runtime
composition can use them. No account, policy, plan or permission is seeded.
The deferred parent constraint makes a plan and daily admission one transaction.
"""

# Reviewed PostgreSQL literals.
# ruff: noqa: E501

TABLES = (
    "uniform_research_policies",
    "uniform_research_control",
    "uniform_research_events",
    "automatic_research_plans",
)

DDL = """
CREATE TABLE gmi.uniform_research_policies (
    revision integer PRIMARY KEY CHECK(revision BETWEEN 1 AND 2147483647),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 32768),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    policy jsonb NOT NULL CHECK(jsonb_typeof(policy)='object'
        AND policy=convert_from(content,'UTF8')::jsonb
        AND policy->'revision'=to_jsonb(revision)),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(created_at))
);
CREATE TABLE gmi.uniform_research_control (
    singleton smallint PRIMARY KEY CHECK(singleton=1),
    revision integer NOT NULL REFERENCES gmi.uniform_research_policies(revision),
    enabled boolean NOT NULL,
    event_revision integer NOT NULL CHECK(event_revision BETWEEN 1 AND 2147483647)
);
CREATE TABLE gmi.uniform_research_events (
    event_revision integer PRIMARY KEY CHECK(event_revision BETWEEN 1 AND 2147483647),
    policy_revision integer NOT NULL REFERENCES gmi.uniform_research_policies(revision),
    enabled boolean NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(occurred_at))
);
CREATE TABLE gmi.automatic_research_plans (
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL CHECK(attempt_id<>'00000000-0000-0000-0000-000000000000'),
    request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
    selected_object_sha256 text NOT NULL CHECK(selected_object_sha256 ~ '^[0-9a-f]{64}$'),
    policy_revision integer NOT NULL REFERENCES gmi.uniform_research_policies(revision),
    content bytea NOT NULL CHECK(octet_length(content) BETWEEN 1 AND 65536),
    sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'
        AND sha256=encode(sha256(content),'hex')),
    plan jsonb NOT NULL CHECK(jsonb_typeof(plan)='object'
        AND plan=convert_from(content,'UTF8')::jsonb),
    created_at timestamptz NOT NULL CHECK(isfinite(created_at)),
    session_id uuid NOT NULL,
    credential_digest bytea NOT NULL CHECK(octet_length(credential_digest)=32),
    session_policy text NOT NULL CHECK(char_length(session_policy) BETWEEN 1 AND 128),
    PRIMARY KEY(owner_user_id,attempt_id),
    FOREIGN KEY(owner_user_id,attempt_id)
        REFERENCES gmi.daily_product_attempts(owner_user_id,attempt_id)
        DEFERRABLE INITIALLY DEFERRED,
    CHECK(plan->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(plan->>'attempt_id' IS NOT DISTINCT FROM attempt_id::text),
    CHECK(plan->>'request_sha256' IS NOT DISTINCT FROM request_sha256),
    CHECK(plan->>'selected_object_sha256' IS NOT DISTINCT FROM selected_object_sha256),
    CHECK((plan->>'created_at')::timestamptz IS NOT DISTINCT FROM created_at),
    CHECK(plan#>'{policy,revision}' IS NOT DISTINCT FROM to_jsonb(policy_revision))
);
"""

PARENT_GUARD = """
CREATE FUNCTION gmi.automatic_research_parent_guard() RETURNS trigger
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_parent$
DECLARE parent jsonb;
BEGIN
    SELECT state INTO parent FROM gmi.daily_product_attempts
        WHERE owner_user_id=NEW.owner_user_id AND attempt_id=NEW.attempt_id;
    IF parent IS NULL THEN RAISE EXCEPTION 'Automatic product admission missing.'; END IF;
    PERFORM gmi.validate_automatic_product_state(parent);
    IF parent->>'closed_at' IS NOT NULL OR EXISTS(
        SELECT 1 FROM jsonb_array_elements(parent->'stages') AS stage
        WHERE stage->>'state' IS DISTINCT FROM 'planned')
    THEN RAISE EXCEPTION 'Automatic binding must commit before execution.'; END IF;
    RETURN NEW;
END;
$automatic_parent$;
"""

TRIGGER = """
CREATE CONSTRAINT TRIGGER automatic_research_parent_guard
    AFTER INSERT ON gmi.automatic_research_plans
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
    EXECUTE FUNCTION gmi.automatic_research_parent_guard();
"""


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY automatic_internal ON gmi.{name} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT UPDATE ON gmi.uniform_research_control TO gmi_auth_function_owner"
    )
    return tuple(statements)
