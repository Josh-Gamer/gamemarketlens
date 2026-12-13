"""Capture the exact daily policy and three balances at the cost gates.

Audit evidence is append-only and private. The effective daily ceiling is
recomputed from the enrollment. No product policy row is updated.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

RISK = "evaluation_risk(uuid,uuid,uuid,text,bigint)"


def definitions() -> str:
    amounts = ",".join(map(str, charges()))
    return f"""
CREATE TABLE gmi.evaluation_risk_checks (
    ticket uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    operation uuid REFERENCES gmi.evaluation_positions(operation),
    reason text NOT NULL CHECK(reason IN ('admit','reserve','dispatch','confirm')),
    checked timestamptz NOT NULL CHECK(isfinite(checked)),
    policy_id text NOT NULL CHECK(length(policy_id) BETWEEN 1 AND 256),
    ordinary bigint NOT NULL CHECK(ordinary>=0),
    day_receipt text CHECK(day_receipt ~ '^[a-f0-9]{{64}}$'),
    effective bigint NOT NULL CHECK(effective>=0),
    owner_limit bigint CHECK(owner_limit>=0),
    site_limit bigint CHECK(site_limit>=0),
    exposure bigint NOT NULL CHECK(exposure>0),
    balances jsonb NOT NULL CHECK(jsonb_typeof(balances)='array'
        AND jsonb_array_length(balances)=3),
    CHECK((reason='admit')=(operation IS NULL)),
    CHECK(day_receipt IS NOT NULL OR ordinary=effective),
    UNIQUE NULLS NOT DISTINCT(ticket,operation,reason)
);
{_protect("evaluation_risk_checks")}

CREATE FUNCTION gmi.evaluation_risk(
    who uuid,task uuid,op uuid,stage text,amount bigint
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $risk$
DECLARE
    batch uuid; proof text; ver text; ordinary bigint; effective bigint;
    account bigint; site bigint; stamp timestamptz; d date;
    balances jsonb; available bigint; required bigint; i integer;
    v gmi.evaluation_positions%ROWTYPE;
BEGIN
    stamp:=clock_timestamp(); d:=stamp::date;
    SELECT t.study,r.day_receipt INTO STRICT batch,proof
        FROM gmi.evaluation_tickets t JOIN gmi.evaluation_rosters r USING(study)
        WHERE t.ticket=task AND t.stopped IS NULL AND t.opens<=stamp
          AND t.deadline>stamp AND r.owner_id=who AND r.stopped IS NULL;
    SELECT active_version INTO STRICT ver FROM gmi.daily_product_control
        WHERE singleton=1;
    ordinary:=(gmi.read_owned_daily_product_allowance(who,d,ver)
        #>>'{{limits,risk_units}}')::bigint;
    effective:=(gmi.evaluation_limits(who,batch,d,ver)->>'risk_units')::bigint;
    SELECT o.limit_units,c.limit_units INTO STRICT account,site
        FROM gmi.research_cost_owners o CROSS JOIN gmi.research_cost_control c
        WHERE o.owner_user_id=who AND o.eligible AND c.singleton=1 AND c.enabled;
    balances:=gmi.evaluation_balances(who,d);
    -- A hold is already reflected in each observed balance. Only admission
    -- requires additional headroom for unreserved work.
    IF op IS NOT NULL THEN
        SELECT p.* INTO STRICT v FROM gmi.evaluation_positions p
            JOIN gmi.evaluation_holds h USING(operation)
            WHERE p.ticket=task AND p.operation=op AND h.account_day=d
              AND (h.dispatched IS NULL)=(stage='reserve')
              AND NOT EXISTS (SELECT FROM gmi.evaluation_results WHERE operation=op);
        IF amount IS DISTINCT FROM (ARRAY[{amounts}]::bigint[])[v.slot]
           OR gmi.evaluation_within(who,batch,v.sample,v.slot,amount)
                IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Position exposure changed'; END IF;
    END IF;
    FOR i IN 0..2 LOOP
        available:=CASE i WHEN 0 THEN account WHEN 1 THEN site ELSE effective END;
        required:=(balances->i->>0)::bigint+(balances->i->>1)::bigint
            +(balances->i->>2)::bigint+CASE WHEN op IS NULL THEN amount ELSE 0 END;
        IF required IS NULL OR required<0 OR required>available
           OR (op IS NOT NULL AND (balances->i->>0)::bigint<amount)
        THEN RAISE EXCEPTION 'Insufficient remaining coverage'; END IF;
    END LOOP;
    IF clock_timestamp()::date<>d
    THEN RAISE EXCEPTION 'UTC day changed'; END IF;
    INSERT INTO gmi.evaluation_risk_checks VALUES(task,op,stage,stamp,ver,ordinary,
        proof,effective,account,site,amount,balances);
    RETURN true;
END
$risk$;
REVOKE ALL ON FUNCTION gmi.{RISK} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{RISK} TO gmi_auth_function_owner;
"""
