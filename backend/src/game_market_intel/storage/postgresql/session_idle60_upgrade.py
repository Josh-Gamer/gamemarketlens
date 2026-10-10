"""SC25 session policy compatibility without changing existing session rows."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.authentication.research_session_policy import V1, V2, V3
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.session_idle60_transition_sql import (
    CONTRACT,
    TRANSITION,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

RESEARCH = f"IN ('{V2}','{V3}')"


def extend(definition: str, column: str, *, count: int = 1) -> str:
    old, new = f"{column}='{V2}'", f"{column} {RESEARCH}"
    if definition.count(old) != count:
        raise ValueError("Frozen session policy predicate changed.")
    return definition.replace(old, new)


def password_definitions(connection: Connection) -> list[str]:
    guard = replace_once(
        body(
            connection,
            "password_session_basis_guard(uuid,uuid,bytea,timestamp with time zone)",
        ),
        f"evidence.policy_version IN ('{V1}','{V2}')",
        f"evidence.policy_version IN ('{V1}','{V2}','{V3}')",
    )
    insertion = replace_once(
        body(connection, "password_session_insert()"),
        f"='{V2}' THEN",
        f"{RESEARCH} THEN",
    )
    insertion = replace_once(
        insertion,
        f"IS DISTINCT FROM '{V2}'",
        "IS DISTINCT FROM (SELECT version FROM gmi.password_security_policy "
        "WHERE singleton=1)",
    )
    insertion = replace_once(
        insertion,
        "NEW.idle_expires_at:=least(stamp+interval '1800 seconds',",
        "NEW.idle_expires_at:=least(stamp+CASE WHEN "
        f"current_setting('app.research_session_policy',true)='{V3}' "
        "THEN interval '3600 seconds' ELSE interval '1800 seconds' END,",
    )
    update = extend(body(connection, "password_session_update()"), "e.policy_version")
    update = replace_once(
        update,
        "clock_timestamp()+interval '1800 seconds',",
        "clock_timestamp()+CASE WHEN EXISTS(SELECT 1 FROM "
        "gmi.password_session_evidence e WHERE e.session_id=OLD.session_id "
        f"AND e.policy_version='{V3}') THEN interval '3600 seconds' "
        "ELSE interval '1800 seconds' END,",
    )
    return [guard, insertion, update]


def auth_definitions(connection: Connection) -> list[str]:
    state = extend(
        body(
            connection,
            "research_session_state(uuid,uuid,bytea,bigint,boolean,uuid,uuid)",
        ),
        "e.policy_version",
    )
    state = replace_once(
        state,
        "stamp+interval '1800 seconds'),absolute_expires_at)",
        f"stamp+CASE WHEN e.policy_version='{V3}' THEN interval '3600 seconds' "
        "ELSE interval '1800 seconds' END),absolute_expires_at)",
    )
    definitions = [state, TRANSITION]
    for signature, column, count in (
        (
            "rotate_application_session(uuid,uuid,bytea,bytea,bigint,bigint,jsonb,"
            "timestamp with time zone,uuid,uuid)",
            "e.policy_version",
            2,
        ),
        (
            "touch_current_application_session(uuid,uuid,bytea,bigint,"
            "timestamp with time zone,uuid,uuid)",
            "e.policy_version",
            1,
        ),
        (
            "session_revocation_intent(text,uuid,uuid,bytea,uuid,text,uuid,uuid,bigint)",
            "version",
            1,
        ),
        ("require_session_revocation_intent(uuid,uuid,bytea,text,uuid)", "version", 1),
    ):
        definitions.append(extend(body(connection, signature), column, count=count))
    definitions.append(
        replace_once(
            body(connection, "inspect_research_session_policy()"),
            "ON p.singleton=t.singleton",
            "ON p.version=t.next_version",
        )
    )
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        definition = replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v24-session-intent'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        if not signature.startswith("adopt_password_revalidation"):
            definition = extend(definition, "version")
        definitions.append(definition)
    return definitions


def install(connection: Connection) -> None:
    # Resolve all predecessor definitions before changing schema or functions.
    password, auth = password_definitions(connection), auth_definitions(connection)
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for table, column in (
        ("password_security_policy", "version"),
        ("password_session_evidence", "policy_version"),
        ("password_cost_bindings", "policy_version"),
    ):
        connection.execute(
            text(f"ALTER TABLE gmi.{table} DROP CONSTRAINT {table}_{column}_check")
        )
        connection.execute(
            text(
                f"ALTER TABLE gmi.{table} ADD CONSTRAINT {table}_{column}_check "
                f"CHECK({column} IN ('{V1}','{V2}','{V3}'))"
            )
        )
    connection.execute(
        text("""
ALTER TABLE gmi.session_policy_transition
    DROP CONSTRAINT session_policy_transition_singleton_check,
    DROP CONSTRAINT session_policy_transition_prior_version_check,
    DROP CONSTRAINT session_policy_transition_next_version_check,
    ADD CONSTRAINT session_policy_transition_pair_check CHECK(
        (singleton=1 AND prior_version='r5-fresh-auth-300-v1'
         AND next_version='r5-research-idle1800-absolute14400-v2')
        OR (singleton=2 AND prior_version='r5-research-idle1800-absolute14400-v2'
         AND next_version='r5-research-idle3600-absolute14400-v3'));
""")
    )
    for role, definitions in (
        ("gmi_password_function_owner", password),
        ("gmi_auth_function_owner", auth),
    ):
        connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {role}"))
        connection.execute(text(f"SET LOCAL ROLE {role}"))
        for definition in definitions:
            connection.execute(text(definition))
        connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
        connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {role}"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(
        text(
            "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
            "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
            "SET search_path=pg_catalog AS $contract$ "
            f"SELECT '{CONTRACT}'::text $contract$;"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))
