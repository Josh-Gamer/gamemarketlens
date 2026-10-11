"""Install passive admission reads after public-risk and administration components."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_admission_schema as schema,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    OWNER,
    RUNTIMES,
)


def install(connection: Connection) -> None:
    # The enclosing verified successor owns transaction, compatibility and marker.
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for table, columns in schema.READ_COLUMNS.items():
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_admission_read ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(
        text(f"GRANT EXECUTE ON FUNCTION gmi.public_product_cooldown(uuid) TO {OWNER}")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    connection.execute(text(schema.READ))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM {RUNTIMES}")
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} TO gmi_operator_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
