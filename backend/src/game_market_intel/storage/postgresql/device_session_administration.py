"""Daily management confirmation with short challenges and action receipts."""

from sqlalchemy.engine import Connection

from game_market_intel.authentication.research_session_policy import V4
from game_market_intel.storage.postgresql.administration_recovery_schema import (
    REQUEST_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def definitions(connection: Connection) -> list[str]:
    """Resolve the SC66 definitions before replacing any function."""
    begin = replace_once(
        body(connection, "begin_administration_challenge(uuid,uuid,uuid)"),
        "return_destination='administration' AND created_at<=stamp",
        f"""return_destination IN ('administration','administration_device')
        AND (return_destination='administration_device')=EXISTS(
            SELECT 1 FROM gmi.password_session_evidence e
            WHERE e.session_id=
                NULLIF(current_setting('app.password_session_id',true),'')::uuid
                AND e.owner_user_id=p_actor AND e.policy_version='{V4}')
        AND created_at<=stamp""",
    )
    guard = replace_once(
        body(connection, "administration_guard(uuid,text)"),
        "(p_capability='observe' OR authenticated_at+interval '5 minutes'>stamp)",
        "authenticated_at+interval '24 hours'>stamp",
    )
    complete = replace_once(
        body(connection, "complete_administration_challenge(uuid,uuid,uuid,bigint)"),
        "SELECT absolute_expires_at INTO expiry FROM gmi.application_sessions",
        "SELECT least(absolute_expires_at,"
        "to_timestamp(p_auth_time)+interval '24 hours') "
        "INTO expiry FROM gmi.application_sessions",
    )
    complete = replace_once(
        complete,
        "return_destination='administration' AND completed_at IS NOT NULL",
        f"""(return_destination='administration' OR
            (return_destination='administration_device' AND EXISTS(
                SELECT 1 FROM gmi.password_session_evidence old
                JOIN gmi.password_session_evidence fresh
                    ON fresh.owner_user_id=old.owner_user_id
                WHERE old.session_id=challenge.prior_session_id
                    AND old.owner_user_id=p_actor AND fresh.session_id=current_session
                    AND fresh.authorization_attempt_id=p_attempt
                    AND old.policy_version='{V4}' AND fresh.policy_version='{V4}'
                    AND old.deadline=fresh.deadline AND old.deadline>stamp)))
        AND completed_at IS NOT NULL""",
    )
    access = replace_once(
        body(connection, "read_administration_access(uuid,uuid)"),
        "SELECT true,least(a.authenticated_at+interval '5 minutes',a.expires_at,",
        "SELECT true,least(a.authenticated_at+interval '24 hours',a.expires_at,",
    )
    access = replace_once(
        access,
        "verified:=coalesce(verified,false);",
        "verified:=coalesce(verified AND sensitive_end>stamp,false);",
    )
    access = replace_once(
        access,
        "'sensitive_expires_at',sensitive_end);",
        "'sensitive_expires_at',sensitive_end,'confirmation_covers_reads',true);",
    )
    recovery = replace_once(
        body(connection, REQUEST_SIGNATURE),
        "SELECT least(a.authenticated_at+interval '5 minutes',a.expires_at,",
        "SELECT least(stamp+interval '5 minutes',"
        "a.authenticated_at+interval '24 hours',a.expires_at,",
    )
    return [guard, begin, complete, access, recovery]
