"""SC170. Reconcile three holds before binding an independent R6 execution."""

import re
from dataclasses import asdict

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    continuation_upgrade,
    evaluation_actions,
    evaluation_admission,
    evaluation_inline_isolation,
    evaluation_inline_preview,
    evaluation_inline_shape,
    evaluation_lane,
    evaluation_panel_gates,
    evaluation_panel_inline,
    evaluation_panel_intent,
    evaluation_panel_phase,
    intake_upgrade,
    panel_recovery_catalog,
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

CONTRACT = "gml-security-v170-panel-inline"


def _marker(sql: str) -> str:
    return replace_once(sql, panel_recovery_catalog.CONTRACT, CONTRACT)


def _closed(c: Connection, seal: str, decision: str) -> None:
    """Require the current isolation and independently recheck all liabilities."""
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
    evaluation_inline_isolation.isolate(c, seal, decision)
    c.exec_driver_sql(
        ";\n".join((QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT)),
        execution_options={"no_parameters": True},
    )
    proof = text("""SELECT EXISTS (SELECT FROM gmi.evaluation_panel_isolations latest
        WHERE latest.singleton=3 AND latest.xmin=pg_current_xact_id_if_assigned()::xid
          AND latest.seal=:seal AND latest.decision_pin=:decision)""")
    if c.execute(proof, {"seal": seal, "decision": decision}).scalar_one() is not True:
        raise ValueError("Missing current execution isolation.")
    checks = (
        evaluation_inline_isolation.STUDY_GUARD,
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
        "current_setting('transaction_isolation')<>'read committed'",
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
    panel_recovery_catalog.admit_catalog(c)
    intake_upgrade.lock_controls(c)
    sql(
        "SET LOCAL ROLE gmi_schema_owner;\n"
        + evaluation_inline_isolation.STORAGE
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
                "EXISTS (TABLE gmi.evaluation_panel_isolations) OR "
                "EXISTS (TABLE gmi.evaluation_panel_preview)"
            ).scalar_one()
            is not False
        ):
            raise ValueError("Existing panel requires separate verification.")
    changes = evaluation_panel_inline
    intent = evaluation_panel_intent
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            intent.CLAIM: changes.guard,
            intent.RENEW: changes.guard,
            intent.ACCEPT: changes.accept,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_panel_gates.PRIOR: changes.prior,
            evaluation_actions.RESERVE: changes.reserve,
            evaluation_admission.CONTROL: changes.holds,
            evaluation_lane.ENTER: changes.holds,
            continuation_upgrade._MONEY: changes.holds,
        },
    )
    permit = evaluation_inline_preview
    sql(
        ";\n".join(
            (
                changes.DEFINITION,
                evaluation_inline_shape.SHAPE,
                changes.STORAGE,
                permit.STORAGE,
                changes.link(),
                changes.custody(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                changes.references(),
                changes.read(),
                permit.gateway(),
                changes.startup(),
                evaluation_panel_phase.DEFINITION,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
            )
        ),
        execution_options=options,
    )
    if preview is not None:
        pins = {**asdict(preview), "old_seal": seal, "decision": decision}
        if c.execute(text(permit.INSERT), pins).rowcount != 1:
            raise ValueError("Execution preview was not installed.")
        sql("SET LOCAL ROLE gmi_auth_function_owner", execution_options=options)
        if c.execute(text("SELECT " + permit.ADMITTED), pins).scalar_one() is not True:
            raise ValueError("Unverified execution preview.")
    sql("RESET ROLE", execution_options=options)
