"""SC163. One new review instrument, no change to money or active counts."""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_panel_closed,
    evaluation_panel_combined,
    evaluation_panel_gates,
    independent_panel_catalog,
    independent_panel_idle,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v163-combined-panel"


def _marker(sql: str) -> str:
    return replace_once(sql, independent_panel_catalog.CONTRACT, CONTRACT)


def _closed(c: Connection, seal: str, decision: str) -> None:
    """After the three control locks. Require an existing committed isolation."""
    if (
        seal == decision
        or any(
            type(pin) is not str
            or not re.fullmatch("[a-f0-9]{64}", pin)
            or pin == "0" * 64
            for pin in (seal, decision)
        )
        or not c.in_transaction()
    ):
        raise ValueError("Incomplete closed panel proof.")
    c.exec_driver_sql(
        ";\n".join((QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT)),
        execution_options={"no_parameters": True},
    )
    checks = (
        independent_panel_idle.STUDY_GUARD,
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
        "current_setting('transaction_isolation')<>'read committed'",
        """NOT EXISTS (SELECT FROM gmi.evaluation_panel_isolations i
            JOIN gmi.evaluation_panel_r2 g ON g.old_task=i.ticket
              AND g.old_study=i.study AND g.owner_id=i.owner_id
            WHERE g.singleton=1 AND g.seal=:seal
              AND i.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
              AND g.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
              AND gmi.evaluation_panel_excluded(i.owner_id,i.study,i.ticket)
                  ->>'decision'=:decision)""",
    )
    # Use a single statement. SQLAlchemy parameters would reinterpret literal
    # colons inside the inherited guards, so pass the two pins via local GUCs.
    c.execute(
        text(
            "SELECT set_config('gmi.combined_seal',:seal,true),"
            "set_config('gmi.combined_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision},
    )
    sql = "SELECT " + ", ".join(f"({guard})" for guard in checks)
    sql = replace_once(sql, ":seal", "current_setting('gmi.combined_seal')")
    sql = replace_once(sql, ":decision", "current_setting('gmi.combined_decision')")
    observed = c.exec_driver_sql(sql, execution_options={"no_parameters": True}).one()
    if len(observed) != len(checks) or any(value is not False for value in observed):
        raise ValueError("Changed historical panel or outstanding work.")


def install(
    c: Connection, *, seal: str | None = None, decision: str | None = None
) -> None:
    """A clean installation cannot manufacture the required predecessor."""
    if (seal is None) != (decision is None):
        raise ValueError("Both historical pins are required.")
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    independent_panel_catalog.admit_catalog(c)
    intake_upgrade.lock_controls(c)
    changes = evaluation_panel_combined
    sql(
        "SET LOCAL ROLE gmi_schema_owner;\n"
        + evaluation_panel_closed.DEFINITION
        + "SET LOCAL ROLE gmi_auth_function_owner",
        execution_options=options,
    )
    if seal is not None and decision is not None:
        _closed(c, seal, decision)
    else:
        intake_upgrade.require_idle(c, closed_lookup=True)
        if (
            sql(
                "SELECT EXISTS (TABLE gmi.evaluation_panel_r2) OR "
                "EXISTS (TABLE gmi.evaluation_panel_isolations)"
            ).scalar_one()
            is not False
        ):
            raise ValueError("Existing panel requires separate verification.")
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_panel_gates.PRIOR: changes.prior,
            evaluation_actions.RESERVE: changes.reserve,
        },
    )
    sql(
        ";\n".join(
            (
                changes.STORAGE,
                changes.link(),
                changes.custody(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                changes.references(),
                changes.read(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
