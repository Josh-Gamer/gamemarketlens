"""SC162. Separate one stopped reviewer's liability from execution capacity."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_panel_gates,
    evaluation_panel_history,
    evaluation_panel_isolation,
    evaluation_panel_markers,
    evaluation_panel_read,
    evaluation_panel_start,
    frozen_segments_catalog,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v162-independent-panel"


def _marker(sql: str) -> str:
    return replace_once(sql, frozen_segments_catalog.CONTRACT, CONTRACT)


def install(
    c: Connection, *, seal: str | None = None, decision: str | None = None
) -> None:
    """No isolation on clean installations. Require both explicit pins otherwise."""
    if (seal is None) != (decision is None):
        raise ValueError("Incomplete historical panel decision.")
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    frozen_segments_catalog.admit_catalog(c)
    intake_upgrade.lock_controls(c)
    sql(
        "SET LOCAL ROLE gmi_schema_owner;\n"
        + evaluation_panel_start.STORAGE
        + evaluation_panel_isolation.STORAGE
        + "SET LOCAL ROLE gmi_auth_function_owner",
        execution_options=options,
    )
    if seal is not None and decision is not None:
        from game_market_intel.storage.postgresql import independent_panel_idle

        evaluation_panel_isolation.isolate(c, seal, decision)
        independent_panel_idle.require_idle(c)
    else:
        intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(c, evaluation_panel_gates.INTERNAL)
    sql(
        ";\n".join(
            (
                evaluation_panel_history.definitions(),
                evaluation_panel_markers.STORAGE,
                evaluation_panel_gates.helpers(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                evaluation_panel_start.gateway(),
                evaluation_panel_markers.gateway(),
                evaluation_panel_read.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
