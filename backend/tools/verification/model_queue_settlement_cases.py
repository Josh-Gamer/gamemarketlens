"""Probe the actual queue trigger through a restricted synthetic migration role."""

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data


def verify_fenced(resources, kind, operation):
    admin, runtime, url, roles, *_ = resources
    table, identity, reopen = {
        "research": ("research_cost_operations", "operation_id", "closed=false"),
        "translation": (
            "report_translation_attempts",
            "attempt_id",
            "progress='dispatched'",
        ),
        "strategy": ("strategy_attempts", "run_id", "state='running'"),
    }[kind]
    for engine in (runtime.authenticated_engine, runtime.operator_engine):
        with engine.connect() as c:
            for right in ("INSERT", "UPDATE", "DELETE"):
                assert (
                    c.scalar(
                        text(
                            "SELECT has_table_privilege(current_user,"
                            "'gmi.model_cost_recoveries',:right)"
                        ),
                        {"right": right},
                    )
                    is False
                )
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    before = snapshot_data(admin)
    try:
        for assignment in ("slot_released=slot_released", reopen):
            try:
                with migration.begin() as c:
                    assert (
                        c.scalar(
                            text(
                                "SELECT pg_has_role(session_user,"
                                "'gmi_operator_runtime','member')"
                            )
                        )
                        is False
                    )
                    c.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
                    c.execute(
                        text(
                            f"UPDATE gmi.{table} SET {assignment} WHERE {identity}=:o"
                        ),
                        {"o": operation},
                    )
            except DBAPIError as error:
                assert "Model queue execution expired." in str(error.orig)
            else:
                raise AssertionError("Expired execution accepted an unrelated update.")
    finally:
        migration.dispose()
    assert snapshot_data(admin) == before
