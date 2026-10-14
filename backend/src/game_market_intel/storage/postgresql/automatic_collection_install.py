"""Candidate target installation; no migration, policy seed or live enablement."""

# Exact, reviewed predecessor SQL excerpts.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    automatic_collection_registration as registration,
)
from game_market_intel.storage.postgresql import automatic_collection_schema as schema
from game_market_intel.storage.postgresql.automatic_candidate_install import (
    install_components as install_candidates,
)
from game_market_intel.storage.postgresql.automatic_model_install import (
    install_components as install_models,
)
from game_market_intel.storage.postgresql.competition_collection_publication import (
    PUBLISH_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER_SIGNATURE,
)
from game_market_intel.storage.postgresql.competition_collection_store import SIGNATURE
from game_market_intel.storage.postgresql.competition_saved_read import (
    SIGNATURE as SAVED_READ_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_schema import (
    SIGNATURE as SOURCE_TURN_SIGNATURE,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def registration_body(previous: str) -> str:
    value = replace_once(
        previous,
        "    SELECT * INTO authority FROM gmi.competition_collection_control WHERE owner_user_id=p_owner;",
        """    IF EXISTS(SELECT 1 FROM gmi.automatic_research_plans
        WHERE owner_user_id=p_owner AND attempt_id=p_attempt) THEN
        SELECT p_owner,t.binding->'plan',t.receipts,true,1,clock_timestamp()
            INTO authority FROM gmi.automatic_collection_targets t
            WHERE t.owner_user_id=p_owner AND t.run_id=p_run AND t.attempt_id=p_attempt
                AND t.sha256=p_binding AND t.binding->>'original_report_id'=p_report
                AND t.binding->>'original_sha256'=p_original;
    ELSE
        SELECT * INTO authority FROM gmi.competition_collection_control WHERE owner_user_id=p_owner;
    END IF;""",
    )
    value = replace_once(
        value,
        """       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
           WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')""",
        """       OR gmi.automatic_collection_allowed(p_owner,p_attempt,p_run,p_plan) IS DISTINCT FROM true""",
    )
    value = replace_once(
        value,
        """    IF COALESCE(parent.state->'execution_budget','null'::jsonb)<>'null'::jsonb
       AND NOT EXISTS""",
        """    IF COALESCE(parent.state->'execution_budget','null'::jsonb)<>'null'::jsonb
       AND parent.state#>>'{execution_budget,version}' IS DISTINCT FROM 'automatic-product-v1'
       AND NOT EXISTS""",
    )
    return replace_once(
        value,
        "    required_end:=stamp+make_interval(secs=>source_seconds+510+CASE WHEN p_translation THEN 630 ELSE 0 END);",
        """    IF parent.state#>>'{execution_budget,version}'='automatic-product-v1' THEN
        PERFORM gmi.validate_automatic_product_state(parent.state);
        source_seconds:=(parent.state#>>'{execution_budget,profiles}')::integer*114
            +(parent.state#>>'{execution_budget,histories}')::integer*102;
    END IF;
    required_end:=stamp+make_interval(secs=>source_seconds+510+CASE WHEN p_translation THEN 630 ELSE 0 END);""",
    )


def authority_body(previous: str, *, indent: str) -> str:
    old = f"""OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
{indent}    WHERE owner_user_id=p_owner AND enabled AND plan=p_plan)
{indent}OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
{indent}    WHERE owner_user_id=p_owner AND enabled AND plan=p_plan->'model_plan')"""
    return replace_once(
        previous,
        old,
        "OR gmi.automatic_collection_allowed(p_owner,item.product_attempt_id,p_run,p_plan) IS DISTINCT FROM true",
    )


_BUDGET = """CASE WHEN EXISTS(SELECT 1 FROM gmi.automatic_collection_targets
            WHERE owner_user_id=p_owner AND run_id=p_run)
        THEN jsonb_build_object('automatic_budget',(SELECT state->'execution_budget'
            FROM gmi.daily_product_attempts
            WHERE owner_user_id=p_owner AND attempt_id=item.product_attempt_id))
        ELSE '{}'::jsonb END"""


def saved_read_body(previous: str) -> str:
    return replace_once(
        previous,
        "jsonb_build_object('version','competition-collection-run-v1'));",
        "jsonb_build_object('version','competition-collection-run-v1') || "
        + _BUDGET
        + ");",
    )


def command_body(previous: str) -> str:
    value = authority_body(previous, indent="                   ")
    return replace_once(
        value,
        "'version','competition-collection-run-v1');",
        "'version','competition-collection-run-v1') || " + _BUDGET + ";",
    )


def source_turn_body(previous: str) -> str:
    return replace_once(
        previous,
        """AND EXISTS(SELECT 1 FROM gmi.competition_collection_control a
                    WHERE a.owner_user_id=p_owner AND a.enabled AND a.plan=r.plan)""",
        """AND gmi.automatic_collection_allowed(p_owner,r.product_attempt_id,r.run_id,r.plan) IS TRUE""",
    )


def install_components(connection: Connection) -> None:
    """After request-plan components, within the caller's admitted transaction."""
    definitions = (
        schema.AUTHORITY,
        registration_body(body(connection, REGISTER_SIGNATURE)),
        command_body(body(connection, SIGNATURE)),
        saved_read_body(body(connection, SAVED_READ_SIGNATURE)),
        source_turn_body(body(connection, SOURCE_TURN_SIGNATURE)),
        authority_body(body(connection, PUBLISH_SIGNATURE), indent="       "),
        registration.REGISTER,
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.DDL)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    for signature in (schema.AUTHORITY_SIGNATURE, registration.SIGNATURE):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{registration.SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
    install_candidates(connection)
    install_models(connection)
