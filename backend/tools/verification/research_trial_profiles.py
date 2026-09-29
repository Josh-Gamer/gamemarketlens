"""Restricted startup consumers must admit both exact security profiles."""

from psycopg.rows import dict_row
from sqlalchemy import text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.account_disablement import _password_catalog
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.research_trial_catalog import (
    admit_trial_catalog,
)


def verify(resources, profile):
    admin, runtime, _, _, receiver, checker, _ = resources
    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        assert admit_application_database(engine, category) == profile
    admit_password_receiver(receiver)
    admit_revalidation_principal(checker)
    proxy = runtime.operator_engine.raw_connection()
    connection = proxy.driver_connection
    prior_row_factory = connection.row_factory
    connection.row_factory = dict_row
    try:
        _password_catalog(connection, profile)
    finally:
        connection.rollback()
        connection.row_factory = prior_row_factory
        proxy.close()
    if profile == "gml-security-v2-trial":
        with admin.connect() as connection:
            admit_trial_catalog(connection)
            connection.execute(text("GRANT SELECT ON gmi.research_trials TO PUBLIC"))
            try:
                admit_trial_catalog(connection)
            except ValueError:
                pass
            else:
                raise AssertionError("Expanded table access was admitted.")
            connection.rollback()
            admit_trial_catalog(connection)
    print(
        profile + ": application, password, operator and catalog consumers PASS",
        flush=True,
    )
