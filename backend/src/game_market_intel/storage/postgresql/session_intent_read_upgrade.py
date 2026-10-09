"""Forward repair of ended intent reads, preserving every current-session guard."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v24-session-intent"
SIGNATURE = "session_revocation_intent(text,uuid,uuid,bytea,uuid,text,uuid,uuid,bigint)"
BINDING = (
    "            "
    + """IF item.session_id<>p_session OR item.credential_digest<>p_digest
                OR item.issuer<>identity.issuer OR item.subject<>identity.subject
            THEN RETURN jsonb_build_object('outcome','forbidden'); END IF;
"""
)
ENDED = """            IF item.state<>'pending' OR item.expires_at<=stamp
            THEN RETURN jsonb_build_object('outcome','empty'); END IF;
"""
OLD_READ = BINDING + ENDED + "        END IF; /* revocation_read_empty_r5ri0026 */"
NEW_READ = ENDED + BINDING + "        END IF; /* revocation_read_ended_r5ir0055 */"


def read_definition(definition: str) -> str:
    # Only the optional read changes. The earlier current owner/session/identity
    # checks and the later cancel/link/consume checks retain their exact bytes.
    return replace_once(definition, OLD_READ, NEW_READ)


def install(connection: Connection) -> None:
    definitions = [read_definition(body(connection, SIGNATURE))]
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        definitions.append(
            replace_once(
                body(connection, signature),
                "gmi.security_contract_version()<>'gml-security-v23-source-schedule'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for definition in definitions:
        connection.execute(text(definition))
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
