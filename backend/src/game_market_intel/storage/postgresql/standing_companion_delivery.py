"""Candidate companion receipts for isolation. No installation or new authority.

The original signatures keep their owners and roles. Only the dedicated
companion entry accepts a new identity or preview presentation. Its evidence
and the presentation must commit together. Reject restoration over live data.
"""

from game_market_intel.storage.postgresql import standing_companion_receipts as proof
from game_market_intel.storage.postgresql import standing_delivery as prior
from game_market_intel.storage.postgresql.private_research_upgrade import (
    replace_once,
    successor,
)

COMPANION = (
    prior.PRESENT.replace("present_task", "present_companion")[:-1]
    + ",uuid,text,timestamptz,text,integer,text,integer,text,integer,text,text)"
)
_DIRECT = "t.lane IN ('web','pdf')"
_PROFILE = "t.lane IN ('name','profile')"
_CUTOFF = "    IF cutoff IS NULL OR clock_timestamp()>=cutoff THEN"
_ROUTE = """substr(p_challenge,1,1)=CASE
            WHEN t.lane='name' AND {original} IS NULL AND p_review IS NULL
                THEN '0'
            WHEN t.lane='profile' AND {original} IS NOT NULL
                THEN CASE WHEN p_review IS NULL THEN '0' ELSE '1' END
            WHEN t.lane='identity' AND {original} IS NOT NULL AND p_review IS NULL
                THEN '2'
            WHEN t.lane='prepared' AND {original} IS NOT NULL AND p_review IS NULL
                THEN '3'
        END"""
_PRESENT = _ROUTE.format(original="p_original")
_CONFIRM = f"""b.expected=p_client AND b.review IS NOT DISTINCT FROM p_review
        AND b.recorded<=statement_timestamp()
        AND {_ROUTE.format(original="b.original")}"""

# The Owner reads the actual insertion times. A clock step between the
# predicate and the write must not produce a delivery the Owner would reject.
_PRESENT_TIMES = "t.submitted<=o.approved AND f.recorded<=b.recorded"
_CONFIRM_TIMES = "b.recorded<=v.recorded AND v.recorded<=z.recorded"


def _ordered(sql: str, *, confirming: bool) -> str:
    where = "      WHERE t.parent=p_parent AND d.observation=p_observation"
    joins = """      JOIN gmi.provider_presentations b
        USING(execution_permit,ordinal,observation,parent)
      JOIN gmi.provider_turn_facts f ON f.request=d.request AND f.stage='closed'
"""
    order = _PRESENT_TIMES
    if confirming:
        joins += """      JOIN gmi.provider_deliveries v ON v.parent=b.parent
        AND v.observation=b.observation AND v.receipt=b.receipt
      JOIN gmi.provider_confirmations z ON z.challenge=b.challenge
        AND z.received=b.expected AND z.inserted_xid=v.inserted_xid
"""
        order += "\n        AND " + _CONFIRM_TIMES
    checked = joins + where + "\n        AND " + order + ";"
    return replace_once(sql, where + ";", checked)


def receive(*, restore: bool = False) -> str:
    """Only the existing report image lanes keep the direct receipt."""
    sql = prior.receive()
    if restore:
        return sql
    return replace_once(sql, "t.lane NOT IN ('name','profile')", _DIRECT)


def present(*, restore: bool = False) -> str:
    sql = successor(prior.present(), ())
    if restore:
        return sql
    sql = replace_once(
        sql,
        """left(p_challenge,1)=CASE WHEN p_review IS NULL THEN '0' ELSE '1' END
        AND ((t.lane='profile' AND p_original IS NOT NULL)
          OR (t.lane='name' AND p_original IS NULL AND p_review IS NULL))""",
        _PRESENT + " AND " + _PROFILE,
    )
    return _ordered(sql, confirming=False)


def companion() -> str:
    sql = replace_once(
        present(),
        "CREATE OR REPLACE FUNCTION gmi.provider_present_task(",
        "CREATE FUNCTION gmi.provider_present_companion(",
    )
    sql = sql.replace(prior.PRESENT, COMPANION)
    sql = replace_once(
        sql,
        "p_challenge text,p_expected text)",
        """p_challenge text,p_expected text,
    p_manifest uuid,p_digest text,p_fetched timestamptz,p_kind text,
    p_received integer,p_wire text,p_safe_bytes integer,p_safe text,
    p_published_bytes integer,p_published text,p_product text)""",
    )
    sql = replace_once(
        sql,
        _PRESENT + " AND " + _PROFILE,
        _PRESENT + " AND t.lane IN ('identity','prepared')",
    )
    return replace_once(sql, _CUTOFF, proof.SAVE + proof.GUARD + _CUTOFF)


def confirm(*, restore: bool = False) -> str:
    sql = successor(prior.confirm(), ())
    if restore:
        return sql
    sql = replace_once(
        sql,
        """b.expected=p_client AND t.lane IN ('name','profile')
        AND (b.review IS NULL OR b.review=p_review)""",
        _CONFIRM,
    )
    ordered = _ordered(sql, confirming=True)
    return replace_once(ordered, _CUTOFF, proof.GUARD + _CUTOFF)


def statements(*, restore: bool = False) -> tuple[str, str, str]:
    """Preserve the original signatures of the existing entry points."""
    return receive(restore=restore), present(restore=restore), confirm(restore=restore)


def isolated_change(*, restore: bool = False) -> str:
    """Exercise roles and the empty rollback in an isolated, idle transaction."""
    if restore:
        before = "LOCK TABLE gmi.provider_companion_receipts IN ACCESS EXCLUSIVE MODE"
        extra = f"""
DO $empty$ BEGIN
    IF EXISTS(SELECT FROM gmi.provider_companion_receipts)
    THEN RAISE EXCEPTION 'Preserve companion evidence'; END IF;
END $empty$;
DROP FUNCTION gmi.{COMPANION}
"""
        after = "DROP TABLE gmi.provider_companion_receipts"
    else:
        before, extra, after = proof.storage(), companion(), ""
    return ";\n".join(
        (
            "SET LOCAL ROLE gmi_schema_owner",
            before,
            "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
            "SET LOCAL ROLE gmi_auth_function_owner",
            extra,
            *statements(restore=restore),
            "SET LOCAL ROLE gmi_schema_owner",
            after,
            "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
            "RESET ROLE",
        )
    )
