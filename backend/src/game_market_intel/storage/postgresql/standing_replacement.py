"""SC189. One separately reviewed replacement for an unused expired grant."""

from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.lookup_ledger import PIN, ZERO
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def storage() -> str:
    """Only the existing grant writer can append. No mutation of the old grant."""
    return f"""
CREATE TABLE gmi.provider_replacements (
    original text PRIMARY KEY REFERENCES gmi.provider_successions("authorization"),
    replacement text NOT NULL UNIQUE CHECK(replacement ~ '{PIN}'
        AND replacement NOT IN (original,'{ZERO}')),
    audit text NOT NULL CHECK(audit ~ '{PIN}'
        AND audit NOT IN (original,replacement,'{ZERO}')),
    request uuid NOT NULL UNIQUE CHECK(request<>'00000000-0000-0000-0000-000000000000'),
    execution_permit text NOT NULL UNIQUE CHECK(execution_permit ~ '{PIN}'
        AND execution_permit NOT IN (original,replacement,audit,'{ZERO}')),
    not_before timestamptz NOT NULL CHECK(isfinite(not_before)),
    until_at timestamptz NOT NULL CHECK(isfinite(until_at)
        AND until_at<=not_before+interval '3 hours'),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
        CHECK(not_before<=recorded AND recorded<until_at-interval '20 minutes'),
    inserted_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("provider_replacements")}
REVOKE INSERT ON gmi.provider_replacements FROM gmi_auth_function_owner;
CREATE POLICY provider_replacements_approve ON gmi.provider_replacements
    FOR INSERT TO gmi_schema_owner
    WITH CHECK (current_user='gmi_schema_owner' AND session_user<>current_user
                AND inserted_xid=pg_current_xact_id()
                AND pg_try_advisory_xact_lock(18413,15));
"""


def _window(grant: str, scope: str) -> str:
    # A later record cannot invalidate an already registered original window.
    # Neither the original decision, the intents, nor the cap is substituted.
    return f"""(({grant}.not_before<={scope}.starts
          AND {scope}.deadline<={grant}.until_at)
      OR EXISTS (
          SELECT FROM gmi.provider_replacements replacement
          WHERE replacement.original={grant}."authorization"
            AND {grant}.until_at<=replacement.not_before
            AND replacement.recorded<={scope}.starts
            AND {scope}.deadline<=replacement.until_at-interval '20 minutes'
            AND replacement.request={scope}.request
            AND replacement.execution_permit={scope}.execution_permit
            AND replacement.inserted_xid<>pg_current_xact_id()))"""


def _history(sql: str) -> str:
    return replace_once(
        sql,
        "approved.not_before<=s.starts AND s.deadline<=approved.until_at",
        _window("approved", "s"),
    )


def enable(sql: str) -> str:
    """Keep uninterrupted, stopped history and the same cumulative budget."""
    return replace_once(
        _history(sql),
        "g.not_before<=a.starts AND a.deadline<=g.until_at",
        _window("g", "a"),
    )


def submit(sql: str) -> str:
    """Verify all previous windows on the first name submission."""
    return _history(sql)
