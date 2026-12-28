"""SC173. Fence one stopped executor and preserve its entire liability."""

from game_market_intel.storage.postgresql.panel_retirement_evidence import (
    HISTORY,
    SIXTH,
)

_BOOKS = """
SELECT jsonb_build_array(gmi.evaluation_balances(u,ev.account_day)->0,
                         gmi.evaluation_balances(u,ev.account_day)->1,
         jsonb_agg(jsonb_build_array(d.day,gmi.evaluation_balances(u,d.day)->2)
                   ORDER BY d.day))
FROM gmi.daily_product_days d WHERE d.owner_user_id=u AND d.day=ANY(days)
"""

# Insert only into the two journals. Both grants and policies exist solely
# inside the DDL transaction. Never install a callable write function.
_I = """(singleton,owner_id,study,ticket,operation,contact,seal,head,account_day,
          checked,withdrawn,isolated_at,decision_pin,before_balances,after_balances)"""
_A = """(operation,singleton,owner_id,account_day,units,assessed_at,
          decision_pin,before_balances,after_balances)"""

TRANSFER = (
    f"""
SET LOCAL jit=off;
SET LOCAL join_collapse_limit=4;
SET LOCAL from_collapse_limit=4;
SET LOCAL ROLE gmi_schema_owner;
GRANT INSERT {_I} ON gmi.evaluation_panel_isolations TO gmi_auth_function_owner;
GRANT INSERT {_A} ON gmi.evaluation_panel_assessments TO gmi_auth_function_owner;
CREATE POLICY sixth_retire ON gmi.evaluation_panel_isolations
 FOR INSERT TO gmi_auth_function_owner WITH CHECK (
    singleton=6 AND owner_id=current_setting('gmi.six_owner')::uuid
    AND operation=(current_setting('gmi.six_row')::jsonb->>2)::uuid
    AND seal=(current_setting('gmi.six_row')::jsonb->>5)
    AND decision_pin=current_setting('gmi.six_isolation'));
CREATE POLICY sixth_protect ON gmi.evaluation_panel_assessments
 FOR INSERT TO gmi_auth_function_owner WITH CHECK (
    singleton=6 AND owner_id=current_setting('gmi.six_owner')::uuid
    AND operation=(current_setting('gmi.six_row')::jsonb->>2)::uuid
    AND decision_pin=current_setting('gmi.six_decision'));
SET LOCAL ROLE gmi_auth_function_owner;
DO $six$
DECLARE
    previous_owner text:=current_setting('app.current_user_id',true);
    u uuid:=current_setting('gmi.six_owner')::uuid;
    target jsonb:=current_setting('gmi.six_row')::jsonb;
    op uuid:=(target->>2)::uuid;
    snapshot jsonb:=current_setting('gmi.six_books')::jsonb;
    hist text:=current_setting('gmi.six_history');
    isolation_pin text:=current_setting('gmi.six_isolation');
    risk_pin text:=current_setting('gmi.six_decision');
    expiry timestamptz:=current_setting('gmi.six_until')::timestamptz;
    unit constant bigint:=255076000;
    ev record; days date[]; n integer;
    initial jsonb; mid jsonb; closing jsonb; expected jsonb;
BEGIN
    IF current_user<>'gmi_auth_function_owner'
       OR current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id()::text IS DISTINCT FROM
          current_setting('gmi.six_schema_xid')
       OR op IS NULL OR NOT isfinite(expiry) OR expiry<=clock_timestamp()
       OR (SELECT count(DISTINCT pin)
           FROM unnest(ARRAY[hist,isolation_pin,risk_pin]) pin
           WHERE pin ~ '^[0-9a-f]{{64}}$' AND pin<>repeat('0',64)
             AND pin<>(target->>5))<>3
    THEN RAISE EXCEPTION 'Scope' USING ERRCODE='B6001'; END IF;
    PERFORM set_config('app.current_user_id',u::text,true);
    IF gmi.lock_daily_product_execution(u) IS NOT TRUE
       OR NOT EXISTS (SELECT FROM gmi.product_queue_control
          WHERE singleton=1 AND NOT accepting AND NOT claiming)
       OR EXISTS (SELECT FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR EXISTS (SELECT FROM gmi.model_queue
          WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS (SELECT FROM gmi.source_turns WHERE state IN ('waiting','running'))
       OR EXISTS (SELECT FROM gmi.model_recovery_jobs WHERE state='leased')
       OR EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
       OR EXISTS (SELECT FROM gmi.evaluation_rosters WHERE stopped IS NULL)
    THEN RAISE EXCEPTION 'Not idle' USING ERRCODE='B6002'; END IF;

    IF (SELECT count(*) FROM gmi.evaluation_panel_isolations)<>5
       OR (SELECT count(*) FROM gmi.evaluation_panel_assessments)<>5
       OR ({HISTORY}) IS DISTINCT FROM hist
       OR NOT EXISTS (
         SELECT FROM gmi.evaluation_panel_isolations i
         JOIN gmi.evaluation_panel_assessments a
           USING(singleton,operation,owner_id,account_day)
         WHERE i.owner_id=u AND i.operation<>op AND i.singleton BETWEEN 1 AND 5
           AND a.units=unit AND a.assessed_at
           BETWEEN i.isolated_at AND clock_timestamp()
           AND i.xmin<>pg_current_xact_id()::xid AND a.xmin<>pg_current_xact_id()::xid
           AND i.decision_pin NOT IN (isolation_pin,risk_pin)
           AND a.decision_pin NOT IN (isolation_pin,risk_pin)
         HAVING count(*)=5 AND count(DISTINCT i.decision_pin)=5
           AND count(DISTINCT a.decision_pin)=1 AND count(DISTINCT i.account_day)=2
           AND max(i.account_day) FILTER (WHERE i.singleton<=2)
               <min(i.account_day) FILTER (WHERE i.singleton>2))
    THEN RAISE EXCEPTION 'Historical binding' USING ERRCODE='B6003'; END IF;

    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1
        AND NOT enabled AND active_count=1 AND held_units=unit FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Site guard' USING ERRCODE='B6004'; END IF;
    {SIXTH}
    IF ev.slot_bound IS NOT TRUE
    THEN RAISE EXCEPTION 'Position budget' USING ERRCODE='B6020'; END IF;
    IF ev.day_bound IS NOT TRUE
    THEN RAISE EXCEPTION 'Day binding' USING ERRCODE='B6021'; END IF;
    IF ev.manifest IS DISTINCT FROM target OR ev.operation IS DISTINCT FROM op
       OR ev.checked IS NULL OR ev.withdrawn IS NULL
       OR EXISTS (SELECT FROM gmi.evaluation_results x WHERE x.operation=op)
    THEN RAISE EXCEPTION 'Target' USING ERRCODE='B6005'; END IF;

    PERFORM 1 FROM gmi.evaluation_holds h WHERE NOT EXISTS
        (SELECT FROM gmi.evaluation_results x WHERE x.operation=h.operation)
        ORDER BY h.operation FOR UPDATE;
    GET DIAGNOSTICS n=ROW_COUNT;
    IF n<>6 THEN RAISE EXCEPTION 'Pending set' USING ERRCODE='B6006'; END IF;
    PERFORM 1 FROM gmi.evaluation_contacts c
        JOIN gmi.evaluation_holds h USING(operation)
        WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x
                          WHERE x.operation=h.operation)
        ORDER BY h.operation FOR UPDATE OF c;
    GET DIAGNOSTICS n=ROW_COUNT;
    IF n<>6 OR (SELECT count(*) FROM gmi.evaluation_panel_isolations i
        JOIN gmi.evaluation_holds h ON h.operation=i.operation
        JOIN gmi.evaluation_contacts c ON c.operation=i.operation
          AND c.contact=i.contact
        JOIN gmi.evaluation_postings d ON d.operation=i.operation
          AND d.account_day=i.account_day
        JOIN gmi.evaluation_positions v ON v.operation=i.operation AND v.ticket=i.ticket
        JOIN gmi.evaluation_tickets t ON t.ticket=i.ticket AND t.study=i.study
        JOIN gmi.evaluation_plans p ON p.study=i.study AND p.owner_id=u
        WHERE c.ordinal=0 AND c.head=i.head AND c.checked=i.checked
          AND c.status IS NULL AND c.received IS NULL AND c.fingerprint IS NULL
          AND h.dispatched IS NOT NULL AND h.response_id IS NULL
          AND h.account_day=i.account_day AND d.reason='reserve'
          AND d.held_change=unit AND d.spent_change=0 AND d.balances=i.before_balances
          AND t.stopped=i.withdrawn AND p.withdrawn=i.withdrawn AND p.seal=i.seal
          AND gmi.evaluation_tip(t.ticket)=i.head
          AND NOT EXISTS (SELECT FROM gmi.evaluation_results x
              WHERE x.operation=i.operation))<>5
       OR EXISTS (SELECT FROM gmi.evaluation_postings d WHERE d.reason<>'reserve'
          AND (d.operation=op OR d.operation IN (
            SELECT operation FROM gmi.evaluation_panel_isolations)))
    THEN RAISE EXCEPTION 'New evidence' USING ERRCODE='B6007'; END IF;
"""
    f"""
    PERFORM 1 FROM gmi.research_cost_owners
        WHERE owner_user_id=u AND active_count=1 AND held_units=unit FOR UPDATE;
    IF NOT FOUND OR EXISTS (SELECT FROM gmi.research_cost_owners
         WHERE owner_user_id<>u AND (held_units<>0 OR active_count<>0))
       OR (SELECT sum(assessed_units) FROM gmi.research_cost_owners)
          IS DISTINCT FROM (SELECT assessed_units FROM gmi.research_cost_control
                            WHERE singleton=1)
    THEN RAISE EXCEPTION 'Owner or site' USING ERRCODE='B6008'; END IF;

    SELECT array_agg(day_key ORDER BY day_key) INTO days FROM (
        SELECT account_day AS day_key FROM gmi.evaluation_panel_isolations
        UNION SELECT ev.account_day) d;
    PERFORM 1 FROM gmi.daily_product_days WHERE owner_user_id=u AND day=ANY(days)
        ORDER BY day FOR UPDATE;
    GET DIAGNOSTICS n=ROW_COUNT;
    IF n<>3 OR days[3] IS DISTINCT FROM ev.account_day
       OR (SELECT count(*) FROM gmi.daily_product_days
        WHERE owner_user_id=u AND day=ANY(days))<>n
       OR ({_BOOKS}) IS DISTINCT FROM snapshot
       OR EXISTS (
          SELECT FROM (
              SELECT DISTINCT ON (account_day) account_day,after_balances
              FROM gmi.evaluation_panel_assessments
              ORDER BY account_day,singleton DESC
          ) q WHERE q.after_balances->2 IS DISTINCT FROM
              gmi.evaluation_balances(u,q.account_day)->2)
    THEN RAISE EXCEPTION 'Original day' USING ERRCODE='B6009'; END IF;

    initial:=gmi.evaluation_balances(u,ev.account_day);
    IF initial IS DISTINCT FROM ev.balances
       OR (initial->2->>0)::bigint IS DISTINCT FROM unit
       OR (initial->0->>2)::bigint<5*unit OR (initial->1->>2)::bigint<5*unit
       OR NOT EXISTS (SELECT FROM gmi.evaluation_panel_assessments a
          WHERE a.singleton=5 AND a.assessed_at<=ev.checked
            AND a.after_balances->0->2=initial->0->2
            AND a.after_balances->1->2=initial->1->2
            AND (a.after_balances->0->>1)::bigint<=(initial->0->>1)::bigint
            AND (a.after_balances->1->>1)::bigint<=(initial->1->>1)::bigint)
       OR ev.prior IS DISTINCT FROM jsonb_build_array(
          jsonb_build_array(0,initial->0->1,initial->0->2,0),
          jsonb_build_array(0,initial->1->1,initial->1->2,0),
          jsonb_build_array(0,initial->2->1,initial->2->2))
    THEN RAISE EXCEPTION 'Original exposure' USING ERRCODE='B6010'; END IF;
    IF clock_timestamp()>=expiry
    THEN RAISE EXCEPTION 'Expired' USING ERRCODE='B6011'; END IF;
    UPDATE gmi.research_cost_control SET active_count=0
        WHERE singleton=1 AND NOT enabled AND active_count=1 AND held_units=unit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Site active' USING ERRCODE='B6012'; END IF;
    UPDATE gmi.research_cost_owners SET active_count=0
        WHERE owner_user_id=u AND active_count=1 AND held_units=unit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Owner active' USING ERRCODE='B6013'; END IF;
    mid:=gmi.evaluation_balances(u,ev.account_day);
    IF mid IS DISTINCT FROM jsonb_set(jsonb_set(initial,'{{0,3}}','0'),'{{1,3}}','0')
    THEN RAISE EXCEPTION 'Isolation delta' USING ERRCODE='B6014'; END IF;
    INSERT INTO gmi.evaluation_panel_isolations {_I}
        VALUES (6,u,ev.study,ev.ticket,op,ev.contact,target->>5,ev.head,ev.account_day,
                ev.checked,ev.withdrawn,clock_timestamp(),isolation_pin,initial,mid);

    UPDATE gmi.research_cost_control SET held_units=0,assessed_units=assessed_units+unit
        WHERE singleton=1 AND NOT enabled AND active_count=0 AND held_units=unit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Site risk' USING ERRCODE='B6015'; END IF;
    UPDATE gmi.research_cost_owners SET held_units=0,assessed_units=assessed_units+unit
        WHERE owner_user_id=u AND active_count=0 AND held_units=unit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Owner risk' USING ERRCODE='B6016'; END IF;
    UPDATE gmi.daily_product_days d SET usage=d.usage||jsonb_build_object(
        'held_units',0,'assessed_units',
        coalesce((d.usage->>'assessed_units')::bigint,0)+unit)
        WHERE d.owner_user_id=u AND d.day=ev.account_day
          AND (d.usage->>'held_units')::bigint=unit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Day risk' USING ERRCODE='B6017'; END IF;
    closing:=gmi.evaluation_balances(u,ev.account_day);
    expected:=mid;
    FOR k IN 0..2 LOOP
        expected:=jsonb_set(jsonb_set(expected,ARRAY[k::text,'0'],
            to_jsonb((mid->k->>0)::bigint-unit)),ARRAY[k::text,'2'],
            to_jsonb((mid->k->>2)::bigint+unit));
    END LOOP;
    IF closing IS DISTINCT FROM expected
       OR ({_BOOKS}) IS DISTINCT FROM jsonb_build_array(closing->0,closing->1,(
           SELECT jsonb_agg(CASE WHEN (j.v->>0)::date=ev.account_day
               THEN jsonb_build_array(ev.account_day,closing->2)
               ELSE j.v END ORDER BY j.ord)
           FROM jsonb_array_elements(snapshot->2) WITH ORDINALITY AS j(v,ord)))
       OR (SELECT sum(assessed_units) FROM gmi.research_cost_owners)
          IS DISTINCT FROM (SELECT assessed_units FROM gmi.research_cost_control
                            WHERE singleton=1)
    THEN RAISE EXCEPTION 'Risk delta' USING ERRCODE='B6018'; END IF;
    INSERT INTO gmi.evaluation_panel_assessments {_A}
        VALUES (op,6,u,ev.account_day,unit,clock_timestamp(),risk_pin,mid,closing);
    IF ({HISTORY}) IS DISTINCT FROM hist OR NOT EXISTS (
        SELECT FROM gmi.evaluation_panel_isolations i
        JOIN gmi.evaluation_panel_assessments a
           USING(singleton,operation,owner_id,account_day)
        WHERE i.singleton=6 AND i.operation=op AND i.owner_id=u
          AND i.account_day=ev.account_day
          AND i.xmin=pg_current_xact_id()::xid AND a.xmin=i.xmin
          AND i.isolated_at<=a.assessed_at AND a.assessed_at<expiry
          AND i.decision_pin=isolation_pin AND a.decision_pin=risk_pin
          AND i.before_balances=initial AND i.after_balances=mid
          AND a.before_balances=mid AND a.after_balances=closing AND a.units=unit)
    THEN RAISE EXCEPTION 'Audit chain' USING ERRCODE='B6019'; END IF;
    PERFORM set_config('app.current_user_id',coalesce(previous_owner,''),true);
    IF clock_timestamp()>=expiry
    THEN RAISE EXCEPTION 'Expired' USING ERRCODE='B6011'; END IF;
END $six$;
SET LOCAL ROLE gmi_schema_owner;
DROP POLICY sixth_protect ON gmi.evaluation_panel_assessments;
DROP POLICY sixth_retire ON gmi.evaluation_panel_isolations;
REVOKE INSERT {_A} ON gmi.evaluation_panel_assessments FROM gmi_auth_function_owner;
REVOKE INSERT {_I} ON gmi.evaluation_panel_isolations FROM gmi_auth_function_owner;
RESET ROLE;
"""
)
