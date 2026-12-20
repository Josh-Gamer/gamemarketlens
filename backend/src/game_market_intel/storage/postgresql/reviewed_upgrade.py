"""SC137. Separate native acquisition proposals from their approval."""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    cited_catalog as prior,
)
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_reference_read,
    evaluation_sealed_sources,
    evaluation_source_review,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v137-source-review"


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def install(c: Connection) -> None:
    """Keep registration and execution closed. No direct runtime table grants."""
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
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    (checkpoint,) = _definitions(
        c,
        {
            evaluation_actions.CHECKPOINT: lambda old: (
                evaluation_source_review.checkpoint(
                    evaluation_sealed_sources.checkpoint(old)
                )
            )
        },
    )
    c.exec_driver_sql(
        ";\n".join(
            (
                evaluation_source_review.storage(),
                checkpoint,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *updated,
                evaluation_reference_read.gateway(),
                evaluation_sealed_sources.gateway(),
                evaluation_source_review.gateway(),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
