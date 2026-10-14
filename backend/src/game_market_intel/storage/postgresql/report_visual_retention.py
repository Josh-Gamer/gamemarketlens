"""Candidate report-owned image custody; never renew an existing admission.

The caller must exact-admit the predecessor and own the migration transaction.
Existing acquisition claims, release checks, close/delete and old expiry remain.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

# Reviewed exact SQL fragments; no edits to historical migration definitions.
# ruff: noqa: E501
DDL = """
ALTER TABLE gmi.saved_report_visual_admissions ADD CONSTRAINT saved_visual_custody_version
CHECK(CASE configuration->>'version'
    WHEN 'saved-report-visual-v1' THEN display_ends_at IS NULL
    WHEN 'saved-report-visual-v2' THEN display_ends_at IS NOT NULL
    WHEN 'saved-report-visual-v3' THEN display_ends_at IS NULL
        AND configuration->'display_ends_at' IS NOT DISTINCT FROM 'null'::jsonb
    ELSE false END);
"""


def configuration(previous: str) -> str:
    value = replace_once(
        previous,
        "(CASE WHEN p_document->>'version'='saved-report-visual-v2' THEN 14 ELSE 13 END)",
        "(CASE WHEN p_document->>'version' IN ('saved-report-visual-v2','saved-report-visual-v3') THEN 14 ELSE 13 END)",
    )
    value = replace_once(
        value,
        "('saved-report-visual-v1','saved-report-visual-v2')",
        "('saved-report-visual-v1','saved-report-visual-v2','saved-report-visual-v3')",
    )
    return replace_once(
        value,
        "    -- No upsert, reset, replacement, reopening or deletion.",
        """    IF p_document->>'version'='saved-report-visual-v3'
       AND p_document->'display_ends_at' IS DISTINCT FROM 'null'::jsonb
    THEN RAISE EXCEPTION 'Visual configuration unavailable.'; END IF;
    -- No upsert, reset, replacement, reopening or deletion.""",
    )


def private_admission(previous: str) -> str:
    value = replace_once(
        previous,
        "'version','saved-report-visual-v2'",
        "'version','saved-report-visual-v3'",
    )
    return replace_once(
        value,
        """        'display_ends_at',to_char((began+interval '30 days') AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS"Z"'),""",
        "        'display_ends_at',NULL,",
    )


def cache(previous: str) -> str:
    return replace_once(
        previous,
        """       OR item.configuration->>'version' IS DISTINCT FROM 'saved-report-visual-v2'
       OR item.display_ends_at IS NULL
       OR clock_timestamp()<item.starts_at OR clock_timestamp()>=item.display_ends_at""",
        """       OR COALESCE(item.configuration->>'version','') NOT IN
            ('saved-report-visual-v2','saved-report-visual-v3')
       OR (item.configuration->>'version'='saved-report-visual-v2'
           AND item.display_ends_at IS NULL)
       OR clock_timestamp()<item.starts_at OR clock_timestamp()>=item.display_ends_at""",
    )


def saved_read(previous: str) -> str:
    value = replace_once(
        previous,
        "item.configuration->>'version' IS DISTINCT FROM 'saved-report-visual-v2'",
        "COALESCE(item.configuration->>'version','') NOT IN ('saved-report-visual-v2','saved-report-visual-v3')",
    )
    return replace_once(
        value,
        "OR item.display_ends_at IS NULL OR clock_timestamp()<item.starts_at",
        """OR (item.configuration->>'version'='saved-report-visual-v2'
           AND item.display_ends_at IS NULL) OR clock_timestamp()<item.starts_at""",
    )


def install_components(connection: Connection) -> None:
    """Preserve all rows and ACLs, including every old finite grant."""
    definitions = [
        configuration(body(connection, "configure_saved_report_visual(text,jsonb)")),
        private_admission(
            body(connection, "private_report_visual(uuid,text,text,integer)")
        ),
        cache(
            body(connection, "saved_report_visual_cache(jsonb,text,text,uuid,bytea)")
        ),
    ]
    # The separately installed saved-image read capability is optional. Preserve
    # that boundary: do not create it on an environment that never admitted it.
    installed = connection.scalar(
        text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
            "WHERE n.nspname='gmi' AND p.proname='read_saved_report_image'"
        )
    )
    if installed:
        definitions.append(
            saved_read(
                body(
                    connection,
                    "read_saved_report_image(uuid,text,text,integer,text,boolean)",
                )
            )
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
