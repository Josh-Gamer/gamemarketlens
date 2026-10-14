"""Candidate successor components for manual report-bound snapshot retention.

No existing policy, plan, artifact, expiry or security contract version is changed.
Production admission requires a separately frozen successor catalog/migration.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import report_retention_rules as rules
from game_market_intel.storage.postgresql.automatic_candidate_append import (
    SIGNATURE as APPEND,
)
from game_market_intel.storage.postgresql.automatic_collection_registration import (
    SIGNATURE as REGISTER,
)
from game_market_intel.storage.postgresql.automatic_collection_schema import (
    AUTHORITY_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH_SIGNATURE,
    READ_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_store import (
    SIGNATURE as COMMAND,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

# The predecessor is exact-admitted by the caller before these transformations.
# Role/table privileges and report/account retirement triggers stay unchanged.
DDL = """
ALTER TABLE gmi.competition_collection_artifacts
    ALTER COLUMN retention_until DROP NOT NULL;
ALTER TABLE gmi.automatic_collection_discovery
    ALTER COLUMN retention_until DROP NOT NULL;
ALTER TABLE gmi.automatic_collection_discovery ADD CONSTRAINT discovery_manual_use
    CHECK(retention_until IS NOT NULL OR (
        convert_from(content,'UTF8')::jsonb#>>'{use,version}' IS NOT DISTINCT FROM
            'strategic-igdb-profile-use-v2'
        AND convert_from(content,'UTF8')::jsonb#>'{use,retention_until}' IS NOT DISTINCT FROM 'null'::jsonb));
DO $version_constraint$
DECLARE item record; matches integer:=0;
BEGIN
    FOR item IN SELECT conname,pg_get_constraintdef(oid) AS definition
        FROM pg_constraint WHERE conrelid='gmi.competition_collection_runs'::regclass
            AND contype='c' LOOP
        IF item.definition LIKE '%strategic-competition-plan-v2%' THEN
            matches:=matches+1;
            EXECUTE format('ALTER TABLE gmi.competition_collection_runs DROP CONSTRAINT %I',
                item.conname);
        END IF;
    END LOOP;
    IF matches<>1 THEN RAISE EXCEPTION 'Collection plan constraint differs.'; END IF;
END;
$version_constraint$;
ALTER TABLE gmi.competition_collection_runs ADD CONSTRAINT collection_plan_version
    CHECK(COALESCE(plan->>'version','') IN (
        'strategic-competition-plan-v2','strategic-competition-plan-v3'));
"""  # noqa: E501


def install_components(connection: Connection) -> None:
    """Caller owns predecessor admission, quiescence and atomic rollback."""
    definitions = (
        rules.collection_validator(
            body(connection, "validate_competition_plan(jsonb)")
        ),
        rules.uniform_validator(
            body(connection, "validate_uniform_research_policy(jsonb)")
        ),
        rules.source_command(body(connection, COMMAND)),
        rules.automatic_registration(body(connection, REGISTER)),
        rules.candidate_append(body(connection, APPEND)),
        rules.publication(body(connection, PUBLISH_SIGNATURE)),
        rules.saved_read(body(connection, READ_SIGNATURE)),
        rules.automatic_authority(body(connection, AUTHORITY_SIGNATURE)),
        rules.plan_version(
            body(connection, "read_competition_product_authority(uuid)"),
            "catalog.plan->>'version'",
        ),
        rules.plan_version(
            body(connection, "competition_product_budget_guard()"),
            "catalog.plan->>'version'",
        ),
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(DDL))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
