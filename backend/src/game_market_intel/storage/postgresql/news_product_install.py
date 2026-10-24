"""Install C components in one caller-owned, predecessor-admitted transaction."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import news_absence_publication as absence
from game_market_intel.storage.postgresql import news_execution_rules as rules
from game_market_intel.storage.postgresql import news_model_cost as news_cost
from game_market_intel.storage.postgresql import news_model_execution as news_execution
from game_market_intel.storage.postgresql import news_model_queue as news_queue
from game_market_intel.storage.postgresql import news_model_reconciliation as reconcile
from game_market_intel.storage.postgresql import news_source_schedule as news_source
from game_market_intel.storage.postgresql import (
    product_job_phase_collection as collection,
)
from game_market_intel.storage.postgresql.news_product_definitions import (
    NEWS_HELPERS,
    PHASE_HELPERS,
    TRANSFORMS,
)
from game_market_intel.storage.postgresql.news_product_foundation import (
    install as install_foundation,
)
from game_market_intel.storage.postgresql.news_runtime_interfaces import (
    install as install_interfaces,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

_OWNER = text(
    "SELECT pg_get_userbyid(p.proowner) FROM pg_proc p JOIN pg_namespace n "
    "ON n.oid=p.pronamespace WHERE n.nspname='gmi' AND p.proname||'('||"
    "replace(oidvectortypes(p.proargtypes),', ', ',')||')'=:signature"
)


def install_phases(connection: Connection) -> None:
    """Foundation must exist; grants remain a separate final installation step."""
    definitions: list[tuple[str, str]] = []
    for signature, transform in TRANSFORMS.items():
        owner = connection.scalar(_OWNER, dict(signature=signature))
        if owner not in {"gmi_schema_owner", "gmi_auth_function_owner"}:
            raise ValueError("C component predecessor owner differs.")
        definitions.append((str(owner), transform(body(connection, signature))))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in (
        rules.DDL,
        collection.DDL,
        news_source.DDL,
        absence.DDL,
        news_queue.DDL,
        news_cost.DDL,
        news_execution.DDL,
        reconcile.DDL,
    ):
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for guard in ("guard_model_queue()", "guard_model_risk_reservation()"):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{guard} TO gmi_schema_owner"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(news_cost.TRIGGERS))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for guard in ("guard_model_queue()", "guard_model_risk_reservation()"):
        connection.exec_driver_sql(
            f"REVOKE EXECUTE ON FUNCTION gmi.{guard} FROM gmi_schema_owner"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition in (*PHASE_HELPERS, *NEWS_HELPERS):
        connection.execute(text(definition))
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for owner, definition in definitions:
        connection.exec_driver_sql(f"SET LOCAL ROLE {owner}")
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")


def install_components(connection: Connection) -> None:
    """No policy activation; exact successor catalog is owned by the migration."""
    install_foundation(connection)
    install_phases(connection)
    install_interfaces(connection)
