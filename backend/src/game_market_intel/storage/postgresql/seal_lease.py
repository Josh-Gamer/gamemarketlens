"""SC159. Adapt new comparison leases to the signed source timings on this ticket."""

from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
    MAX_SOURCE_LEASE_SECONDS,
)
from game_market_intel.storage.postgresql import citation_handoff
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Use completed, non-overlapping intervals. No user wait from signature to
# manual advancement, no client-supplied duration. Budget 30s for preparation,
# two 28s checks + 8s baseline + 7s final check, 10s readback, 8s notification,
# 46.065s seal (5274) and 7s safety. These are forecasts, never new deadlines.
_FORECAST = """
    greatest(z.proposed-z.checked,interval '30 seconds')
    + greatest(y.approved-z.proposed,interval '71 seconds')
    + interval '71.065 seconds'"""


def claim(sql: str) -> str:
    """Renew and initial claim share the locked ticket and fresh worker fence."""
    anchor = "    INSERT INTO gmi.evaluation_leases AS current_lease"
    # Only the retained comparison needs both endorsement and handoff.
    # Never rotate an unacknowledged proposal. After a committed notification
    # only sealing remains, so keep the ordinary renewal and the original end.
    update = f"""
    IF t.lane=2 AND EXISTS (
        SELECT FROM gmi.evaluation_tickets a
        JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket
        WHERE a.study=t.study AND a.lane=1 AND d.seal_retry
          AND d.approved_tx<>pg_current_xact_id())
    THEN
        IF EXISTS (SELECT FROM gmi.evaluation_source_proposals pending
            WHERE pending.ticket=task AND pending.kind='strategy'
              AND pending.prior=gmi.evaluation_tip(task))
        THEN
            SELECT least(expiry,d.expires,z.checked+interval '240 seconds')
            INTO STRICT expiry
            FROM gmi.evaluation_tickets a
            JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket
            JOIN gmi.evaluation_source_proposals z ON z.ticket=task
                AND z.kind='strategy' AND z.prior=gmi.evaluation_tip(task)
            JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
            WHERE a.study=t.study AND a.lane=1 AND d.seal_retry
              AND d.seal_ready_at BETWEEN y.approved AND stamp
              AND d.seal_ready_tx<>pg_current_xact_id()
              AND d.seal_ready_tx<>y.accepted_tx;
            IF expiry<=clock_timestamp()
            THEN RAISE EXCEPTION 'Expired comparison handoff'; END IF;
        ELSIF expiry=stamp+interval '{LOOKUP_LEASE_SECONDS} seconds' THEN
            expiry:=coalesce((
                SELECT least(t.deadline,d.expires,
                    stamp+interval '{MAX_SOURCE_LEASE_SECONDS} seconds',
                    greatest(expiry,stamp+({_FORECAST})))
                FROM gmi.evaluation_tickets a
                JOIN gmi.evaluation_drafts d ON d.ticket=a.ticket
                JOIN gmi.evaluation_entries j ON j.ticket=task
                    AND j.kind='collection' AND j.position=0
                    AND j.head=gmi.evaluation_tip(task)
                JOIN {citation_handoff.EFFECTIVE} z ON z.ticket=task
                    AND z.kind=j.kind AND z.prior=j.prior AND z.proof=j.evidence
                JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
                WHERE a.study=t.study AND a.lane=1 AND d.seal_retry
                  AND d.expires>expiry AND d.seal_ready_at IS NULL
                  AND y.approved BETWEEN z.proposed AND j.recorded
                  AND j.recorded<=stamp AND y.accepted_tx<>z.issued_tx
                  AND y.accepted_tx<>pg_current_xact_id()
            ),expiry);
        END IF;
    END IF;
"""
    return replace_once(sql, anchor, update + anchor)
