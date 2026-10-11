"""Install allowance operations after the identity component, without activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_account_schema as accounts,
)
from game_market_intel.storage.postgresql import (
    administration_allowance_schema as schema,
)
from game_market_intel.storage.postgresql import (
    allowance_notification_schema as notices,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    OWNER,
    RUNTIMES,
)
from game_market_intel.storage.postgresql.owned_allowance_schema import (
    READ as OWNED_READ,
)
from game_market_intel.storage.postgresql.owned_allowance_schema import (
    SIGNATURE as OWNED_SIGNATURE,
)


def install(connection: Connection) -> None:
    # The enclosing successor first verifies SC25, then installs identity and
    # allowance components atomically. No independent commit or policy adoption.
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for table in schema.TABLES:
        permissions = (
            "SELECT,INSERT,UPDATE"
            if table == "administration_allowances"
            else "SELECT,INSERT"
        )
        connection.execute(text(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY"))
        connection.execute(text(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY"))
        connection.execute(text(f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}"))
        connection.execute(text(f"GRANT {permissions} ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_allowance_owner ON gmi.{table} "
                f"TO {OWNER} USING(true) WITH CHECK(true)"
            )
        )
    for table, columns in (
        ("daily_product_control", "singleton,active_version"),
        ("daily_product_policies", "version,limits"),
        ("daily_product_days", "owner_user_id,day,usage"),
    ):
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_allowance_read ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    # Row locking requires an UPDATE privilege; no external function exposes a
    # control write, and the runtime principal has neither this role nor grant.
    connection.execute(
        text(f"GRANT UPDATE(singleton) ON gmi.daily_product_control TO {OWNER}")
    )
    connection.execute(
        text(
            "CREATE POLICY administration_allowance_lock ON "
            f"gmi.daily_product_control FOR UPDATE TO {OWNER} "
            "USING(true) WITH CHECK(false)"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(
        text(f"GRANT EXECUTE ON FUNCTION gmi.designated_test_account(uuid) TO {OWNER}")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature, definition, external in (
        *schema.FUNCTIONS,
        (accounts.SIGNATURE, accounts.READ, True),
    ):
        connection.execute(text(definition))
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        if external:
            connection.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
                )
            )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
    _install_owned_read(connection)
    _install_notices(connection)


def _install_notices(connection: Connection) -> None:
    owner = "gmi_auth_function_owner"
    connection.execute(text(notices.DDL))
    owner_predicate = (
        "owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid"
    )
    for table, columns in (
        (
            "administration_allowance_notifications",
            "notification_id,owner_user_id,created_at,acknowledged_at",
        ),
        ("administration_allowance_changes", "request_id,owner_user_id,receipt"),
    ):
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {owner}"))
        connection.execute(
            text(
                f"CREATE POLICY owned_allowance_notice_read ON gmi.{table} "
                f"FOR SELECT TO {owner} USING({owner_predicate})"
            )
        )
    connection.execute(
        text(
            "GRANT UPDATE(acknowledged_at) ON "
            f"gmi.administration_allowance_notifications TO {owner}"
        )
    )
    connection.execute(
        text(
            "CREATE POLICY owned_allowance_notice_ack ON "
            "gmi.administration_allowance_notifications "
            f"FOR UPDATE TO {owner} USING({owner_predicate}) "
            f"WITH CHECK({owner_predicate})"
        )
    )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {owner}"))
    connection.execute(text(f"SET LOCAL ROLE {owner}"))
    for signature, definition in notices.FUNCTIONS:
        connection.execute(text(definition))
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        connection.execute(
            text(
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} "
                "TO gmi_authenticated_runtime"
            )
        )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {owner}"))


def _install_owned_read(connection: Connection) -> None:
    owner = "gmi_auth_function_owner"
    connection.execute(
        text(f"GRANT SELECT ON gmi.administration_allowances TO {owner}")
    )
    connection.execute(
        text(
            "CREATE POLICY allowance_function_read ON gmi.administration_allowances "
            f"FOR SELECT TO {owner} USING(true)"
        )
    )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {owner}"))
    connection.execute(text(f"SET LOCAL ROLE {owner}"))
    connection.execute(text(OWNED_READ))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{OWNED_SIGNATURE} FROM {RUNTIMES}")
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{OWNED_SIGNATURE} "
            "TO gmi_authenticated_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {owner}"))
