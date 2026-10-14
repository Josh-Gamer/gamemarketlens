"""Candidate phase component; a frozen successor is still required for adoption."""

# Reviewed, count-checked predecessor SQL excerpts.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import automatic_candidate_append as append
from game_market_intel.storage.postgresql import automatic_candidate_schema as schema
from game_market_intel.storage.postgresql.automatic_collection_schema import (
    AUTHORITY_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def authority_body(previous: str) -> str:
    return replace_once(
        previous,
        "            AND t.binding->'plan'=p_plan AND t.binding->>'execution_sha256'=execution.sha256",
        """            AND COALESCE((SELECT binding->'plan' FROM gmi.automatic_collection_candidates
                WHERE owner_user_id=p_owner AND run_id=p_run),t.binding->'plan')=p_plan
            AND t.binding->>'execution_sha256'=execution.sha256
            AND NOT EXISTS(SELECT 1 FROM gmi.automatic_collection_candidates c
                WHERE c.owner_user_id=p_owner AND c.run_id=p_run AND c.discovery_sha256 IS NOT NULL
                    AND NOT EXISTS(SELECT 1 FROM gmi.automatic_collection_discovery d
                        WHERE d.owner_user_id=p_owner AND d.run_id=p_run
                            AND d.sha256=c.discovery_bytes_sha256
                            AND d.sha256=encode(sha256(d.content),'hex')
                            AND d.retention_until>statement_timestamp()))""",
    )


def publication_body(previous: str) -> str:
    if "Automatic publication discovery differs." in previous:
        raise ValueError("Automatic publication is already installed.")
    return replace_once(
        previous,
        "    collected:=(document->>'collected_at')::timestamptz;",
        """    IF EXISTS(SELECT 1 FROM gmi.automatic_collection_targets
        WHERE owner_user_id=p_owner AND run_id=p_run)
        AND NOT EXISTS(SELECT 1 FROM gmi.automatic_collection_candidates c
            WHERE c.owner_user_id=p_owner AND c.run_id=p_run AND c.sha256=p_binding
                AND CASE WHEN c.discovery_sha256 IS NULL
                    THEN document->>'discovery' IS NULL
                    ELSE EXISTS(SELECT 1 FROM gmi.automatic_collection_discovery d
                        WHERE d.owner_user_id=p_owner AND d.run_id=p_run
                            AND d.sha256=c.discovery_bytes_sha256
                            AND d.sha256=encode(sha256(d.content),'hex')
                            AND d.retention_until>stamp
                            AND document->'discovery'=convert_from(d.content,'UTF8')::jsonb) END)
    THEN RAISE EXCEPTION 'Automatic publication discovery differs.'; END IF;
    collected:=(document->>'collected_at')::timestamptz;""",
    )


def retirement_body(previous: str) -> str:
    if "DELETE FROM gmi.automatic_collection_discovery" in previous:
        raise ValueError("Automatic discovery retirement is already installed.")
    value = replace_once(
        previous,
        "                    AND a.owner_user_id=i.owner_user_id AND a.run_id=i.run_id;",
        """                    AND a.owner_user_id=i.owner_user_id AND a.run_id=i.run_id;
            DELETE FROM gmi.automatic_collection_discovery d USING gmi.automatic_collection_targets t
                WHERE t.owner_user_id=NEW.owner_user_id AND t.binding->>'original_report_id'=NEW.report_id
                    AND d.owner_user_id=t.owner_user_id AND d.run_id=t.run_id;""",
    )
    return replace_once(
        value,
        "            DELETE FROM gmi.competition_collection_artifacts WHERE owner_user_id=NEW.user_id;",
        """            DELETE FROM gmi.competition_collection_artifacts WHERE owner_user_id=NEW.user_id;
            DELETE FROM gmi.automatic_collection_discovery WHERE owner_user_id=NEW.user_id;""",
    )


def install_components(connection: Connection) -> None:
    """After target installation in the same admitted caller-owned transaction."""
    definitions = (
        authority_body(body(connection, AUTHORITY_SIGNATURE)),
        publication_body(body(connection, PUBLISH_SIGNATURE)),
        retirement_body(body(connection, "retire_competition_collection_bytes()")),
        schema.READ,
        append.APPEND,
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.DDL)
    for statement in schema.security_statements():
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    for signature in (schema.READ_SIGNATURE, append.SIGNATURE):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
