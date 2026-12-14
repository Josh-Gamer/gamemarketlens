"""Release the exact discovery parent after a terminal, reconciled journal."""

from game_market_intel.storage.postgresql.lookup_gateway import FENCE

FINISH = "lookup_finish(uuid,text,text,integer)"


def finish() -> str:
    return f"""
CREATE FUNCTION gmi.lookup_finish(p_request uuid,p_assignment text,p_clearance text,
    p_expected integer)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $finish$
DECLARE
    a gmi.lookup_orders%ROWTYPE; final text; n integer; trial uuid;
    failed boolean; reply jsonb;
BEGIN
{FENCE}
    a:=gmi.lookup_bound(p_request,p_assignment,p_clearance);
    SELECT trial_id INTO STRICT trial FROM gmi.research_trial_discovery_runs
        WHERE operation_id=p_request AND NOT closed;
    SELECT count(*) INTO n FROM gmi.lookup_facts WHERE request=p_request;
    SELECT stage INTO final FROM gmi.lookup_facts WHERE request=p_request
        AND stage<>'withdrawn' AND worker IS NULL ORDER BY ordinal DESC LIMIT 1;
    IF n IS DISTINCT FROM p_expected OR (final IS NOT NULL AND
            final NOT IN ('cancelled','closed','rejected','unknown'))
        OR EXISTS(SELECT FROM gmi.lookup_cells WHERE request=p_request
                    AND envelope IS NOT NULL)
    THEN RAISE EXCEPTION 'Lookup still pending'; END IF;
    failed:=final IS DISTINCT FROM 'closed' OR NOT EXISTS(
            SELECT FROM gmi.lookup_facts WHERE request=p_request AND stage='observed')
        OR (SELECT count(*) FROM gmi.research_trial_discovery
            WHERE operation_id=p_request AND completed AND response_observed)<>4;
    reply:=gmi.lookup_discovery(a.owner_id,trial,p_request,
        'close',NULL,NULL,NULL,failed);
    IF reply->>'outcome' IS DISTINCT FROM 'completed'
    THEN RAISE EXCEPTION 'Discovery closure unavailable'; END IF;
    RETURN NOT failed;
END
$finish$;
REVOKE ALL ON FUNCTION gmi.{FINISH} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{FINISH} TO gmi_authenticated_runtime;
"""
