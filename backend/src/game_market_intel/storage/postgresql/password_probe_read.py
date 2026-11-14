"""Freshness probes never authorize business data or hold business row locks.

The original session predicates are retained from the admitted predecessor.
A fresh result only avoids an unnecessary supplier revalidation. Every business
transaction still takes the original account/session locks and repeats all
current session, cutoff and independent-observation guards before reading data.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

BASIS = "password_session_probe_basis(uuid,uuid,bytea,timestamp with time zone)"
PROBE = "check_password_revalidation(uuid,uuid,text,uuid,bytea)"


def definitions(connection: Connection) -> tuple[str, str]:
    """Clone only the non-authorizing probe; leave both business guards intact."""
    basis = body(
        connection,
        "password_session_basis_guard(uuid,uuid,bytea,timestamp with time zone)",
    )
    if basis.count("FOR UPDATE") != 2:
        raise ValueError("Password probe basis lock inventory changed.")
    basis = replace_once(
        basis,
        "FUNCTION gmi.password_session_basis_guard(",
        "FUNCTION gmi.password_session_probe_basis(",
    )
    basis = replace_once(
        basis,
        "WHERE user_id=p_owner FOR UPDATE;",
        "WHERE user_id=p_owner;",
    )
    basis = replace_once(
        basis,
        "WHERE session_id=p_session AND user_id=p_owner FOR UPDATE;",
        "WHERE session_id=p_session AND user_id=p_owner;",
    )
    probe = replace_once(
        body(connection, PROBE),
        "gmi.password_session_basis_guard(p_owner,p_session,p_digest,NULL)",
        "gmi.password_session_probe_basis(p_owner,p_session,p_digest,NULL)",
    )
    probe = replace_once(
        probe,
        "AND deleted_at IS NULL FOR UPDATE;",
        "AND deleted_at IS NULL;",
    )
    if "FOR UPDATE" in probe or "pg_advisory_xact_lock_shared(18417,22)" not in probe:
        raise ValueError("Password freshness probe boundary changed.")
    return basis, probe
