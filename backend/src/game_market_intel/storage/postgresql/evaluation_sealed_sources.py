"""Lease-bound recovery of completed native research, never an acquisition retry.

Only a committed collection or comparison mark can identify a slice. Both the
projections and that mark must have been recorded within the original source
interval. No historical projections, other samples, or panel access.
"""

from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_native_routes import groups
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_FIELDS = _LEASE + ",p_mark text,p_proof text,p_rights text,p_until timestamptz"
_ROUTE = _Route(
    "sealed_sources",
    _FIELDS,
    "TABLE(first_slot integer,material bytea)",
    "",
)
SEALED = _ROUTE.signature
TYPES = tuple(field.split()[1] for field in _FIELDS.split(","))


def checkpoint(sql: str) -> str:
    """Reject late native marks before commit, using the database record time."""
    anchor = "final_head:=gmi.evaluation_put(task,expected,tag,cnt,proof,payload);"
    return replace_once(
        sql,
        anchor,
        anchor
        + f"""
    IF tag IN ('collection','strategy') AND route IS NOT NULL
        AND NOT (t.lane=1 AND tag='collection') AND NOT EXISTS (
            SELECT FROM gmi.evaluation_entries e
            WHERE e.ticket=task AND e.head=final_head AND e.kind=tag
              AND e.prior=expected AND e.content=convert_to(e.evidence,'UTF8')
              AND e.recorded<(SELECT min(c.issued) FROM gmi.evaluation_source_calls c
                  WHERE c.sample=target_id AND (c.slot<{HISTORY})=(tag='collection'))
                  +interval '{ACQUISITION_SECONDS} seconds'
              AND ARRAY(SELECT d.slot FROM gmi.evaluation_projections d
                   WHERE d.ticket=task AND d.sample=target_id AND d.prior=expected
                     AND d.recorded<=e.recorded AND d.checksum=sha256(d.content)
                   ORDER BY d.slot)
                 =ARRAY(SELECT g.lo FROM (VALUES
{groups()}
                   ) AS g(lo,hi,supplier,seconds)
                   WHERE g.lo=ANY(route) AND (g.lo<{HISTORY})=(tag='collection')
                   ORDER BY g.lo))
    THEN RAISE EXCEPTION 'Unsealed native material'; END IF;""",
    )


def gateway() -> str:
    """Install only through a reviewed catalog upgrade."""
    return f"""
CREATE FUNCTION gmi.study_sealed_sources(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{_FIELDS})
RETURNS {_ROUTE.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $sealed$
DECLARE
    subject uuid; root boolean; expected text; sealed timestamptz;
    route integer[]; started timestamptz; supplied integer[]; found_count integer;
BEGIN
    -- Dedicated new read transaction. Test this *before* the authentication
    -- guard obtains locks. A write in any subtransaction assigns a top XID.
    IF pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Independent material read required'; END IF;
{authenticated(_ROUTE)}
    IF p_until IS NULL OR NOT isfinite(p_until) OR p_until<=clock_timestamp()
       OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'No sealed material lease'; END IF;

    SELECT w.sample,e.kind='collection',e.prior,e.recorded
        INTO STRICT subject,root,expected,sealed
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_rosters r USING(study)
    JOIN gmi.evaluation_source_windows w USING(study)
    JOIN gmi.evaluation_tickets first_lane
      ON first_lane.study=t.study AND first_lane.lane=1
    JOIN gmi.evaluation_prefixes x ON x.ticket=first_lane.ticket
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket
    JOIN gmi.evaluation_entries e ON e.ticket=t.ticket
    WHERE t.study=p_study AND t.ticket=p_task AND t.binding=p_bound
      AND t.lane>0 AND t.stopped IS NULL AND r.owner_id=p_owner
      AND r.stopped IS NULL AND w.owner_id=p_owner AND w.trial_id=r.trial_id
      AND w.sample=r.samples[t.lane] AND w.approval=r.approval
      AND w.activated_at IS NOT NULL AND x.rights=p_rights
      AND p_until<=least(x.expires,l.until_at,t.deadline,w.deadline)
      AND e.head=p_mark AND e.evidence=p_proof
      AND e.content=convert_to(p_proof,'UTF8')
      AND e.checksum=encode(sha256(e.content),'hex')
      AND e.recorded BETWEEN t.opens AND clock_timestamp()
      AND ((e.kind='collection' AND e.position=0 AND t.lane>1 AND e.prior=p_bound)
        OR (e.kind='strategy' AND e.position=2 AND w.stopped_at<=e.recorded));

    route:=gmi.evaluation_source_steps(subject);
    SELECT array_agg(k ORDER BY k) INTO route FROM unnest(route) k
        WHERE (k<{HISTORY})=root;
    SELECT array_agg(c.slot ORDER BY c.slot),min(c.issued) INTO supplied,started
    FROM gmi.evaluation_source_calls c
    JOIN gmi.evaluation_source_results x USING(permit)
    WHERE c.sample=subject AND (c.slot<{HISTORY})=root
      AND x.complete AND x.status=200 AND x.cost_nano=0
      AND x.observed BETWEEN c.issued AND sealed;
    IF route IS NULL OR supplied IS DISTINCT FROM route OR started IS NULL
       OR sealed>=started+interval '{ACQUISITION_SECONDS} seconds'
    THEN RAISE EXCEPTION 'Unsealed or late acquisition'; END IF;

    RETURN QUERY
        SELECT d.slot,d.content FROM gmi.evaluation_projections d
        JOIN (VALUES
{groups()}
        ) AS g(lo,hi,supplier,seconds) ON g.lo=d.slot
        WHERE d.sample=subject AND d.ticket=p_task AND d.slot=ANY(route)
          AND d.prior=expected AND d.recorded BETWEEN started AND sealed
          AND d.checksum=sha256(d.content)
          AND (SELECT count(*) FROM gmi.evaluation_source_calls c
            JOIN gmi.evaluation_source_results x USING(permit)
            WHERE c.sample=subject AND c.slot BETWEEN g.lo AND g.hi
              AND c.binding=d.binding AND x.observed<=d.recorded)=g.hi-g.lo+1
        ORDER BY d.slot;
    GET DIAGNOSTICS found_count=ROW_COUNT;
    IF found_count=0 OR found_count<>(SELECT count(*) FROM (VALUES
{groups()}
        ) AS g(lo,hi,supplier,seconds) WHERE g.lo=ANY(route))
        OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
        OR p_until<=clock_timestamp()
    THEN RAISE EXCEPTION 'Incomplete or expired sealed material'; END IF;
END
$sealed$;
REVOKE ALL ON FUNCTION gmi.{SEALED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{SEALED} TO gmi_authenticated_runtime;
"""
