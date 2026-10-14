"""Manual-custody successor components on fresh fictional PostgreSQL only."""

import json
from copy import deepcopy

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    READ_SIGNATURE,
)
from game_market_intel.storage.postgresql.report_retention_install import (
    install_components,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from tools.verification import postgresql_foundation as pg
from tools.verification.automatic_plan_fixture import canonical
from tools.verification.native_identity_pg import snapshot_data


def install_and_validate(resources, finite, passed):
    admin, _, url, roles, *_ = resources
    prior = snapshot_data(admin)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as connection:
            original = body(connection, READ_SIGNATURE)
            connection.rollback()
            transaction = connection.begin()
            install_components(connection)
            assert body(connection, READ_SIGNATURE) != original
            transaction.rollback()
            assert body(connection, READ_SIGNATURE) == original
        assert snapshot_data(admin) == prior
        with migration.begin() as connection:
            install_components(connection)
    finally:
        migration.dispose()
    assert snapshot_data(admin) == prior
    passed.append("manual-retention component rollback preserves old schema and bytes")
    data = finite.model_dump(mode="json")
    data["version"] = "uniform-research-policy-v2"
    for key in ("profile_permission", "history_permission"):
        if data[key] is not None:
            data[key]["retention_until"] = None
    policy = UniformResearchPolicy.model_validate_json(json.dumps(data))
    validate = text("SELECT gmi.validate_uniform_research_policy(CAST(:p AS jsonb))")
    with admin.connect() as connection:
        for valid in (finite, policy):
            connection.execute(validate, dict(p=canonical(valid).decode("utf-8")))
            connection.rollback()
        for change in ("old-null", "missing", "infinity", "expired"):
            invalid = deepcopy(data)
            key = (
                "history_permission"
                if invalid["profile_permission"] is None
                else "profile_permission"
            )
            if change == "old-null":
                invalid["version"] = "uniform-research-policy-v1"
            elif change == "missing":
                del invalid[key]["retention_until"]
            elif change == "infinity":
                invalid[key]["retention_until"] = "infinity"
            else:
                invalid[key]["expires_at"] = "2000-01-01T00:00:00Z"
            try:
                connection.execute(validate, dict(p=json.dumps(invalid)))
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001", (change, error.orig.sqlstate)
            else:
                raise AssertionError(change + " custody was accepted")
            finally:
                connection.rollback()
    passed.append(
        "finite predecessor and explicit manual policy validate independently"
    )
    passed.append("missing, implicit, infinite or expired execution grants reject")
    return policy
