"""SC172. Isolate one executor. Leave the five amounts for separate review."""

import re
from dataclasses import asdict, dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_risk_inventory,
    administration_risk_review,
    continuation_upgrade,
    evaluation_actions,
    evaluation_admission,
    evaluation_lane,
    evaluation_panel_assessment,
    evaluation_panel_gates,
    evaluation_panel_intent,
    evaluation_panel_relay,
    evaluation_panel_renewal,
    evaluation_renewal_isolation,
    evaluation_renewal_preview,
    intake_upgrade,
    panel_blocks_catalog,
    panel_renewal_capacity,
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
    Preview as BlocksPreview,
)
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v172-panel-renewal"


@dataclass(frozen=True, slots=True, repr=False)
class Preview(BlocksPreview):
    fingerprint: str
    reader: str

    def validate(self, old_seal: str, decision: str) -> None:
        BlocksPreview.validate(self, old_seal, decision)
        if (
            any(
                type(pin) is not str
                or not re.fullmatch("[a-f0-9]{64}", pin)
                or pin == "0" * 64
                for pin in (self.fingerprint, self.reader)
            )
            or self.fingerprint == self.reader
            or {self.fingerprint, self.reader}
            & {
                self.seal,
                old_seal,
                decision,
                self.history,
                self.projection,
                self.ledger,
            }
        ):
            raise ValueError("Invalid custody pins.")


def _marker(sql: str) -> str:
    return replace_once(sql, panel_blocks_catalog.CONTRACT, CONTRACT)


def _closed(c: Connection, seal: str, decision: str) -> None:
    """Authenticate the isolation made here, never a past transaction's row."""
    evaluation_renewal_isolation.isolate(c, seal, decision)
    proof = text("""SELECT EXISTS (SELECT FROM gmi.evaluation_panel_isolations latest
        WHERE latest.singleton=5 AND latest.xmin=pg_current_xact_id_if_assigned()::xid
          AND latest.seal=:seal AND latest.decision_pin=:decision)""")
    if c.execute(proof, {"seal": seal, "decision": decision}).scalar_one() is not True:
        raise ValueError("Missing current prior execution isolation.")
    require_closed(c)


def _held_guard() -> str:
    """Re-run the original five-hold proof in both maintenance transactions.

    After installation the application requires the post-assessment proof,
    which must reject the five still-held entries. Never ask that gate to
    certify an untransferred account or expose a second application route.
    """
    source = evaluation_renewal_isolation.STORAGE
    if source.count("$isolated$") != 2:
        raise ValueError("Ambiguous historical balance proof.")
    proof = source.split("$isolated$")[1].strip()
    for i, field in enumerate(("owner_id", "study", "ticket"), 1):
        proof = proof.replace(f"${i}", f"held_origin.{field}")
    return replace_once(
        evaluation_renewal_isolation.STUDY_GUARD,
        """FROM gmi.evaluation_panel_isolations i
        WHERE i.singleton=1
          AND gmi.evaluation_panel_isolated(i.owner_id,i.study,i.ticket) IS TRUE""",
        f"""FROM gmi.evaluation_panel_isolations held_origin
        WHERE held_origin.singleton=1 AND ({proof}) IS TRUE""",
    )


class HeldProofRejected(ValueError):
    """The same five original holds were not proven in the locked snapshot."""


def require_closed(c: Connection) -> None:
    """Check the original holds and every other stop condition together."""
    c.exec_driver_sql(
        "SET LOCAL timezone='UTC'; SET LOCAL jit=off; "
        "SET LOCAL join_collapse_limit=4; SET LOCAL from_collapse_limit=4; "
        + ";\n".join((QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT)),
        execution_options={"no_parameters": True},
    )
    checks = (
        _held_guard(),
        ACTIVE,
        PENDING,
        intake_upgrade._ORPHAN,
        intake_upgrade._UNSETTLED,
        "current_setting('transaction_isolation')<>'read committed'",
    )
    sql = "SELECT " + ", ".join(f"({guard})" for guard in checks)
    observed = c.exec_driver_sql(sql, execution_options={"no_parameters": True}).one()
    if len(observed) != len(checks) or any(
        value is not False for value in observed[1:]
    ):
        raise ValueError("Changed historical panel or outstanding work.")
    if observed[0] is not False:
        if observed[0] is True:
            raise HeldProofRejected("Changed original exposure proof.")
        raise ValueError("Unconfirmed original exposure proof.")


def install(
    c: Connection,
    *,
    seal: str | None = None,
    decision: str | None = None,
    preview: Preview | None = None,
) -> None:
    """Upgrade under lock. A fresh database has no execution or preview grant."""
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
    panel_blocks_catalog.admit_catalog(c)
    intake_upgrade.lock_controls(c)
    sql(
        "SET LOCAL ROLE gmi_schema_owner;\n"
        + evaluation_renewal_isolation.STORAGE
        + evaluation_panel_assessment.STORAGE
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
    changes = evaluation_panel_renewal
    intent = evaluation_panel_intent
    capacity = panel_renewal_capacity.definitions(c)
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
            continuation_upgrade._MONEY: lambda sql: panel_renewal_capacity.confirm(
                changes.holds(sql)
            ),
        },
    )
    permit = evaluation_renewal_preview
    sql(
        ";\n".join(
            (
                changes.DEFINITION,
                changes.STORAGE,
                permit.STORAGE,
                evaluation_panel_relay.STORAGE,
                changes.link(),
                changes.custody(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                *capacity,
                administration_risk_inventory.READ_172,
                administration_risk_review.APPLY_172,
                evaluation_panel_relay.SEND,
                evaluation_panel_relay.CONSUME,
                changes.references(),
                changes.read(),
                permit.gateway(),
                changes.startup(),
                permit.phase(),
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
        if c.execute(text(evaluation_panel_relay.INSERT), pins).rowcount != 1:
            raise ValueError("Missing one-use failure binding.")
        sql("SET LOCAL ROLE gmi_auth_function_owner", execution_options=options)
        if c.execute(text("SELECT " + permit.ADMITTED), pins).scalar_one() is not True:
            raise ValueError("Unverified execution preview.")
    # Until separate assessment, the application must reject both preview
    # and execution. Preserve the before image through the isolation proof.
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    sql(evaluation_renewal_isolation.POST_ASSESSMENT_SQL, execution_options=options)
    sql("RESET ROLE", execution_options=options)
