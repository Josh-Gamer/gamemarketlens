"""Admit a single bounded ITAD turn from a waiting library price update."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def extend_schedule(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("ALTER TABLE gmi.source_turns DROP CONSTRAINT source_turns_purpose_check")
    sql(
        "ALTER TABLE gmi.source_turns ADD CONSTRAINT source_turns_purpose_check "
        "CHECK(purpose IN ('search','prepare','report') OR "
        "(purpose='price_refresh' AND provider='itad' AND step='primary'))"
    )
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    parent = body(connection, "source_parent_deadline(uuid,uuid,text)")
    anchor = "    ELSIF p_purpose IN ('search','prepare') THEN"
    parent = replace_once(
        parent,
        anchor,
        """    ELSIF p_purpose='price_refresh' THEN
        SELECT least(p.valid_until,p.keep_until) INTO end_at FROM gmi.price_refresh p
        WHERE p.op=p_operation AND p.owner_id=p_owner AND p.session_id=session_value
          AND NOT p.revoked AND p.state='waiting' AND p.request_key IS NOT NULL;
"""
        + anchor,
    )
    command = body(
        connection, "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)"
    )
    command = replace_once(
        command,
        "p_purpose NOT IN ('search','prepare','report')",
        "p_purpose NOT IN ('search','prepare','report','price_refresh')",
    )
    command = replace_once(
        command,
        "       OR p_step IS NULL THEN",
        """       OR (p_purpose='price_refresh' AND
             (p_provider IS DISTINCT FROM 'itad' OR p_step IS DISTINCT FROM 'primary'))
       OR p_step IS NULL THEN""",
    )
    command = replace_once(
        command,
        "            WHEN p_purpose='report' THEN CASE p_step",
        "            WHEN p_purpose='price_refresh' AND p_provider='itad' "
        "AND p_step='primary' THEN 8\n"
        "            WHEN p_purpose='report' THEN CASE p_step",
    )
    for definition in (parent, command):
        sql(definition, execution_options={"no_parameters": True})
