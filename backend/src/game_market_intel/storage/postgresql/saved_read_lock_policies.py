"""Split three reader RLS checks by command without altering write predicates."""

from sqlalchemy.engine import Connection

_TABLES = (
    ("automatic_reports", "password_business_access", "RESTRICTIVE"),
    ("automatic_report_artifacts", "password_business_access", "RESTRICTIVE"),
    ("daily_product_attempts", "daily_product_attempts_owned", "PERMISSIVE"),
)


def install(connection: Connection) -> None:
    """The caller has admitted the exact predecessor and closed active work."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for table, name, mode in _TABLES:
        owner = (
            "owner_user_id=NULLIF(current_setting("
            "'app.current_user_id',true),'')::uuid AND "
            if table == "daily_product_attempts"
            else ""
        )
        read = owner + "gmi.password_saved_read_guard(owner_user_id)"
        write = owner + "gmi.password_business_guard(owner_user_id)"
        connection.exec_driver_sql(f"DROP POLICY {name} ON gmi.{table}")
        connection.exec_driver_sql(
            f"CREATE POLICY {name} ON gmi.{table} AS {mode} FOR SELECT "
            f"TO gmi_authenticated_runtime USING ({read})"
        )
        connection.exec_driver_sql(
            f"CREATE POLICY {name}_insert ON gmi.{table} AS {mode} FOR INSERT "
            f"TO gmi_authenticated_runtime WITH CHECK ({write})"
        )
        connection.exec_driver_sql(
            f"CREATE POLICY {name}_update ON gmi.{table} AS {mode} FOR UPDATE "
            f"TO gmi_authenticated_runtime USING ({write}) WITH CHECK ({write})"
        )
        connection.exec_driver_sql(
            f"CREATE POLICY {name}_delete ON gmi.{table} AS {mode} FOR DELETE "
            f"TO gmi_authenticated_runtime USING ({write})"
        )
