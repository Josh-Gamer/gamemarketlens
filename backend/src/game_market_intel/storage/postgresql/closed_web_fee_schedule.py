"""Use the existing fair provider queue for terminal financial reads."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Only the two definer wrappers can reach the common queue with validated authority.
SIGNATURE = (
    "source_turn_scoped_internal(uuid,uuid,uuid,text,text,text,text,integer,"
    "timestamp with time zone)"
)
PUBLIC_SIGNATURE = "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)"


def split_queue(definition: str) -> tuple[str, str]:
    start = (
        "    PERFORM singleton FROM gmi.source_schedule_control "
        "WHERE singleton=1 FOR UPDATE;"
    )
    prefix, queue = definition.split(start)
    declarations, guard = prefix.split("BEGIN\n", 1)
    header, locals_ = declarations.split("DECLARE ", 1)
    common_header = replace_once(
        header, "source_turn_command(", "source_turn_scoped_internal("
    )
    common_header = replace_once(
        common_header,
        "p_remaining_ms integer)",
        "p_remaining_ms integer, parent_end timestamptz)",
    )
    common_header = replace_once(common_header, "SECURITY DEFINER", "SECURITY INVOKER")
    internal = (
        common_header
        + "DECLARE "
        + replace_once(locals_, " parent_end timestamptz;", "")
        + "BEGIN\n"
        + start
        + queue
    )
    internal = replace_once(
        internal,
        "        duration:=CASE\n",
        "        duration:=CASE\n"
        "            WHEN p_purpose='fee_read' AND p_provider='tavily' "
        "AND p_step='official-web-logs' THEN 10\n",
    )
    # The authenticated wrapper retains its whole original proof, including the
    # closed vocabulary for purpose. Its caller cannot select a financial claim.
    public = (
        header
        + "DECLARE parent_end timestamptz;\nBEGIN\n"
        + guard
        + "    RETURN gmi.source_turn_scoped_internal(p_owner,p_request,p_operation,"
        "p_provider,p_purpose,p_step,p_action,p_remaining_ms,parent_end);\n"
        + "END;\n$function$\n"
    )
    return internal, public


def allow_receipt_turns(connection: Connection) -> None:
    # All preexisting purposes keep their installed step/session restrictions.
    for constraint in ("source_turns_step_check", "source_turns_purpose_check"):
        clause = connection.scalar(
            text(
                "SELECT pg_get_expr(conbin,conrelid) FROM pg_constraint "
                "WHERE conrelid='gmi.source_turns'::regclass AND conname=:name"
            ),
            {"name": constraint},
        )
        if not isinstance(clause, str) or "fee_read" in clause:
            raise ValueError("Unexpected source turn constraint.")
        connection.exec_driver_sql(
            f"ALTER TABLE gmi.source_turns DROP CONSTRAINT {constraint}, "
            f"ADD CONSTRAINT {constraint} CHECK(({clause}) OR "
            "(purpose='fee_read' AND provider='tavily' AND step='official-web-logs'))"
        )
    connection.exec_driver_sql("""
        ALTER TABLE gmi.source_turns ALTER COLUMN session_id DROP NOT NULL,
        ALTER COLUMN credential_digest DROP NOT NULL,
        ALTER COLUMN session_policy DROP NOT NULL,
        ADD CONSTRAINT source_turn_authority CHECK(
            (purpose='fee_read' AND provider='tavily' AND step='official-web-logs'
             AND session_id IS NULL AND credential_digest IS NULL
             AND session_policy IS NULL)
            OR (purpose<>'fee_read' AND session_id IS NOT NULL
             AND credential_digest IS NOT NULL AND session_policy IS NOT NULL))
    """)
