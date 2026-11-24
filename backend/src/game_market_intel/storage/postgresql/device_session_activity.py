"""Preserve the device deadline through reads, activity and rotation."""

from sqlalchemy.engine import Connection

from game_market_intel.authentication.research_session_policy import V1, V2, V3, V4
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

_STORED = f"e.policy_version IN ('{V2}','{V3}')"
_WITH_DEVICE = f"e.policy_version IN ('{V2}','{V3}','{V4}')"


def password_activity(connection: Connection) -> list[str]:
    old = f"evidence.policy_version IN ('{V1}','{V2}','{V3}')"
    new = f"evidence.policy_version IN ('{V1}','{V2}','{V3}','{V4}')"
    guards = [
        replace_once(
            body(connection, name + "(uuid,uuid,bytea,timestamp with time zone)"),
            old,
            new,
        )
        for name in (
            "password_session_basis_guard",
            "password_saved_read_basis",
            "password_session_probe_basis",
        )
    ]
    update = body(connection, "password_session_update()")
    anchor = "    IF EXISTS(SELECT 1 FROM gmi.password_session_evidence e"
    update = replace_once(
        update,
        anchor,
        f"""    IF EXISTS(SELECT 1 FROM gmi.password_session_evidence e
        WHERE e.session_id=OLD.session_id AND e.policy_version='{V4}') THEN
        IF NEW.idle_expires_at IS DISTINCT FROM OLD.absolute_expires_at OR
           (NEW.revoked_at IS NULL AND (OLD.idle_expires_at<=clock_timestamp()
               OR NEW.last_seen_at>clock_timestamp())) THEN
            RAISE EXCEPTION 'Session authentication required.';
        END IF;
    END IF;
"""
        + anchor,
    )
    return [*guards, update]


def auth_activity(connection: Connection) -> list[str]:
    state = replace_once(
        body(
            connection,
            "research_session_state(uuid,uuid,bytea,bigint,boolean,uuid,uuid)",
        ),
        _STORED,
        _WITH_DEVICE,
    )
    # The device row has equal idle and absolute deadlines. Only its periodic
    # last-seen audit can change; a passive read never writes.
    state = replace_once(
        state,
        "IF p_activity THEN",
        f"IF p_activity AND (e.policy_version<>'{V4}' OR "
        "s.last_seen_at+interval '5 minutes'<=stamp) THEN",
    )
    touch = replace_once(
        body(
            connection,
            "touch_current_application_session(uuid,uuid,bytea,bigint,"
            "timestamp with time zone,uuid,uuid)",
        ),
        _STORED,
        _WITH_DEVICE,
    )
    rotate = body(
        connection,
        "rotate_application_session(uuid,uuid,bytea,bytea,bigint,bigint,"
        "jsonb,timestamp with time zone,uuid,uuid)",
    )
    if rotate.count(_STORED) != 2:
        raise ValueError("Device rotation predecessor changed.")
    return [state, touch, rotate.replace(_STORED, _WITH_DEVICE)]
