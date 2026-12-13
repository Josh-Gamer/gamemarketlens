"""Day policy and cross-day exposure checks for the internal study ledger.

No product policy changes or role grants. The immutable roster is inserted
only by exact packet registration, following an independent mandate. The
ordinary allowance must still exist. Only the approved daily risk field
can differ, and only for the current owner and study.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import PHASES

LIMITS = "evaluation_limits(uuid,uuid,date,text)"
WITHIN = "evaluation_within(uuid,uuid,uuid,integer,bigint)"


def definitions() -> str:
    phases = ",\n".join(
        f"({j},{start},{end},{sum(charges()[start - 1 : end])}::bigint)"
        for j, (start, end) in enumerate(PHASES)
    )
    return f"""
CREATE FUNCTION gmi.evaluation_limits(
    who uuid,study_id uuid,d date,ver text
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $limits$
DECLARE
    cfg jsonb; limits jsonb; proof text; approved text; ceiling bigint;
BEGIN
    IF who IS DISTINCT FROM nullif(current_setting('app.current_user_id',true),'')::uuid
       OR d IS DISTINCT FROM clock_timestamp()::date
       OR gmi.designated_test_account(who) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Not an active study account'; END IF;
    limits:=gmi.read_owned_daily_product_allowance(who,d,ver)->'limits';
    IF jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number'
       OR (limits->>'risk_units')::bigint<0
    THEN RAISE EXCEPTION 'Missing daily policy'; END IF;
    SELECT r.budget,r.day_receipt,r.approval INTO STRICT cfg,proof,approved
        FROM gmi.evaluation_rosters r WHERE r.study=study_id AND r.owner_id=who
        AND r.stopped IS NULL AND clock_timestamp()>=r.opens
        AND clock_timestamp()<r.deadline;
    IF cfg IS NULL AND proof IS NULL THEN RETURN limits; END IF;
    IF cfg->>'version' IS DISTINCT FROM 'paired-budget-v1'
       OR cfg->>'owner' IS DISTINCT FROM who::text
       OR cfg->>'study' IS DISTINCT FROM study_id::text
       OR cfg->>'approval' IS DISTINCT FROM approved
    THEN RAISE EXCEPTION 'Foreign study budget'; END IF;
    IF proof IS NULL AND cfg->'daily'='null'::jsonb THEN RETURN limits; END IF;
    ceiling:=(cfg#>>'{{daily,nano}}')::bigint;
    IF proof IS NULL OR cfg#>>'{{daily,receipt}}' IS DISTINCT FROM proof
       OR cfg#>>'{{daily,version}}' IS DISTINCT FROM 'controlled-day-v1'
       OR jsonb_typeof(cfg#>'{{daily,nano}}') IS DISTINCT FROM 'number'
       OR ceiling IS NULL OR ceiling NOT BETWEEN 1 AND 9000000000000000
    THEN RAISE EXCEPTION 'Missing independent day authority'; END IF;
    RETURN jsonb_set(limits,'{{risk_units}}',to_jsonb(ceiling),false);
END
$limits$;
REVOKE ALL ON FUNCTION gmi.{LIMITS} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{LIMITS} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_within(
    who uuid,study_id uuid,subject uuid,pos integer,due bigint
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $within$
DECLARE
    roster gmi.evaluation_rosters%ROWTYPE;
    cfg jsonb; period record;
    prior bigint; category bigint; section bigint;
BEGIN
    SELECT * INTO STRICT roster FROM gmi.evaluation_rosters
        WHERE study=study_id AND owner_id=who AND stopped IS NULL;
    IF due IS NULL OR due<=0 OR subject IS NULL OR NOT subject=ANY(roster.samples)
       OR pos IS NULL OR pos NOT BETWEEN 1 AND 41 THEN RETURN false; END IF;
    cfg:=roster.budget;
    -- Legacy isolated ledgers have no budget and cannot use a day override.
    IF cfg IS NULL THEN RETURN roster.day_receipt IS NULL; END IF;
    SELECT * INTO STRICT period FROM (VALUES
{phases}
        ) AS s(idx,lo,hi,maximum) WHERE pos BETWEEN s.lo AND s.hi;
    -- No date filter. Other unsettled holds block advancement in evaluation_money.
    -- At dispatch the current reservation is already in all three balances.
    SELECT coalesce(sum(r.consumed),0),
        coalesce(sum(r.consumed) FILTER (WHERE (v.slot<=23)=(pos<=23)),0),
        coalesce(sum(r.consumed) FILTER (WHERE v.sample=subject
            AND v.slot BETWEEN period.lo AND period.hi),0)
    INTO prior,category,section FROM gmi.evaluation_results r
        JOIN gmi.evaluation_positions v USING(operation)
        JOIN gmi.evaluation_tickets t USING(ticket)
        WHERE t.study=study_id;
    RETURN (due<=(cfg->'items'->>(pos-1))::bigint
        AND section+due<=least(period.maximum,
            (cfg->'phases'->>period.idx)::bigint)
        AND (cfg->'phases'->>period.idx) IS NOT NULL
        AND prior+due<=(cfg->>'total')::bigint
        AND prior+due<=roster.research+roster.review
        AND category+due<=CASE WHEN pos<=23 THEN (cfg->>'research')::bigint
            ELSE (cfg->>'review')::bigint END
        AND category+due<=CASE WHEN pos<=23 THEN roster.research
            ELSE roster.review END) IS TRUE;
END
$within$;
REVOKE ALL ON FUNCTION gmi.{WITHIN} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{WITHIN} TO gmi_auth_function_owner;
"""
