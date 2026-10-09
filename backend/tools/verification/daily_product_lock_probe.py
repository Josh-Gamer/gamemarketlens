"""Negative controls for the native model-IO lock probe; no paid operation."""

from __future__ import annotations

from sqlalchemy.exc import DBAPIError

from tools.verification.daily_product_pipeline_wire import ProductWire


def verify_model_lock_probe(admin):
    wire = ProductWire(admin, [])
    cases = []
    for label, query in (
        ("configuration", "SELECT pg_advisory_xact_lock(18413,14)"),
        ("fees", "SELECT 1 FROM gmi.research_cost_control FOR UPDATE"),
    ):
        with admin.begin() as holder:
            holder.exec_driver_sql(query)
            try:
                wire._assert_database_available()
            except DBAPIError as error:
                assert error.orig.sqlstate == "55P03", type(error.orig).__name__
            else:
                raise AssertionError("Model IO probe ignored a retained lock.")
        wire._assert_database_available()
        cases.append(label)
    assert not wire.observations and not wire.requests
    return {"retained_locks_rejected": cases, "released_locks_accepted": True}
