"""SC44 to SC45: bounded evidence refusals and truthful saved-output notices."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_product_outcome_backfill as history,
)
from game_market_intel.storage.postgresql import (
    product_evidence_refusal_schema as refusal,
)
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    admit_freshness_catalog,
)
from game_market_intel.storage.postgresql.administration_product_outcome_schema import (
    FUNCTIONS,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_outcome_catalog import CONTRACT
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

_OWNER = text(
    "SELECT pg_get_userbyid(p.proowner) FROM pg_proc p JOIN pg_namespace n "
    "ON n.oid=p.pronamespace WHERE n.nspname='gmi' AND p.proname||'('||"
    "replace(oidvectortypes(p.proargtypes),', ', ',')||')'=:signature"
)


def install(connection: Connection) -> None:
    """Caller owns commit and successor admission; preserve data and existing ACLs."""
    admit_freshness_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    helpers = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    immutable_owner = connection.scalar(
        _OWNER, dict(signature=refusal.IMMUTABLE_SIGNATURE)
    )
    if immutable_owner not in {"gmi_schema_owner", "gmi_auth_function_owner"}:
        raise ValueError("Product immutable predecessor owner differs.")
    immutable = refusal.immutable_body(body(connection, refusal.IMMUTABLE_SIGNATURE))
    for signature, _ in FUNCTIONS:
        if connection.scalar(_OWNER, dict(signature=signature)) != (
            "gmi_operator_function_owner"
        ):
            raise ValueError("Management projection predecessor owner differs.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "GRANT CREATE ON SCHEMA gmi TO "
        "gmi_operator_function_owner,gmi_auth_function_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(refusal.REQUIRE))
    connection.exec_driver_sql(
        f"REVOKE ALL ON FUNCTION gmi.{refusal.REQUIRE_SIGNATURE} FROM PUBLIC"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{refusal.REQUIRE_SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    for definition in helpers:
        connection.execute(text(definition))
    connection.exec_driver_sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    connection.exec_driver_sql(f"SET LOCAL ROLE {immutable_owner}")
    connection.execute(text(immutable))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(refusal.TRIGGER))
    connection.execute(text(refusal.EVENT_CONSTRAINT))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_function_owner")
    for _, definition in FUNCTIONS:
        connection.exec_driver_sql(definition)
    history.correct_history(connection)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM "
        "gmi_operator_function_owner,gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
