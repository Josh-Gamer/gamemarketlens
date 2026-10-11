"""Grant only guarded web functions to a separately provisioned runtime role.

No login/role creation, administrator grant, public policy activation or commit.
The enclosing SC26 installer must first admit SC25 and install the components.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_principal import (
    EXECUTION_SIGNATURES,
    OPERATOR_SIGNATURES,
    RUNTIME,
    require_runtime_role,
)


def install(connection: Connection) -> None:
    require_runtime_role(connection)
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"GRANT USAGE ON SCHEMA gmi TO {RUNTIME}"))
    for owner, signatures in (
        ("gmi_operator_function_owner", OPERATOR_SIGNATURES),
        ("gmi_auth_function_owner", EXECUTION_SIGNATURES),
    ):
        connection.execute(text(f"SET LOCAL ROLE {owner}"))
        for signature in sorted(signatures):
            connection.execute(
                text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {RUNTIME}")
            )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
