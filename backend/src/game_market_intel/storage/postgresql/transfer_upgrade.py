"""SC138. Reference a closed acquisition without a second paid claim."""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    evaluation_budget,
    evaluation_cited,
    evaluation_prefix,
    evaluation_reference_read,
    evaluation_sealed_sources,
    evaluation_source_review,
    evaluation_transfer,
    intake_upgrade,
    reviewed_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v138-study-transfer"


def _marker(sql: str) -> str:
    return replace_once(sql, reviewed_catalog.CONTRACT, CONTRACT)


def install(c: Connection) -> None:
    """The migration creates no transfer, mandate, permit or new principal."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    reviewed_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    routes = (
        evaluation_reference_read.REFERENCE,
        evaluation_cited.CITED,
        evaluation_sealed_sources.SEALED,
        evaluation_source_review.PROPOSE,
        evaluation_source_review.READ,
        evaluation_source_review.ENDORSE,
    )
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            **dict.fromkeys(routes, evaluation_transfer.join),
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_budget.WITHIN: evaluation_transfer.join,
            evaluation_prefix.CREDIT: evaluation_transfer.resolve,
        },
    )
    sql(
        ";\n".join(
            (
                evaluation_transfer.storage(),
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                evaluation_transfer.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
