"""SC170. Authenticate a locate miss before reading registered receipts.

The application supplies only pins from its admitted private deployment.
Preview and execution have distinct identities. Neither an expired window nor
an incomplete registration can be recovered by interpreting snapshot errors.
"""

READ = (
    "study_panel_phase(uuid,uuid,text,text,uuid,text,text,timestamptz,uuid,text,"
    "timestamptz,text,text,text,text,jsonb)"
)
DEFINITION = (
    """
CREATE FUNCTION gmi.study_panel_phase(
    p_owner uuid,p_study uuid,p_seal text,p_release text,p_trial uuid,
    p_scope text,p_approval text,p_deadline timestamptz,p_task uuid,p_history text,
    p_opens timestamptz,p_preview text,p_projection text,p_ledger text,
    p_protocol text,p_budget jsonb
) RETURNS text LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $phase$
DECLARE result text;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
       OR p_owner IS NULL OR p_owner IS DISTINCT FROM
         nullif(current_setting('app.current_user_id',true),'')::uuid
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
       OR (SELECT count(DISTINCT x) FROM unnest(ARRAY[
             p_owner,p_study,p_trial,p_task]) AS ids(x)
             WHERE x<>'00000000-0000-0000-0000-000000000000'::uuid)<>4
       OR p_release IS NULL OR p_release !~ '^[a-f0-9]{40}$'
       OR (SELECT count(*) FROM unnest(ARRAY[
             p_scope,p_seal,p_approval,p_history,p_preview,p_projection,
             p_ledger,p_protocol]) AS pins(x)
             WHERE x ~ '^[a-f0-9]{64}$' AND x<>repeat('0',64))<>8
       OR p_deadline IS NULL OR NOT isfinite(p_deadline)
       OR p_opens IS NULL OR NOT isfinite(p_opens) OR p_opens>clock_timestamp()
       OR p_deadline<=clock_timestamp() OR p_deadline>p_opens+interval '3 hours'
       OR p_budget IS NULL OR octet_length(p_budget::text)>8192
       OR (p_budget->>'owner'=p_owner::text AND p_budget->>'study'=p_study::text
           AND p_budget->>'scope'=p_scope AND p_budget->>'approval'=p_approval
           AND p_budget->>'version'='paired-budget-v1') IS NOT TRUE
       OR gmi.password_business_guard(p_owner) IS NOT TRUE
       OR gmi.designated_test_account(p_owner) IS NOT TRUE
       OR gmi.private_research_member(p_owner,p_trial) IS NOT TRUE
       OR gmi.evaluation_policy_active() IS NOT TRUE
    THEN RETURN 'denied'; END IF;

    -- A single statement image. Look for contradictory rows BEFORE
    -- interpreting absence. A partial registration is never a clean miss.
    WITH pin AS MATERIALIZED (
        SELECT b.old_study,b.old_task,b.research_paid
        FROM gmi.evaluation_panel_preview a
        JOIN gmi.evaluation_panel_r2 b ON b.singleton=8 AND b.owner_id=a.owner_id
            AND b.seal=a.old_seal AND b.ledger_pin=a.ledger_pin
            AND b.protocol_hash=p_protocol
        JOIN gmi.evaluation_plans old ON old.study=b.study AND old.withdrawn<=a.born
            AND old.owner_id=p_owner AND old.seal=b.seal AND old.trial_id=p_trial
        JOIN gmi.evaluation_panel_isolations i ON i.singleton=3
            AND i.owner_id=a.owner_id AND i.seal=b.seal AND i.decision_pin=a.decision
            AND i.study=b.study AND i.ticket=b.ticket AND i.isolated_at<=a.born
        WHERE a.singleton=5 AND a.seal=p_preview AND a.owner_id=p_owner
            AND a.release=p_release AND a.ledger_pin=p_ledger
            AND a.born<=clock_timestamp() AND a.seal<>p_seal
            AND a.study NOT IN (p_study,p_task)
            AND a.ticket NOT IN (p_study,p_task) AND a.history_pin<>p_history
            AND a.projection_pin<>p_projection
            AND (SELECT count(*) FROM gmi.evaluation_panel_preview
                WHERE singleton IN (1,2,3,4) AND owner_id=p_owner)=4
    ), m AS MATERIALIZED (
        SELECT * FROM gmi.evaluation_mandates AS current_m
        WHERE study=p_study OR seal=p_seal OR scope=p_scope
              OR budget->>'approval'=p_approval
              OR (owner_id=p_owner AND deadline>clock_timestamp() AND NOT EXISTS (
                  SELECT FROM gmi.evaluation_plans old
                  WHERE old.study=current_m.study AND old.withdrawn IS NOT NULL))
    ), p AS MATERIALIZED (
        SELECT * FROM gmi.evaluation_plans
        WHERE study=p_study OR seal=p_seal OR scope=p_scope
              OR (owner_id=p_owner AND withdrawn IS NULL)
    ), r AS MATERIALIZED (
        SELECT * FROM gmi.evaluation_rosters
        WHERE study=p_study OR approval=p_approval
    ), k AS MATERIALIZED (
        SELECT study FROM gmi.evaluation_packets WHERE study=p_study
    ), d AS MATERIALIZED (
        SELECT lane,decided FROM gmi.evaluation_decisions WHERE study=p_study
    ), g AS MATERIALIZED (
        SELECT * FROM gmi.evaluation_panel_r2
        WHERE singleton=9 OR study=p_study OR ticket=p_task OR seal=p_seal
    ), linkage AS MATERIALIZED (
        SELECT study FROM gmi.evaluation_panel_marker_receipts WHERE study=p_study
    ), t AS MATERIALIZED (
        SELECT ticket,study,lane FROM gmi.evaluation_tickets
        WHERE study=p_study OR ticket=p_task
    )
    SELECT CASE
      WHEN NOT EXISTS (SELECT FROM pin) THEN 'denied'
      WHEN (SELECT count(*) FROM m)>1 OR (SELECT count(*) FROM p)>1
        OR (SELECT count(*) FROM r)>1 OR (SELECT count(*) FROM k)>1
        OR (SELECT count(*) FROM g)>1 THEN 'inconsistent'
      WHEN EXISTS (SELECT FROM m WHERE (
          study=p_study AND owner_id=p_owner AND trial_id=p_trial
          AND seal=p_seal AND scope=p_scope AND deadline=p_deadline
          AND budget=p_budget
        ) IS NOT TRUE) THEN 'denied'
      WHEN EXISTS (SELECT FROM p WHERE (
          study=p_study AND owner_id=p_owner AND trial_id=p_trial
          AND seal=p_seal AND scope=p_scope AND deadline=p_deadline
          AND withdrawn IS NULL
          AND day_receipt IS NOT DISTINCT FROM (p_budget#>>'{daily,receipt}')
        ) IS NOT TRUE) THEN 'denied'
      WHEN EXISTS (SELECT FROM r WHERE (
          study=p_study AND owner_id=p_owner AND trial_id=p_trial
          AND deadline=p_deadline AND stopped IS NULL AND approval=p_approval
          AND opens=p_opens AND budget=p_budget
          AND cardinality(samples)=2 AND to_jsonb(samples)=p_budget->'samples'
          AND day_receipt IS NOT DISTINCT FROM (p_budget#>>'{daily,receipt}')
        ) IS NOT TRUE) THEN 'denied'
      WHEN EXISTS (SELECT FROM g WHERE (
          study=p_study AND owner_id=p_owner AND ticket=p_task
          AND seal=p_seal AND release=p_release AND approval=p_approval
          AND deadline=p_deadline AND history_pin=p_history AND singleton=9
          AND projection_pin=p_projection AND ledger_pin=p_ledger
          AND protocol_hash=p_protocol
          AND (old_study,old_task,research_paid)=(
              SELECT old_study,old_task,research_paid FROM pin)
        ) IS NOT TRUE) THEN 'denied'
      WHEN EXISTS (SELECT FROM t WHERE study<>p_study OR (lane=0)<>(ticket=p_task))
        OR EXISTS (SELECT FROM t WHERE lane=0 AND NOT EXISTS (
             SELECT FROM gmi.model_queue WHERE operation_id=p_task
              AND kind='experiment' AND owner_user_id=p_owner))
        OR (EXISTS (SELECT FROM p) AND NOT EXISTS (SELECT FROM m))
        OR (EXISTS (SELECT FROM k) <> EXISTS (SELECT FROM r))
        OR (EXISTS (SELECT FROM p) <> EXISTS (SELECT FROM d WHERE lane=-1))
        OR (SELECT count(*) FROM d WHERE lane=-1)>1
        OR EXISTS (SELECT FROM d WHERE lane NOT IN (-1,0)
            OR NOT isfinite(decided) OR decided>=p_deadline
            OR decided>clock_timestamp())
        OR EXISTS (SELECT FROM t WHERE lane=0
            AND NOT EXISTS (SELECT FROM d WHERE lane=0))
        OR EXISTS (SELECT FROM d WHERE lane=0 AND
            (decided<p_opens OR decided<(SELECT decided FROM d WHERE lane=-1)))
        OR (EXISTS (SELECT FROM r) AND NOT EXISTS (SELECT FROM p))
        OR (NOT EXISTS (SELECT FROM g) AND (EXISTS (SELECT FROM t)
            OR EXISTS (SELECT FROM d WHERE lane=0)
            OR EXISTS (SELECT FROM gmi.evaluation_source_windows WHERE study=p_study)
            OR EXISTS (SELECT FROM linkage)))
        OR (EXISTS (SELECT FROM g) AND (NOT EXISTS (SELECT FROM r)
            OR (SELECT count(*) FROM t WHERE lane IN (1,2))<>2
            OR NOT EXISTS (SELECT FROM linkage)
            OR gmi.evaluation_panel_markers(p_owner,p_study) IS NOT TRUE))
        OR (NOT EXISTS (SELECT FROM t WHERE lane=0) AND (
            EXISTS (SELECT FROM gmi.model_queue WHERE operation_id=p_task)
            OR EXISTS (SELECT FROM gmi.evaluation_panel_intents WHERE ticket=p_task)
            OR EXISTS (SELECT FROM gmi.evaluation_panel_starts WHERE ticket=p_task)))
      THEN 'inconsistent'
      WHEN EXISTS (SELECT FROM r) THEN 'registered'
      ELSE 'unregistered' END INTO STRICT result;
    IF clock_timestamp()>=p_deadline THEN RETURN 'denied'; END IF;
    RETURN result;
END
$phase$;
"""
    + f"""
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""
)
