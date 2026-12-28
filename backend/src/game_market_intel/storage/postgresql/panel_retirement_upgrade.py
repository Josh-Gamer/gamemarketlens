"""SC173. Withdraw the last executor without authorizing any new work."""

from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import (
    intake_upgrade as idle,
)
from game_market_intel.storage.postgresql import (
    panel_renewal_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    panel_retirement_capacity as capacity,
)
from game_market_intel.storage.postgresql import (
    panel_retirement_evidence as evidence,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.lookup_history import idle_guard
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.panel_retirement_scope import Withdrawal
from game_market_intel.storage.postgresql.panel_retirement_transfer import TRANSFER
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v173-panel-assessment"
_OPTIONS = {"no_parameters": True}
_PENDING = """OR EXISTS(SELECT FROM gmi.evaluation_holds h
              LEFT JOIN gmi.evaluation_results x USING(operation)
              WHERE x.operation IS NULL)"""
_STUDY = replace_once(
    idle_guard(STUDY_GUARD),
    _PENDING,
    """OR EXISTS(SELECT FROM gmi.evaluation_rosters WHERE stopped IS NULL)
    OR (SELECT count(*) FROM gmi.evaluation_holds h
        LEFT JOIN gmi.evaluation_results x USING(operation)
        WHERE x.operation IS NULL)<>6""",
)
_BEFORE = replace_once(
    QUIESCENT,
    "WHERE enabled OR active_count<>0",
    "WHERE enabled IS DISTINCT FROM false OR active_count IS DISTINCT FROM 1"
    " OR held_units IS DISTINCT FROM 255076000",
)

# Independently pinned by the controller. Count gaps before joining parents.
# Preserve both original sources and their order, including a closed ITAD turn.
SOURCES = """
WITH gaps AS (
    SELECT c.permit,c.sample,c.slot,c.issued,c.binding
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results x USING(permit)
    WHERE x.permit IS NULL
)
SELECT encode(sha256(convert_to(jsonb_agg(jsonb_build_array(
        q.permit,q.sample,q.slot,extract(epoch FROM q.issued),q.binding,
        w.study,w.approval,p.owner_id,p.seal,extract(epoch FROM p.withdrawn)
    ) ORDER BY q.slot)::text,'UTF8')),'hex')
FROM gaps q JOIN gmi.evaluation_source_windows w USING(sample)
JOIN gmi.evaluation_plans p USING(study)
WHERE w.owner_id=p.owner_id AND w.trial_id=p.trial_id
    AND w.stopped_at IS NOT NULL AND p.withdrawn<=clock_timestamp()
HAVING (SELECT count(*) FROM gaps)=2 AND count(DISTINCT q.permit)=2
    AND array_agg(q.slot::integer ORDER BY q.slot)=ARRAY[17,47]
"""


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def _require_closed(
    c: Connection, witness: Withdrawal, until: datetime, *, after: bool
) -> None:
    c.exec_driver_sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_auth_function_owner",
                "SET LOCAL timezone='UTC'",
                "SET LOCAL DateStyle='ISO, MDY'",
                "SET LOCAL jit=off",
                "SET LOCAL join_collapse_limit=4",
                "SET LOCAL from_collapse_limit=4",
                QUIESCENT if after else _BEFORE,
                BOUND_WORK,
                PRODUCTS_QUIESCENT,
                QUEUE_QUIESCENT,
            )
        ),
        execution_options=_OPTIONS,
    )
    checks = (
        _STUDY,
        ACTIVE,
        PENDING,
        idle._ORPHAN,
        idle._UNSETTLED,
        "current_setting('transaction_isolation')<>'read committed'",
        "pg_is_in_recovery()",
    )
    statement = "SELECT " + ", ".join(f"({guard})" for guard in checks)
    result = c.exec_driver_sql(statement, execution_options=_OPTIONS).one()
    if len(result) != len(checks) or any(v is not False for v in result):
        raise ValueError("Unsettled activity or unexpected writer.")
    if c.exec_driver_sql(SOURCES).scalar_one_or_none() != witness.sources:
        raise ValueError("Different outstanding sources.")
    if c.scalar(text("SELECT clock_timestamp()<:end"), {"end": until}) is not True:
        raise ValueError("Expired maintenance step.")


def _capacity(c: Connection, count: int) -> None:
    """Check the installed expression against the same quiescent journal."""
    if count not in (0, 6):
        raise ValueError("Unexpected journal count.")
    sql = f"""
    SELECT (SELECT count(*) FROM gmi.evaluation_panel_assessments)={count}
       AND (SELECT count(*) FROM gmi.evaluation_panel_isolations)={count}
       AND NOT EXISTS (SELECT FROM gmi.research_cost_control ctl
           WHERE ctl.enabled OR ctl.active_count<>0 OR ctl.held_units<>0
              OR ({capacity.exposure("ctl")}) IS DISTINCT FROM {count * UNIT})
       AND NOT has_schema_privilege(current_user,'gmi','CREATE')
       AND (SELECT count(*)=2 AND bool_and(r.relrowsecurity AND r.relforcerowsecurity
           AND has_table_privilege(current_user,r.oid,'SELECT')
           AND NOT has_table_privilege(current_user,r.oid,'DELETE')
           AND NOT has_table_privilege(current_user,r.oid,'TRUNCATE')
           AND NOT has_any_column_privilege(current_user,r.oid,'INSERT')
           AND NOT has_any_column_privilege(current_user,r.oid,'UPDATE'))
           FROM pg_catalog.pg_class r
           WHERE r.oid IN ('gmi.evaluation_panel_isolations'::regclass,
                           'gmi.evaluation_panel_assessments'::regclass))
    """
    if c.exec_driver_sql(sql).scalar_one() is not True:
        raise ValueError("Unverified exposure or journal access.")


def install(
    c: Connection,
    *,
    witness: Withdrawal | None = None,
    until: datetime | None = None,
) -> None:
    """Use one caller-owned transaction. Never retry here or bind a preview."""
    if not c.in_transaction() or c.in_nested_transaction():
        raise ValueError("Top-level migration transaction required.")
    if witness is not None or until is not None:
        if (
            type(witness) is not Withdrawal
            or type(until) is not datetime
            or until.tzinfo is not UTC
            or datetime.now(UTC) >= until
        ):
            raise ValueError("Missing or expired withdrawal authority.")
        witness.validate()

    sql = c.exec_driver_sql
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=_OPTIONS,
    )
    prior.admit_catalog(c)
    idle.lock_controls(c)
    if witness is None:
        idle.require_idle(c, closed_lookup=True)
        if (
            sql(
                "SELECT EXISTS (TABLE gmi.evaluation_panel_r2) OR "
                "EXISTS (TABLE gmi.evaluation_panel_isolations) OR "
                "EXISTS (TABLE gmi.evaluation_panel_assessments) OR "
                "EXISTS (TABLE gmi.evaluation_panel_preview)"
            ).scalar_one()
            is not False
        ):
            raise ValueError("An existing study requires independent authorization.")
    elif until is not None:
        _require_closed(c, witness, until, after=False)

    sql(evidence.STORAGE, execution_options=_OPTIONS)
    if witness is not None and until is not None:
        c.execute(text(evidence.BIND), {**asdict(witness), "until_utc": until})
        sql(TRANSFER, execution_options=_OPTIONS)
        _require_closed(c, witness, until, after=True)

    sql("SET LOCAL ROLE gmi_auth_function_owner")
    _capacity(c, 0 if witness is None else 6)
    marker = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )
    gateway = capacity.definitions(c, internal=False)
    sql("SET LOCAL ROLE gmi_schema_owner")
    internal = capacity.definitions(c, internal=True)
    sql(
        ";\n".join(
            (
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                *marker,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
            )
        ),
        execution_options=_OPTIONS,
    )
    _capacity(c, 0 if witness is None else 6)
    if witness is not None and until is not None:
        _require_closed(c, witness, until, after=True)
    sql("RESET ROLE")
