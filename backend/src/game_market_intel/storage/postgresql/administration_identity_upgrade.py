"""Install the administration identity component without activating a grant.

The final versioned successor owns catalog admission and transaction commit.
This installer neither changes the security marker nor public configuration.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_grant_schema as grants,
)
from game_market_intel.storage.postgresql import (
    administration_identity_schema as schema,
)
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)

READ_COLUMNS = {
    "users": "user_id,role,status,deleted_at,updated_at",
    "external_identities": (
        "external_identity_id,user_id,issuer,subject,normalized_email,email_verified"
    ),
    "application_sessions": (
        "session_id,user_id,session_token_hash,revoked_at,"
        "idle_expires_at,absolute_expires_at"
    ),
    "oidc_authorization_attempts": (
        "authorization_attempt_id,intent,return_destination,created_at,expires_at,"
        "consumed_at,completed_at,failed_at,sign_in_user_id,"
        "sign_in_external_identity_id,sign_in_session_id"
    ),
    "password_session_evidence": (
        "session_id,owner_user_id,authorization_attempt_id,auth_time,deadline"
    ),
    "owner_password_security": "owner_user_id,cutoff_second",
}
TABLE_PERMISSIONS = {
    "administration_grants": "SELECT,INSERT,UPDATE",
    grants.TABLE: "SELECT,INSERT",
    "administration_challenges": "SELECT,INSERT,UPDATE",
    "administration_assurances": "SELECT,INSERT",
    "administration_audit": "SELECT,INSERT",
}
OWNER = "gmi_operator_function_owner"
RUNTIMES = (
    "PUBLIC,gmi_authenticated_runtime,gmi_preauth_runtime,gmi_auth_runtime,"
    "gmi_operator_runtime,gmi_password_receiver_runtime,"
    "gmi_password_revalidation_runtime"
)


def install(connection: Connection) -> None:
    admit_session_idle60_catalog(connection)
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    connection.execute(text(grants.DDL))
    for table, permissions in TABLE_PERMISSIONS.items():
        connection.execute(text(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY"))
        connection.execute(text(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY"))
        connection.execute(text(f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}"))
        connection.execute(text(f"GRANT {permissions} ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_owner ON gmi.{table} "
                f"TO {OWNER} USING(true) WITH CHECK(true)"
            )
        )
    for table, columns in READ_COLUMNS.items():
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_identity_read ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    connection.execute(text(f"GRANT UPDATE(role,updated_at) ON gmi.users TO {OWNER}"))
    connection.execute(
        text(
            f"CREATE POLICY administration_role_change ON gmi.users "
            f"FOR UPDATE TO {OWNER} USING(true) WITH CHECK(true)"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_password_function_owner"))
    for signature in ("password_policy_lock()", "password_business_guard(uuid)"):
        connection.execute(
            text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {OWNER}")
        )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    connection.execute(text(grants.CONFIGURE))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{grants.SIGNATURE} FROM {RUNTIMES}")
    )
    connection.execute(
        text(f"GRANT EXECUTE ON FUNCTION gmi.{grants.SIGNATURE} TO gmi_schema_owner")
    )
    for signature, definition, external in schema.FUNCTIONS:
        connection.execute(text(definition))
        connection.execute(text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"))
        if external:
            connection.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
                )
            )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
