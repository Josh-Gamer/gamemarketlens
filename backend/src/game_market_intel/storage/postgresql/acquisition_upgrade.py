"""SC139. New acquisition leases for admitted study transfers only."""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
)
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_journal,
    evaluation_native_fences,
    evaluation_prefix,
    evaluation_sealed_sources,
    evaluation_source_review,
    evaluation_supply,
    intake_upgrade,
    source_checkpoint,
    transfer_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v139-acquisition-lease"
ACQUISITION_LEASE_SECONDS = 120


def _marker(sql: str) -> str:
    return replace_once(sql, transfer_catalog.CONTRACT, CONTRACT)


def _transfer(study: str) -> str:
    """Both a sealed amendment and a committed transfer of this study."""
    return f"""EXISTS (
        SELECT FROM gmi.evaluation_transfers x
        JOIN gmi.evaluation_tickets first_lane ON first_lane.ticket=x.ticket
        JOIN gmi.evaluation_packets timing ON timing.study=first_lane.study
        WHERE first_lane.study={study} AND first_lane.lane=1
          AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
          AND convert_from(timing.packet,'UTF8')::jsonb
              #>'{{continuation,acquisition_seconds}}'='{TRANSFER_ACQUISITION_SECONDS}'::jsonb
    )"""


def _ordinary(sql: str) -> str:
    where = "AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release"
    return replace_once(
        sql,
        where,
        where
        + """
          AND convert_from(k.packet,'UTF8')::jsonb
              #>'{continuation,acquisition_seconds}' IS NULL""",
    )


def _age(sql: str, study: str, count: int = 1) -> str:
    """Change the clock length only, never its first-dispatch anchor."""
    prior = "interval '120 seconds'"
    if sql.count(prior) != count:
        raise ValueError("Unexpected predecessor acquisition clocks.")
    return sql.replace(
        prior,
        f"(CASE WHEN {_transfer(study)} THEN interval "
        f"'{TRANSFER_ACQUISITION_SECONDS} seconds' ELSE {prior} END)",
    )


def _task(sql: str) -> str:
    return _age(
        sql, "(SELECT a2.study FROM gmi.evaluation_tickets a2 WHERE a2.ticket=task)"
    )


def _review(sql: str) -> str:
    return _age(sql, "p_study")


def acquisition_lease(sql: str) -> str:
    """Only the new fence changes. Source age still begins at first dispatch."""
    return replace_once(
        sql,
        "expiry:=least(t.deadline,stamp+interval '60 seconds');",
        f"""expiry:=least(t.deadline,stamp+CASE WHEN t.lane>0
    AND {_transfer("t.study")} AND (
        (t.lane>1 AND gmi.evaluation_tip(task)=bound)
        OR EXISTS (
            SELECT FROM gmi.evaluation_entries j
            WHERE j.ticket=task AND j.head=gmi.evaluation_tip(task)
              AND ((t.lane=1 AND j.kind='collection' AND j.position=0)
                OR (t.lane>1 AND j.kind='response' AND j.position=2))
        )
    ) THEN interval '{ACQUISITION_LEASE_SECONDS} seconds'
      ELSE interval '60 seconds' END);""",
    )


def install(c: Connection) -> None:
    """No lease rows, grants or ticket deadlines are changed by the upgrade."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    transfer_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_prefix.ENDORSE: _ordinary,
            evaluation_sealed_sources.SEALED: _review,
            evaluation_source_review.PROPOSE: _review,
            evaluation_source_review.ENDORSE: lambda sql: _age(sql, "p_study", 2),
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_journal.CLAIM: acquisition_lease,
            evaluation_supply.TURN: _task,
            evaluation_actions.CHECKPOINT: _task,
            source_checkpoint.ACCESS: _task,
            evaluation_native_fences.FENCE: lambda sql: _age(sql, "study_id"),
        },
    )
    sql(
        ";\n".join(
            (
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
