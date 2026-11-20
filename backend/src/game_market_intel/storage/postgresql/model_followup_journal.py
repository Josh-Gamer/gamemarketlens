"""Cases, notifications and daily stages share their original immutable identities."""

# ruff: noqa: E501

GUARD = """
CREATE FUNCTION gmi.model_followup_stage_guard() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $guard$
DECLARE s jsonb; receipt jsonb; seen uuid[]:='{}'; item gmi.model_followups%ROWTYPE;
BEGIN
    IF TG_OP='INSERT' THEN RAISE EXCEPTION 'New attempts cannot carry an assessment.'; END IF;
    FOR s IN SELECT value FROM jsonb_array_elements(NEW.state->'stages')
        WHERE value->>'budget_assessment' IS NOT NULL LOOP
        receipt:=s->'budget_assessment';
        SELECT * INTO item FROM gmi.model_followups
            WHERE case_id=(receipt->>'case_id')::uuid AND owner_user_id=NEW.owner_user_id
              AND attempt_id=NEW.attempt_id AND operation_id=(s#>>'{execution,request,operation_id}')::uuid
              AND stage=s#>>'{execution,request,stage}' AND kind=s#>>'{execution,kind}';
        IF item.assessed_at IS NULL OR item.state NOT IN ('assessed','settled')
           OR item.case_id=ANY(seen) OR OLD.state->>'closed_at' IS NULL
           OR (receipt->>'assessed_at')::timestamptz IS DISTINCT FROM item.assessed_at
           OR receipt-'assessed_at' IS DISTINCT FROM jsonb_build_object('case_id',item.case_id,'units',item.original_units,
                'request_sha256',s#>>'{execution,request,request_sha256}')
           OR s->>'reserved_units' IS DISTINCT FROM item.original_units::text
           OR s->>'state' IS NULL OR s->>'state' NOT IN ('uncertain','settled')
        THEN RAISE EXCEPTION 'Model assessment journal evidence differs.'; END IF;
        seen:=array_append(seen,item.case_id);
    END LOOP;
    RETURN NEW;
END $guard$;
"""

ASSIGN = """
CREATE FUNCTION gmi.assign_model_followup() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $route$
BEGIN
    IF NEW.state IN ('manual','overdue','financial_exception') THEN
        SELECT g.user_id INTO NEW.assignee FROM gmi.administration_grants g JOIN gmi.users u USING(user_id)
        JOIN gmi.external_identities e ON e.user_id=g.user_id AND e.external_identity_id=g.external_identity_id
        WHERE u.role='operator_admin' AND u.status='active' AND u.deleted_at IS NULL
          AND 'manual_recovery'=ANY(g.capabilities) AND encode(sha256(convert_to(e.issuer,'UTF8')),'hex')=g.issuer_sha256
          AND encode(sha256(convert_to(e.subject,'UTF8')),'hex')=g.subject_sha256
        ORDER BY g.user_id IS DISTINCT FROM OLD.assignee,g.changed_at,g.user_id LIMIT 1;
    END IF;
    IF NEW.state='financial_exception' AND NEW.exception_at IS NULL THEN
        NEW.exception_at:=clock_timestamp(); NEW.review_due_at:=NEW.exception_at+interval '24 hours';
    END IF;
    RETURN NEW;
END $route$;
"""

NOTIFY = """
CREATE FUNCTION gmi.project_model_followup() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $notice$
DECLARE label text; stamp timestamptz; facts jsonb;
BEGIN
    IF NEW.state=OLD.state OR NEW.state IN ('inspect','confirm') THEN RETURN NEW; END IF;
    label:='followup_'||NEW.state;
    stamp:=CASE NEW.state WHEN 'manual' THEN NEW.manual_at WHEN 'overdue' THEN NEW.escalated_at
        WHEN 'financial_exception' THEN NEW.exception_at WHEN 'assessed' THEN NEW.assessed_at ELSE NEW.settled_at END;
    facts:=jsonb_build_object('case_id',NEW.case_id,'stage',NEW.stage,'reason',NEW.reason,
        'assignee',NEW.assignee,'due_at',NEW.due_at,'escalated_at',NEW.escalated_at,
        'review_due_at',NEW.review_due_at,'final_due_at',NEW.escalated_at+interval '168 hours','original_units',NEW.original_units);
    PERFORM gmi.append_administration_incident(NEW.owner_user_id,'product',NEW.attempt_id,
        'recovery',NEW.case_id::text||'/'||label,label,stamp,facts);
    RETURN NEW;
END $notice$;
"""

SETTLED = """
CREATE FUNCTION gmi.close_settled_model_followup() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $close$
BEGIN
    UPDATE gmi.model_followups SET state='settled',settled_at=clock_timestamp()
      WHERE (kind,operation_id,stage,owner_user_id)=(NEW.kind,NEW.operation_id,NEW.stage,NEW.owner_user_id)
        AND state<>'settled';
    RETURN NEW;
END $close$;
"""
