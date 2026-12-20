"""Authenticated, body-free confirmation of the committed pair and current day.

No operator privilege, original responses or issuance capability. SQL checks the
same basis as the lease fence, and a missing claim is never a valid observation.
"""

from game_market_intel.storage.postgresql.evaluation_gateway import (
    _TICKET,
    _Route,
    authenticated,
)

_ROUTE = _Route("reference", _TICKET + ",p_head text", "jsonb", "")
REFERENCE = _ROUTE.signature


def gateway() -> str:
    return f"""
CREATE FUNCTION gmi.study_reference(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{_ROUTE.fields})
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $reference$
DECLARE
    observed timestamptz; d date; ver text; ordinary bigint;
    balances jsonb; used bigint; confirmed jsonb; first_ticket uuid;
    first_stopped timestamptz; deadline timestamptz;
BEGIN
{authenticated(_ROUTE)}
    IF gmi.evaluation_active(p_owner,p_task,p_bound) IS DISTINCT FROM true
       OR p_head IS NULL OR gmi.evaluation_tip(p_task) IS DISTINCT FROM p_head
    THEN RAISE EXCEPTION 'No active reference position'; END IF;

    SELECT t.ticket,t.stopped,x.expires,
        jsonb_build_object('request',x.consent,'owner',p_owner,'origin',x.original,
            'ticket',x.ticket,'operations',jsonb_build_array(x.first_op,x.second_op),
            'old',prior.seal,'seal',p_seal,'release',p_release,'head',t.binding,
            'basis',x.basis,'rights',x.rights,'carry',x.carry,'expires',x.expires)
    INTO STRICT first_ticket,first_stopped,deadline,confirmed
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_prefixes x USING(ticket)
    JOIN gmi.evaluation_tickets earlier ON earlier.ticket=x.original
    JOIN gmi.evaluation_plans prior ON prior.study=earlier.study
    WHERE t.study=p_study AND t.lane=1 AND prior.owner_id=p_owner
        AND earlier.stopped=prior.withdrawn AND x.approved<=clock_timestamp()
        AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned();
    IF (first_ticket<>p_task AND first_stopped IS NULL)
       OR gmi.evaluation_prefix_count(p_owner,first_ticket) IS DISTINCT FROM 2
    THEN RAISE EXCEPTION 'Missing predecessor'; END IF;

    observed:=clock_timestamp(); d:=observed::date;
    SELECT active_version INTO STRICT ver FROM gmi.daily_product_control
        WHERE singleton=1;
    ordinary:=(gmi.read_owned_daily_product_allowance(p_owner,d,ver)
        #>>'{{limits,risk_units}}')::bigint;
    balances:=gmi.evaluation_balances(p_owner,d)->2;
    used:=(balances->>0)::bigint+(balances->>1)::bigint+(balances->>2)::bigint;
    IF (ordinary>=0 AND used>=0 AND clock_timestamp()::date=d
        AND clock_timestamp()<deadline AND gmi.evaluation_tip(p_task)=p_head
        AND gmi.evaluation_active(p_owner,p_task,p_bound)) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unavailable reference observation'; END IF;
    RETURN jsonb_build_object('observed',observed,'decision',confirmed,
        'used',used,'ordinary',ordinary,'ticket',p_task,'head',p_head);
END
$reference$;
REVOKE ALL ON FUNCTION gmi.{REFERENCE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{REFERENCE} TO gmi_authenticated_runtime;
"""
