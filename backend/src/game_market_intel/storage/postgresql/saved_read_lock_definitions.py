"""SC57: shared authorization for saved reads, exclusive mutation guards intact."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

BASIS = "password_saved_read_basis(uuid,uuid,bytea,timestamp with time zone)"
REVALIDATION = "password_saved_read_revalidation(uuid)"
SESSION = "password_saved_read_session(uuid,uuid,bytea,timestamp with time zone)"
GUARD = "password_saved_read_guard(uuid)"
HELPERS = (BASIS, REVALIDATION, SESSION, GUARD)
READS = (
    "list_report_translation_revisions(uuid,text,text,uuid)",
    "read_automatic_news_input(uuid,uuid,text)",
    "read_automatic_research_plan(uuid,uuid)",
    "read_competition_collection(uuid,text,uuid)",
    "read_news_collection(uuid,text,uuid)",
    "read_report_translation(uuid,text)",
    "read_report_translation_version(uuid,text,text,uuid)",
    "read_saved_event_absence_internal(uuid,text,uuid)",
    "read_saved_gamalytic_phases(uuid,text,uuid,text)",
    "read_saved_gamalytic_report(uuid,text)",
    "read_saved_news_outcome(uuid,text,uuid)",
    "read_saved_report_image(uuid,text,text,integer,text,boolean)",
    "read_saved_reviewed_events_internal(uuid,text,uuid)",
    "read_strategy(uuid,text,uuid)",
)
COMMANDS = (
    "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)",
    "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)",
    "report_translation_version_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,"
    "bytea,text,text)",
)
ARTWORK = "require_saved_artwork_original(text,text,boolean)"
CHANGED = (*READS, *COMMANDS, ARTWORK)


def helpers(connection: Connection) -> tuple[str, ...]:
    """Clone exact live predicates; only the lock modes and private names change."""
    original = (
        "password_session_basis_guard(uuid,uuid,bytea,timestamp with time zone)",
        "password_revalidation_guard(uuid)",
        "password_session_guard(uuid,uuid,bytea,timestamp with time zone)",
        "password_business_guard(uuid)",
    )
    definitions = []
    for old, new in zip(original, HELPERS, strict=True):
        value = replace_once(
            body(connection, old),
            "FUNCTION gmi." + old.split("(")[0] + "(",
            "FUNCTION gmi." + new.split("(")[0] + "(",
        )
        if new == BASIS:
            if value.count("FOR UPDATE") != 2:
                raise ValueError("Saved read basis lock inventory changed.")
            value = replace_once(
                value,
                "WHERE user_id=p_owner FOR UPDATE;",
                "WHERE user_id=p_owner FOR SHARE;",
            )
            value = replace_once(
                value,
                "WHERE session_id=p_session AND user_id=p_owner FOR UPDATE;",
                "WHERE session_id=p_session AND user_id=p_owner FOR SHARE;",
            )
        elif new == REVALIDATION:
            value = replace_once(
                value,
                "WHERE user_id=p_owner FOR UPDATE;",
                "WHERE user_id=p_owner FOR SHARE;",
            )
        elif new == SESSION:
            value = replace_once(
                value,
                "gmi.password_session_basis_guard(",
                "gmi.password_saved_read_basis(",
            )
            value = replace_once(
                value,
                "gmi.password_revalidation_guard(",
                "gmi.password_saved_read_revalidation(",
            )
        else:
            value = replace_once(
                value, "gmi.password_session_guard(", "gmi.password_saved_read_session("
            )
        if "FOR UPDATE" in value:
            raise ValueError("Saved read helper retained an exclusive lock.")
        definitions.append(value)
    return tuple(definitions)


def definitions(connection: Connection) -> tuple[str, ...]:
    result = []
    for signature in READS:
        value = body(connection, signature)
        if "FOR UPDATE" in value:
            raise ValueError("Saved read unexpectedly includes a mutation lock.")
        result.append(
            replace_once(
                value, "gmi.password_business_guard(", "gmi.password_saved_read_guard("
            )
        )
    for signature in COMMANDS:
        value = replace_once(
            body(connection, signature),
            "gmi.password_business_guard(p_owner) IS DISTINCT FROM true",
            "(CASE WHEN p_action='inspect' THEN gmi.password_saved_read_guard(p_owner) "
            "ELSE gmi.password_business_guard(p_owner) END) IS DISTINCT FROM true",
        )
        if signature.startswith("report_translation"):
            value = replace_once(
                value,
                "    SELECT * INTO report_row FROM gmi.automatic_reports\n"
                "        WHERE owner_user_id=p_owner "
                "AND report_id=p_report FOR UPDATE;",
                "    IF p_action='inspect' THEN\n"
                "        SELECT * INTO report_row FROM gmi.automatic_reports\n"
                "            WHERE owner_user_id=p_owner "
                "AND report_id=p_report FOR SHARE;\n"
                "    ELSE\n"
                "        SELECT * INTO report_row FROM gmi.automatic_reports\n"
                "            WHERE owner_user_id=p_owner "
                "AND report_id=p_report FOR UPDATE;\n"
                "    END IF;",
            )
        result.append(value)
    result.append(
        replace_once(
            body(connection, ARTWORK),
            "OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true",
            "OR (CASE WHEN p_execution THEN gmi.password_business_guard(owner_id) "
            "ELSE gmi.password_saved_read_guard(owner_id) END) IS DISTINCT FROM true",
        )
    )
    return tuple(result)
