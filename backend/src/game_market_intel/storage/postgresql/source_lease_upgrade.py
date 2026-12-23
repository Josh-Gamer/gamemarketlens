"""SC151. Issue new source leases only on the approved second lane."""

from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
)
from game_market_intel.storage.postgresql import (
    evaluation_journal,
    intake_upgrade,
    lookup_retry_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v151-source-lease"


def _marker(sql: str) -> str:
    return replace_once(sql, lookup_retry_catalog.CONTRACT, CONTRACT)


def acquisition_lease(sql: str) -> str:
    """Keep the original acquisition predicate and the outer ticket deadline.

    Renewal passes through this same claim after fencing the old generation.
    No existing lease, first-dispatch clock or source turn is updated.
    """
    return replace_once(
        sql,
        "THEN interval '120 seconds'\n      ELSE interval '60 seconds' END);",
        f"""THEN CASE WHEN t.lane=2 AND EXISTS (
        SELECT FROM gmi.evaluation_tickets first_case
        JOIN gmi.evaluation_drafts proof ON proof.ticket=first_case.ticket
        WHERE first_case.study=t.study AND first_case.lane=1
          AND proof.sealed_pair AND proof.lookup_retry
          AND proof.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
    ) THEN interval '{LOOKUP_LEASE_SECONDS} seconds'
      ELSE interval '120 seconds' END
      ELSE interval '60 seconds' END);""",
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    lookup_retry_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(c, {evaluation_journal.CLAIM: acquisition_lease})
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
