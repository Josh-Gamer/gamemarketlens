"""Worker-only read of a committed two-operation reference.

No generic access to closed studies. Reuse the authenticated deployment,
session, queue lease, verified original basis and the normal frame format.
The operator must already have accepted the exact rights and carry decision.
"""

from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_snapshot import frame_rows

_FIELDS = (
    _LEASE + ",p_consent uuid,p_origin uuid,p_first uuid,p_second uuid,p_old text,"
    "p_basis text,p_rights text,p_carry text,p_expires timestamptz,p_until timestamptz"
)
_ROUTE = _Route(
    "cited",
    _FIELDS,
    "TABLE(section text,lane_no integer,item_no integer,info jsonb,body bytea)",
    "",
)
CITED = _ROUTE.signature
TYPES = tuple(field.split()[1] for field in _FIELDS.split(","))


def gateway() -> str:
    """Build only the new function. Installation belongs to the migration."""
    return f"""
CREATE FUNCTION gmi.study_cited(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{_FIELDS})
RETURNS {_ROUTE.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $cited$
DECLARE
    approved text;
    original_study uuid;
BEGIN
{authenticated(_ROUTE)}
    IF p_until IS NULL OR NOT isfinite(p_until) OR p_until>p_expires
       OR p_until<=clock_timestamp()
       OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unavailable cited custody'; END IF;
    -- The fence also recomputes the full original basis under the worker lock.
    SELECT ot.study,r.approval INTO STRICT original_study,approved
    FROM gmi.evaluation_prefixes x
    JOIN gmi.evaluation_tickets t USING(ticket)
    JOIN gmi.evaluation_tickets ot ON ot.ticket=x.original
    JOIN gmi.evaluation_rosters r ON r.study=ot.study
    JOIN gmi.evaluation_plans p ON p.study=ot.study
    JOIN gmi.evaluation_leases l ON l.ticket=x.ticket
    WHERE x.ticket=p_task AND t.study=p_study AND t.lane=1 AND ot.lane=1
        AND t.binding=p_bound AND t.stopped IS NULL AND t.opens<=clock_timestamp()
        AND x.original=p_origin AND x.first_op=p_first AND x.second_op=p_second
        AND x.consent=p_consent AND x.basis=p_basis AND x.rights=p_rights
        AND x.carry=p_carry AND x.expires=p_expires
        AND p_until<=least(l.until_at,t.deadline) AND p_until>clock_timestamp()
        AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        AND p.seal=p_old AND r.owner_id=p_owner AND p.owner_id=p_owner
        AND ot.stopped=p.withdrawn AND r.stopped=p.withdrawn
        AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets extra
            WHERE extra.study=ot.study AND extra.ticket<>ot.ticket)
        AND (SELECT array_agg(e.kind||'/'||e.position ORDER BY e.seq)
             FROM gmi.evaluation_entries e WHERE e.ticket=x.original)
             =ARRAY['collection/0','request/1','dispatch/1','response/1',
                    'request/2','dispatch/2','response/2']
        AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=x.original
            AND e.checksum IS DISTINCT FROM encode(sha256(e.content),'hex'))
        FOR SHARE OF ot,r,p;
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=original_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.seal=p_old AND r.approval=approved AND r.stopped=p.withdrawn
          AND encode(sha256(k.packet),'hex')=p_old AND p_until>clock_timestamp()
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
        WHERE t.ticket=p_origin AND t.lane=1 AND t.stopped IS NOT NULL
    ), {frame_rows(cited=True)}
    IF NOT FOUND OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
       OR p_until<=clock_timestamp()
    THEN RAISE EXCEPTION 'Expired cited custody'; END IF;
END
$cited$;
REVOKE ALL ON FUNCTION gmi.{CITED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CITED} TO gmi_authenticated_runtime;
"""
