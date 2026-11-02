"""Atomic inactive mixed-event components; the final migration is not adopted.

The caller owns the transaction. Exact SC46 admission precedes all changes.
No account, policy, provider limit, old retention date or cost row is changed.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    event_product_definitions as definitions,
)
from game_market_intel.storage.postgresql import (
    official_web_budget_admission as assessed,
)
from game_market_intel.storage.postgresql import (
    official_web_plan_rules as plans,
)
from game_market_intel.storage.postgresql import (
    product_job_commercial_inventory as prior,
)
from game_market_intel.storage.postgresql.administration_upgrade import QUIESCENT
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    admit_commercial_catalog,
)
from game_market_intel.storage.postgresql.event_product_transforms import (
    TRANSFORMS,
    exact_source,
    installed_successor,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

_OWNER = text(
    "SELECT pg_get_userbyid(p.proowner) FROM pg_proc p "
    "WHERE p.oid=to_regprocedure(:signature)"
)
FUNCTION_TRANSFORMS = {
    **TRANSFORMS,
    plans.INVENTORY_SIGNATURE: exact_source(prior.INVENTORY, plans.INVENTORY),
}


def install_components(connection: Connection) -> None:
    """Preserve inherited ACLs and reject missing, drifted or active predecessors."""
    admit_commercial_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    replacements: list[tuple[str, str]] = []
    for signature, transform in FUNCTION_TRANSFORMS.items():
        owner = connection.scalar(_OWNER, {"signature": "gmi." + signature})
        allowed_owners = (
            {assessed.ADMISSION_OWNER}
            if signature in {assessed.ADMISSION_SIGNATURE, assessed.ALLOWANCE_SIGNATURE}
            else {"gmi_schema_owner", "gmi_auth_function_owner"}
        )
        if owner not in allowed_owners:
            raise ValueError("Event predecessor owner differs: " + signature)
        try:
            successor = installed_successor(body(connection, signature), transform)
        except ValueError as error:
            raise ValueError("Event predecessor differs: " + signature) from error
        replacements.append((str(owner), successor))
    signatures = tuple(signature for signature, _ in definitions.FUNCTIONS)
    if (
        len(set(signatures)) != len(signatures)
        or set(signatures) & FUNCTION_TRANSFORMS.keys()
    ):
        raise ValueError("Event function inventory overlaps.")
    runtime = set(definitions.RUNTIME_SIGNATURES)
    operators = set(definitions.OPERATOR_SIGNATURES)
    if not runtime | operators <= set(signatures) or runtime & operators:
        raise ValueError("Event runtime or operator inventory differs.")
    for signature in signatures:
        if connection.scalar(_OWNER, {"signature": "gmi." + signature}) is not None:
            raise ValueError("Event new function already exists: " + signature)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in definitions.DDL:
        connection.execute(text(definition))
    for module in definitions.SCHEMA_MODULES:
        for statement in module.security_statements():
            if " ON FUNCTION " not in statement and not statement.startswith(
                ("ALTER FUNCTION ", "CREATE TRIGGER ")
            ):
                connection.execute(text(statement))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition in definitions.FUNCTIONS:
        connection.execute(text(definition))
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for table in ("research_cost_control", "research_cost_owners"):
        connection.exec_driver_sql(
            f"GRANT SELECT(assessed_units) ON gmi.{table} TO {assessed.ADMISSION_OWNER}"
        )
    connection.exec_driver_sql(
        f"GRANT CREATE ON SCHEMA gmi TO {assessed.ADMISSION_OWNER}"
    )
    for owner, successor in replacements:
        connection.exec_driver_sql(f"SET LOCAL ROLE {owner}")
        connection.execute(text(successor))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in definitions.TRIGGER_FUNCTIONS:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in definitions.TRIGGERS:
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in definitions.TRIGGER_FUNCTIONS:
        connection.exec_driver_sql(
            f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner"
        )
    for signature in definitions.RUNTIME_SIGNATURES:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    for signature in definitions.OPERATOR_SIGNATURES:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql(
        f"REVOKE CREATE ON SCHEMA gmi FROM {assessed.ADMISSION_OWNER}"
    )
    connection.exec_driver_sql("RESET ROLE")
