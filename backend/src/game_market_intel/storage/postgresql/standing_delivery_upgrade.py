"""SC148. Separate staged results and authenticated browser confirmations."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    intake_upgrade,
    recheck_transfer_catalog,
    standing_delivery,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v148-client-delivery"


def _marker(sql: str) -> str:
    return replace_once(sql, recheck_transfer_catalog.CONTRACT, CONTRACT)


def install(c: Connection) -> None:
    """Only at an idle boundary. Do not synthesize receipts for older draws."""
    options = {"no_parameters": True}
    c.exec_driver_sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    recheck_transfer_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    markers = _definitions(
        c, dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker)
    )
    c.exec_driver_sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                standing_delivery.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                standing_delivery.receive(),
                standing_delivery.present(),
                standing_delivery.confirm(),
                *markers,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
