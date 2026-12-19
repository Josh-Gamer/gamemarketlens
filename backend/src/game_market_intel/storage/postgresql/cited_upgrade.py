"""SC136. Expose one endorsed reference during a live worker lease."""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    continuation_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    evaluation_cited,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v136-cited-custody"


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def install(c: Connection) -> None:
    """Keep registration and execution closed. No new principals or table grants."""
    options = {"no_parameters": True}
    c.exec_driver_sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    prior.admit_catalog(c)
    intake_upgrade.require_idle(c)
    updated = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )
    c.exec_driver_sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *updated,
                evaluation_cited.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
