"""Atomic transfers between held, assessed and actual amounts for the original day."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# ruff: noqa: E501

ASSESS = """
CREATE FUNCTION gmi.assess_model_followup(p_case uuid,p_stamp timestamptz) RETURNS boolean
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $assess$
DECLARE f gmi.model_followups%ROWTYPE; a gmi.daily_product_attempts%ROWTYPE; scope jsonb;
    usage jsonb; stages jsonb; charge jsonb; changed jsonb; index_no integer; amount bigint; receipt jsonb;
BEGIN
    SELECT * INTO STRICT f FROM gmi.model_followups WHERE case_id=p_case FOR UPDATE;
    IF f.state='assessed' THEN RETURN true; END IF;
    IF f.state<>'overdue' OR f.escalated_at IS NULL OR p_stamp<f.escalated_at+interval '168 hours'
       OR NOT f.scope_matched OR f.conflict OR f.assessed_at IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.model_cost_recoveries t WHERE (t.kind,t.operation_id,t.stage)=(f.kind,f.operation_id,f.stage))
    THEN RETURN false; END IF;
    scope:=gmi.model_followup_scope(f.kind,f.operation_id,f.stage);
    IF scope->>'matched' IS DISTINCT FROM 'true' OR scope->>'product_ended' IS DISTINCT FROM 'true'
       OR scope->>'owner_user_id' IS DISTINCT FROM f.owner_user_id::text
       OR scope->>'product_request_id' IS DISTINCT FROM f.attempt_id::text
    THEN RETURN false; END IF;
    amount:=f.original_units;
    PERFORM 1 FROM gmi.users WHERE user_id=f.owner_user_id FOR UPDATE;
    SELECT * INTO STRICT a FROM gmi.daily_product_attempts WHERE owner_user_id=f.owner_user_id AND attempt_id=f.attempt_id FOR UPDATE;
    SELECT d.usage INTO STRICT usage FROM gmi.daily_product_days d WHERE d.owner_user_id=f.owner_user_id AND d.day=a.day FOR UPDATE;
    stages:=a.state->'stages';
    SELECT (ordinal-1)::integer,value INTO STRICT index_no,charge FROM jsonb_array_elements(stages)
        WITH ORDINALITY AS charges(value,ordinal) WHERE value#>>'{execution,kind}'=f.kind
        AND value#>'{execution,request}'=scope->'binding';
    IF charge->>'state' NOT IN ('uncertain','unconfirmed') OR charge->>'actual_units' IS NOT NULL
       OR charge->>'budget_assessment' IS NOT NULL OR (charge->>'reserved_units')::bigint IS DISTINCT FROM amount
       OR usage->>'held_units' IS NULL OR (usage->>'held_units')::bigint<amount
    THEN RAISE EXCEPTION 'Unconfirmed model assessment balance.'; END IF;
    -- Prior verified binding proves invocation separately from actual cost.
    IF charge->>'state'='unconfirmed' THEN
        PERFORM gmi.reconcile_daily_product(f.kind,f.operation_id,f.stage);
        SELECT * INTO STRICT a FROM gmi.daily_product_attempts WHERE owner_user_id=f.owner_user_id AND attempt_id=f.attempt_id;
        SELECT d.usage INTO STRICT usage FROM gmi.daily_product_days d WHERE d.owner_user_id=f.owner_user_id AND d.day=a.day;
        stages:=a.state->'stages'; charge:=stages->index_no;
        IF charge->>'state' IS DISTINCT FROM 'uncertain' THEN RETURN false; END IF;
    END IF;
    receipt:=jsonb_build_object('case_id',p_case,'assessed_at',p_stamp,'units',amount,
        'request_sha256',scope#>>'{binding,request_sha256}');
    changed:=jsonb_set(a.state,ARRAY['stages',index_no::text,'budget_assessment'],receipt,true);
    UPDATE gmi.research_cost_control SET held_units=held_units-amount,assessed_units=assessed_units+amount
        WHERE singleton=1 AND held_units>=amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'Shared assessment balance unavailable.'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=held_units-amount,assessed_units=assessed_units+amount
        WHERE owner_user_id=f.owner_user_id AND held_units>=amount;
    IF NOT FOUND THEN RAISE EXCEPTION 'Owner assessment balance unavailable.'; END IF;
    UPDATE gmi.daily_product_days d SET usage=d.usage || jsonb_build_object('held_units',(d.usage->>'held_units')::bigint-amount,
        'assessed_units',coalesce((d.usage->>'assessed_units')::bigint,0)+amount)
        WHERE d.owner_user_id=f.owner_user_id AND d.day=a.day;
    UPDATE gmi.model_followups SET state='assessed',assessed_at=p_stamp WHERE case_id=p_case;
    UPDATE gmi.daily_product_attempts SET state=changed,revision=a.revision+1,updated_at=p_stamp
        WHERE owner_user_id=f.owner_user_id AND attempt_id=f.attempt_id;
    INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
        VALUES(f.owner_user_id,f.attempt_id,a.revision+1,'reconcile',changed,p_stamp);
    RETURN true;
END $assess$;
"""


def model_settlement(previous: str) -> str:
    """Replace an assessment with actual usage in the same existing transaction."""
    value = replace_once(
        previous,
        "    original_reserved bigint;",
        "    budget_assessed bigint:=0;\n    original_reserved bigint;",
    )
    value = replace_once(
        value,
        "    released:=(historical_hold->>'held_units')::bigint;",
        """    released:=(historical_hold->>'held_units')::bigint;
    SELECT c.original_units INTO budget_assessed FROM gmi.model_followups c WHERE c.state='assessed'
        AND (c.kind,c.operation_id,c.stage,c.owner_user_id)=(p_kind,p_operation,p_stage,owner_id);
    budget_assessed:=COALESCE(budget_assessed,0);
    IF budget_assessed>0 THEN
        IF budget_assessed IS DISTINCT FROM original_reserved OR released<>original_reserved
            OR account.assessed_units<budget_assessed OR control.assessed_units<budget_assessed
        THEN RAISE EXCEPTION 'Model assessment balance conflict.'; END IF;
        released:=0;
    END IF;""",
    )
    value = replace_once(
        value,
        "OR (released=0 AND (historical_hold->'disposition'->>'action'",
        "OR (released=0 AND budget_assessed=0 AND (historical_hold->'disposition'->>'action'",
    )
    value = replace_once(
        value,
        "actor_sha256,historical_risk_revision)",
        "actor_sha256,historical_risk_revision,assessed_case_id)",
    )
    value = replace_once(
        value,
        "(historical_hold->'disposition'->>'revision')::integer)",
        """(historical_hold->'disposition'->>'revision')::integer,
        (SELECT c.case_id FROM gmi.model_followups c WHERE budget_assessed>0 AND c.state='assessed'
            AND (c.kind,c.operation_id,c.stage,c.owner_user_id)=(p_kind,p_operation,p_stage,owner_id)))""",
    )
    for table in ("research_cost_control", "research_cost_owners"):
        value = replace_once(
            value,
            f"UPDATE gmi.{table} SET held_units=held_units-released,",
            f"UPDATE gmi.{table} SET assessed_units=assessed_units-budget_assessed,held_units=held_units-released,",
        )
    return value


def daily_settlement(previous: str) -> str:
    value = replace_once(
        previous,
        "paid_before boolean; released bigint:=0;",
        "assessed bigint:=0; paid_before boolean; released bigint:=0;",
    )
    value = replace_once(
        value,
        "        action_name:='reconcile';",
        """        IF charge->>'budget_assessment' IS NOT NULL THEN
            assessed:=(charge#>>'{budget_assessment,units}')::bigint;
            IF assessed IS DISTINCT FROM released OR receipt.released_units<>0
               OR NOT EXISTS(SELECT 1 FROM gmi.model_followups f WHERE f.assessed_at IS NOT NULL
                 AND (f.kind,f.operation_id,f.stage,f.owner_user_id)=(p_kind,p_operation,p_stage,attempt.owner_user_id)
                 AND f.case_id::text=charge#>>'{budget_assessment,case_id}' AND f.original_units=assessed)
            THEN RAISE EXCEPTION 'Late model assessment receipt differs.'; END IF;
            released:=0;
        END IF;
        action_name:='reconcile';""",
    )
    return replace_once(
        value,
        "    daily_usage:=daily_usage || jsonb_build_object(",
        """    IF assessed>0 THEN
        IF daily_usage->>'assessed_units' IS NULL OR (daily_usage->>'assessed_units')::bigint<assessed
        THEN RAISE EXCEPTION 'Late model assessment balance unavailable.'; END IF;
        daily_usage:=daily_usage || jsonb_build_object('assessed_units',(daily_usage->>'assessed_units')::bigint-assessed);
    END IF;
    daily_usage:=daily_usage || jsonb_build_object(""",
    )
