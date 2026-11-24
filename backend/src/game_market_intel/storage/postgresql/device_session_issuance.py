"""Issue device sessions from a verified sign-in or its bound management challenge."""

from sqlalchemy.engine import Connection

from game_market_intel.authentication.research_session_policy import V3, V4
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

DEADLINE_SIGNATURE = (
    "device_session_deadline(uuid,uuid,bigint,timestamp with time zone)"
)

# The password trigger has already locked the policy, owner and password attempt.
# The private function owner can read the management challenge and its prior
# session. Neither URL parameters nor a transaction setting identify that session.
DEADLINE = f"""
CREATE FUNCTION gmi.device_session_deadline(p_owner uuid,p_attempt uuid,
    p_auth_time bigint,p_stamp timestamptz) RETURNS timestamptz
LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $device$
DECLARE destination text; deadline timestamptz;
BEGIN
    SELECT a.return_destination INTO STRICT destination
        FROM gmi.oidc_authorization_attempts a
        WHERE a.authorization_attempt_id=p_attempt AND a.intent='sign_in'
        AND a.consumed_at IS NOT NULL AND a.completed_at IS NULL
        AND a.failed_at IS NULL;
    IF destination='research_device' THEN
        RETURN least(p_stamp,to_timestamp(p_auth_time))+interval '168 hours';
    END IF;
    IF destination='administration_device' THEN
        SELECT s.absolute_expires_at INTO STRICT deadline
            FROM gmi.administration_challenges c
            JOIN gmi.administration_grants g ON g.user_id=c.owner_user_id
                AND g.revision=c.grant_revision AND 'observe'=ANY(g.capabilities)
            JOIN gmi.application_sessions s ON s.session_id=c.prior_session_id
                AND s.user_id=c.owner_user_id
            JOIN gmi.password_session_evidence e ON e.session_id=s.session_id
                AND e.owner_user_id=s.user_id AND e.policy_version='{V4}'
                AND e.deadline=s.absolute_expires_at
            LEFT JOIN gmi.owner_password_security p ON p.owner_user_id=s.user_id
            WHERE c.owner_user_id=p_owner AND c.authorization_attempt_id=p_attempt
                AND c.completed_session_id IS NULL AND c.created_at<=p_stamp
                AND c.expires_at>p_stamp
                AND p_auth_time>=floor(extract(epoch FROM c.created_at))
                AND to_timestamp(p_auth_time)<=p_stamp AND s.revoked_at IS NULL
                AND s.idle_expires_at=s.absolute_expires_at AND e.deadline>p_stamp
                AND (p.cutoff_second IS NULL OR e.auth_time>p.cutoff_second);
        RETURN deadline;
    END IF;
    RAISE EXCEPTION 'Device session requires its verified login attempt.';
END $device$;
"""


def password_issuance(connection: Connection) -> list[str]:
    insertion = body(connection, "password_session_insert()")
    ordinary = (
        "    IF (SELECT version FROM gmi.password_security_policy WHERE singleton=1)"
    )
    insertion = replace_once(
        insertion,
        ordinary,
        f"""    IF current_setting('app.research_session_policy',true)='{V4}' THEN
        IF (SELECT version FROM gmi.password_security_policy WHERE singleton=1)
            IS DISTINCT FROM '{V3}'
        THEN RAISE EXCEPTION 'Session issuance policy mismatch.'; END IF;
        NEW.created_at:=stamp;
        NEW.last_seen_at:=stamp;
        NEW.absolute_expires_at:=gmi.device_session_deadline(
            NEW.user_id,basis.authorization_attempt_id,basis.auth_time,stamp);
        IF NEW.absolute_expires_at IS NULL OR NEW.absolute_expires_at<=stamp
            OR NEW.absolute_expires_at>least(stamp,to_timestamp(basis.auth_time))
                +interval '168 hours'
        THEN RAISE EXCEPTION 'Device session deadline invalid.'; END IF;
        NEW.idle_expires_at:=NEW.absolute_expires_at;
        RETURN NEW;
    END IF;
"""
        + ordinary,
    )
    record = replace_once(
        body(connection, "password_session_record()"),
        "a.issued_at,(SELECT version FROM gmi.password_security_policy "
        "WHERE singleton=1),",
        f"""a.issued_at,CASE
                WHEN current_setting('app.research_session_policy',true)='{V4}'
                    THEN '{V4}'
                ELSE (SELECT version FROM gmi.password_security_policy
                      WHERE singleton=1)
            END,""",
    )
    return [insertion, record]
