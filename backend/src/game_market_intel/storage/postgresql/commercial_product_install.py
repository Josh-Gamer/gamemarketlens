"""Install inactive commercial components in a predecessor-admitted transaction."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    commercial_product_definitions as definitions,
)
from game_market_intel.storage.postgresql import (
    commercial_runtime_interfaces as interfaces,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as inventory,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

_OWNER = text(
    "SELECT pg_get_userbyid(p.proowner) FROM pg_proc p "
    "WHERE p.oid=to_regprocedure(:signature)"
)


def install_components(connection: Connection) -> None:
    """Preserve prior owners/ACLs; do not activate any policy or renew old records."""
    replacements: list[tuple[str, str]] = []
    for signature, transform in definitions.TRANSFORMS.items():
        owner = connection.scalar(_OWNER, {"signature": "gmi." + signature})
        if owner not in {"gmi_schema_owner", "gmi_auth_function_owner"}:
            raise ValueError("Commercial predecessor owner differs: " + signature)
        replacements.append((str(owner), transform(body(connection, signature))))
    owner = connection.scalar(_OWNER, {"signature": "gmi." + inventory.SIGNATURE})
    if owner != "gmi_auth_function_owner":
        raise ValueError("Commercial inventory owner differs.")
    replacements.append((str(owner), inventory.INVENTORY))
    functions = (*definitions.FUNCTIONS, (interfaces.READ_SIGNATURE, interfaces.READ))
    if len(functions) != 36 or len({key for key, _ in functions}) != len(functions):
        raise ValueError("Commercial private function inventory differs.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in definitions.DDL:
        connection.execute(text(definition))
    for module in definitions.SCHEMA_MODULES:
        for statement in module.security_statements():
            if not statement.startswith("REVOKE ALL ON FUNCTION "):
                connection.execute(text(statement))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition in functions:
        connection.execute(text(definition))
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for owner, definition in replacements:
        connection.exec_driver_sql(f"SET LOCAL ROLE {owner}")
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
    interfaces.install(connection)
