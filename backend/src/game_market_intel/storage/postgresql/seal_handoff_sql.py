"""SC159. Record the Operator's committed readback before the Worker seals.

The approval, evidence clock and request id never change. Only the final
checkpoint for this retained comparison has a longer deadline.
"""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN seal_ready_at timestamptz,
    ADD COLUMN seal_ready_tx xid8,
    ADD CHECK ((seal_ready_at IS NULL AND seal_ready_tx IS NULL) OR
               (seal_retry AND seal_ready_at IS NOT NULL
                AND seal_ready_tx IS NOT NULL AND isfinite(seal_ready_at)
                AND seal_ready_at>=approved));
GRANT UPDATE (seal_ready_at,seal_ready_tx) ON gmi.evaluation_drafts
    TO gmi_auth_function_owner
"""

_INSERT = """
    INSERT INTO gmi.evaluation_source_endorsements(prior,request,approved,actor)
    VALUES(p_head,p_request,stamp,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'));"""

_RECORD = """
    IF is_readback THEN
        UPDATE gmi.evaluation_drafts d SET seal_ready_at=clock_timestamp(),
            seal_ready_tx=pg_current_xact_id()
        FROM gmi.evaluation_source_endorsements y
        JOIN gmi.evaluation_source_proposals z USING(prior)
        WHERE d.ticket=handoff_ticket AND d.seal_retry AND d.seal_ready_at IS NULL
          AND d.rights=p_rights AND d.expires>=stop_at
          AND z.ticket=p_task AND z.kind='strategy' AND z.prior=p_head
          AND y.request=p_request AND y.approved BETWEEN z.proposed AND stamp
          AND y.actor=encode(sha256(convert_to(session_user::text,'UTF8')),'hex')
          AND y.accepted_tx<>z.issued_tx AND y.accepted_tx<>pg_current_xact_id()
        RETURNING d.seal_ready_at INTO ready_at;
        IF NOT FOUND OR ready_at<stamp OR ready_at>=p_checked+interval '180 seconds'
        THEN RAISE EXCEPTION 'Comparison readback unavailable'; END IF;
    ELSE"""


def endorse(sql: str) -> str:
    """Run the original Operator guards, material match and final lease checks."""
    entry = "    PERFORM gmi.password_policy_lock();"
    sql = replace_once(
        sql,
        "    subject uuid; lane_number integer; stop_at timestamptz;",
        """    subject uuid; lane_number integer; stop_at timestamptz;
    is_readback boolean:=p_kind='strategy_readback';
    handoff_ticket uuid; ready_at timestamptz;""",
    )
    sql = replace_once(
        sql,
        entry,
        """    IF is_readback THEN
        IF pg_current_xact_id_if_assigned() IS NOT NULL
        THEN RAISE EXCEPTION 'Fresh comparison readback required'; END IF;
        p_kind:='strategy';
    END IF;
"""
        + entry,
    )
    # Only the retained lane-two match can populate this key. Its first
    # ticket owns the linkage. The comparison is on the second ticket.
    sql = replace_once(
        sql,
        "SELECT former.inventory INTO STRICT material",
        """SELECT former.inventory,CASE WHEN auth.seal_retry THEN auth.ticket END
        INTO STRICT material,handoff_ticket""",
    )
    return replace_once(sql, _INSERT, _RECORD + _INSERT + "\n    END IF;")


def reader(sql: str) -> str:
    """A pending handoff is not a signed checkpoint visible to the service."""
    return replace_once(
        sql,
        "'proposed',z.proposed,'approved',y.approved)",
        """'proposed',z.proposed,'approved',CASE
            WHEN lane_number=2 AND z.kind='strategy' AND EXISTS (
                SELECT FROM gmi.evaluation_tickets a
                JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket
                WHERE a.study=p_study AND a.lane=1 AND d.seal_retry
                  AND d.seal_ready_at IS NULL)
            THEN NULL ELSE y.approved END)""",
    )


def checkpoint(sql: str) -> str:
    """Require committed, ordered observations before the one retained mark."""
    sql = replace_once(
        sql,
        "SELECT replacement.checked INTO STRICT stamp",
        """SELECT replacement.checked + CASE WHEN auth.seal_retry
            THEN interval '240 seconds' ELSE interval '180 seconds' END
        INTO STRICT stamp""",
    )
    before = "          AND accepted.accepted_tx<>replacement.issued_tx"
    sql = replace_once(
        sql,
        before,
        before
        + """
          AND (NOT auth.seal_retry OR (
              auth.seal_ready_at>=accepted.approved
              AND auth.seal_ready_at<replacement.checked+interval '180 seconds'
              AND auth.seal_ready_at<=clock_timestamp()
              AND auth.seal_ready_tx<>accepted.accepted_tx
              AND auth.seal_ready_tx<>pg_current_xact_id()))""",
    )
    late = "        THEN RAISE EXCEPTION 'Late comparison use mark'; END IF;"
    return replace_once(
        sql,
        "IF clock_timestamp()>=least(t.deadline,stamp+interval '180 seconds')\n" + late,
        """IF clock_timestamp()>=least(t.deadline,stamp)
           OR NOT EXISTS (SELECT FROM gmi.evaluation_leases l
                          WHERE l.ticket=task AND l.fence=num
                            AND l.until_at>clock_timestamp())
"""
        + late,
    )
