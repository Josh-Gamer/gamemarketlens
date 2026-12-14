"""SC127. Retain validated projections without reopening any study."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_supply,
    source_checkpoint,
)
from game_market_intel.storage.postgresql import evaluation_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.evaluation_schedule import groups
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v127-source-checkpoints"


def _missing(subject: str) -> str:
    return f"""EXISTS (
        SELECT FROM gmi.evaluation_source_calls c
        JOIN (VALUES {groups()}) g(a,b,s,n) ON c.slot BETWEEN g.a AND g.b
        WHERE c.sample={subject} AND NOT EXISTS (
            SELECT FROM gmi.evaluation_projections d
            WHERE d.sample=c.sample AND d.ticket=task AND d.slot=g.a
              AND d.binding=c.binding AND d.checksum=sha256(d.content)))"""


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
    if sql(
        """
        SELECT EXISTS(SELECT FROM gmi.evaluation_plans WHERE withdrawn IS NULL)
          OR EXISTS(SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
          OR EXISTS(SELECT FROM gmi.evaluation_source_windows WHERE stopped_at IS NULL)
          OR EXISTS(SELECT FROM gmi.evaluation_source_calls c
                    LEFT JOIN gmi.evaluation_source_results x USING(permit)
                    WHERE x.permit IS NULL OR NOT x.complete OR x.cost_nano<>0)
          OR EXISTS(SELECT FROM gmi.evaluation_holds h
                    LEFT JOIN gmi.evaluation_results x USING(operation)
                    WHERE x.operation IS NULL)
        """
    ).scalar_one():
        raise ValueError("Open study, incomplete source or unsettled charge.")
    markers = [
        replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
        for sig in (*PASSWORD_HELPERS, "security_contract_version()")
    ]
    turn = replace_once(
        body(c, evaluation_supply.TURN),
        "IF parent IS NULL OR parent<=clock_timestamp()",
        f"""IF {_missing("subject")}
           OR EXISTS (SELECT FROM gmi.evaluation_source_calls c
                      WHERE c.sample=subject AND (c.slot>16)=(first_pos>16)
                        AND c.issued<=clock_timestamp()-interval '120 seconds')
           OR parent IS NULL OR parent<=clock_timestamp()""",
    )
    mark = replace_once(
        body(c, evaluation_actions.CHECKPOINT),
        "IF tag IN ('collection','strategy') THEN",
        f"""IF tag IN ('collection','strategy') THEN
        IF {_missing("target_id")}
        THEN RAISE EXCEPTION 'Missing structured source evidence'; END IF;""",
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in (source_checkpoint.storage(), turn, mark):
        sql(definition, execution_options={"no_parameters": True})
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (source_checkpoint.gateway(), *markers):
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
