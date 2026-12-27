"""SC169. Permit a new launch only after the previous empty ticket was closed."""

import re
from dataclasses import asdict

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_choice_isolation,
    evaluation_panel_gates,
    evaluation_panel_intent,
    evaluation_panel_recovery,
    evaluation_recovery_preview,
    intake_upgrade,
    panel_execution_catalog,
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
from game_market_intel.storage.postgresql.replacement_panel_upgrade import (
    Preview as Preview,
)
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v169-panel-recovery"


def _marker(sql: str) -> str:
    return replace_once(sql, panel_execution_catalog.CONTRACT, CONTRACT)


def _closed(c: Connection, seal: str, decision: str) -> None:
    """Require a withdrawn ticket, expired first lease and no work or charges."""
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
        ";\n".join(
            (
                "SET LOCAL TIME ZONE 'UTC'",
                "SET LOCAL DateStyle='ISO, MDY'",
                "SET LOCAL jit=off",
                "SET LOCAL join_collapse_limit=4",
                "SET LOCAL from_collapse_limit=4",
                QUIESCENT,
                BOUND_WORK,
                PRODUCTS_QUIESCENT,
                QUEUE_QUIESCENT,
            )
        ),
        execution_options={"no_parameters": True},
    )
    # Keep delegated SQL and its literal colons outside parameter parsing.
    c.execute(
        text(
            "SELECT set_config('gmi.recovery_seal',:seal,true),"
            "set_config('gmi.recovery_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision},
    )
    proof = replace_once(
        evaluation_panel_recovery.CLOSED,
        ":seal",
        "current_setting('gmi.recovery_seal')",
    )
    proof = replace_once(proof, ":decision", "current_setting('gmi.recovery_decision')")
    checks = (
        evaluation_choice_isolation.STUDY_GUARD,
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
        "current_setting('transaction_isolation')<>'read committed'",
        f"({proof}) IS NOT TRUE",
    )
    sql = "SELECT " + ", ".join(f"({guard})" for guard in checks)
    observed = c.exec_driver_sql(sql, execution_options={"no_parameters": True}).one()
    if len(observed) != len(checks) or any(value is not False for value in observed):
        raise ValueError("Changed historical panel or outstanding work.")


def install(
    c: Connection,
    *,
    seal: str | None = None,
    decision: str | None = None,
    preview: Preview | None = None,
) -> None:
    """A clean installation cannot manufacture a predecessor or a preview."""
    if seal is not None or decision is not None or preview is not None:
        if (
            type(preview) is not Preview
            or type(seal) is not str
            or type(decision) is not str
        ):
            raise ValueError("The preview and both historical pins are required.")
        preview.validate(seal, decision)
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    panel_execution_catalog.admit_catalog(c)
    intake_upgrade.lock_controls(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner", execution_options=options)
    if seal is not None and decision is not None:
        _closed(c, seal, decision)
    else:
        intake_upgrade.require_idle(c, closed_lookup=True)
        if (
            sql(
                "SELECT EXISTS (TABLE gmi.evaluation_panel_r2) OR "
                "EXISTS (TABLE gmi.evaluation_panel_isolations) OR "
                "EXISTS (TABLE gmi.evaluation_panel_preview)"
            ).scalar_one()
            is not False
        ):
            raise ValueError("Existing panel requires separate verification.")
    intent = evaluation_panel_intent
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            intent.CLAIM: intent.claim,
            intent.RENEW: intent.renew,
            intent.ACCEPT: intent.accept,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    changes = evaluation_panel_recovery
    internal = _definitions(
        c,
        {
            evaluation_panel_gates.PRIOR: changes.prior,
            evaluation_actions.RESERVE: changes.reserve,
        },
    )
    permit = evaluation_recovery_preview
    sql(
        ";\n".join(
            (
                changes.ISOLATED,
                changes.STORAGE,
                permit.STORAGE,
                intent.STORAGE,
                changes.link(),
                changes.custody(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                changes.references(),
                permit.gateway(),
                intent.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
            )
        ),
        execution_options=options,
    )
    if preview is not None:
        pins = {**asdict(preview), "old_seal": seal, "decision": decision}
        if c.execute(text(permit.INSERT), pins).rowcount != 1:
            raise ValueError("Recovery preview was not installed.")
        sql("SET LOCAL ROLE gmi_auth_function_owner", execution_options=options)
        if c.execute(text("SELECT " + permit.ADMITTED), pins).scalar_one() is not True:
            raise ValueError("Unverified recovery preview.")
    sql("RESET ROLE", execution_options=options)
