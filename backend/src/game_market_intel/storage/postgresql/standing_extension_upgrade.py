"""SC157. Bind a time-only extension to the existing provider intake."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    intake_upgrade,
    registered_recovery_catalog,
    standing_extension,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v157-standing-extension"


def _marker(sql: str) -> str:
    return replace_once(sql, registered_recovery_catalog.CONTRACT, CONTRACT)


def install(c: Connection) -> None:
    """Install the schema only. No implicit renewal or new scope."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    registered_recovery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    markers = _definitions(
        c,
        dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker),
    )
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                standing_extension.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                standing_extension.enable(),
                *markers,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
