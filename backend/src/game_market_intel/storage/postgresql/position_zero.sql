SET LOCAL ROLE NONE;
SET LOCAL search_path=pg_catalog,pg_temp;
DO $predecessor$
BEGIN
    IF NOT @ZERO_TARGET@
       OR current_user<>session_user OR pg_is_in_recovery()
       OR current_setting('server_version_num')::integer NOT BETWEEN 180000 AND 189999
       OR current_setting('transaction_isolation')<>'read committed'
       OR current_setting('transaction_read_only')<>'off'
       OR current_setting('row_security')<>'on'
       OR (SELECT count(*)=1 AND bool_and(version_num='r6rt0213')
           FROM public.gmi_alembic_version) IS DISTINCT FROM true
       OR NOT EXISTS (SELECT FROM pg_roles r JOIN pg_auth_members m ON m.member=r.oid
          WHERE r.rolname=session_user AND r.rolcanlogin
            AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolbypassrls OR r.rolreplication)
            AND r.oid=(SELECT relowner FROM pg_class WHERE oid='public.gmi_alembic_version'::regclass)
            AND m.roleid='gmi_schema_owner'::regrole AND m.set_option
            AND NOT (m.inherit_option OR m.admin_option)
            AND (SELECT count(*) FROM pg_auth_members WHERE member=r.oid)=1)
       OR EXISTS (SELECT 1 FROM (VALUES(18417,1),(18413,14),(18413,15)) AS k(a,b)
           WHERE NOT EXISTS (SELECT 1 FROM pg_locks l
               WHERE l.pid=pg_backend_pid() AND l.locktype='advisory'
                 AND l.classid=k.a::oid AND l.objid=k.b::oid AND l.objsubid=2
                 AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
                 AND l.mode='ExclusiveLock' AND l.granted))
    THEN RAISE EXCEPTION 'Missing predecessor admission' USING ERRCODE='Z3400'; END IF;
END
$predecessor$;
SET LOCAL ROLE gmi_auth_function_owner;
DO $baseline$
BEGIN
    IF to_regclass('gmi.review_zero_steps') IS NOT NULL
       OR gmi.security_contract_version() IS DISTINCT FROM 'gml-security-v182-standing-return'
       OR current_user <> 'gmi_auth_function_owner'
       OR EXISTS(SELECT FROM pg_auth_members WHERE member IN
           ('gmi_auth_function_owner'::regrole,'gmi_operator_runtime'::regrole,
            'gmi_authenticated_runtime'::regrole))
       OR EXISTS(TABLE gmi.review_preparation) OR EXISTS(TABLE gmi.review_receipts)
       OR has_schema_privilege(current_user,'gmi','CREATE')
       OR (SELECT count(*) FROM pg_roles WHERE rolname IN
            ('gmi_schema_owner','gmi_auth_function_owner','gmi_operator_runtime','gmi_authenticated_runtime')
            AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR rolreplication))<>4
       OR EXISTS(SELECT FROM pg_proc WHERE pronamespace='gmi'::regnamespace
                  AND left(proname,12)='review_zero_')
    THEN RAISE EXCEPTION 'Wrong zero baseline' USING ERRCODE='Z3400'; END IF;
END
$baseline$;

SET LOCAL ROLE gmi_schema_owner;
CREATE TABLE gmi.review_zero_steps (
    step text PRIMARY KEY CHECK(step IN ('issued','claimed','taken','completed','revoked')),
    request uuid NOT NULL CHECK(request <> '00000000-0000-0000-0000-000000000000'::uuid),
    owner_id uuid NOT NULL,
    release text NOT NULL CHECK(release ~ '^[0-9a-f]{40}$'),
    scope text NOT NULL CHECK(scope ~ '^[0-9a-f]{64}$'),
    stamped timestamptz NOT NULL CHECK(isfinite(stamped)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND stamped < deadline),
    prior text NOT NULL UNIQUE CHECK(prior ~ '^[0-9a-f]{64}$'),
    proof text NOT NULL UNIQUE CHECK(proof ~ '^[0-9a-f]{64}$' AND proof<>prior),
    salt uuid NOT NULL UNIQUE,
    readback text UNIQUE CHECK(readback ~ '^[0-9a-f]{64}$'),
    CHECK((step IN ('claimed','taken'))=(readback IS NOT NULL)),
    auth_pin text CHECK(auth_pin ~ '^[0-9a-f]{64}$'),
    CHECK ((step IN ('claimed','taken','completed'))=(auth_pin IS NOT NULL)),
    executor_pid integer NOT NULL DEFAULT pg_backend_pid(),
    writer_xid xid8 NOT NULL UNIQUE DEFAULT pg_current_xact_id(),
    issued_context jsonb,
    CHECK ((step='issued')=(issued_context IS NOT NULL)),
    CHECK (issued_context IS NULL OR (jsonb_typeof(issued_context)='object'
           AND NOT (issued_context ? 'live') AND octet_length(issued_context::text)<=4096)),
    result_meta jsonb CHECK ((step='completed')=(result_meta IS NOT NULL))
);
ALTER TABLE gmi.review_zero_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.review_zero_steps FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.review_zero_steps FROM PUBLIC,gmi_authenticated_runtime,gmi_operator_runtime;
GRANT SELECT,INSERT ON gmi.review_zero_steps TO gmi_auth_function_owner;
CREATE POLICY review_zero_read ON gmi.review_zero_steps FOR SELECT
    TO gmi_auth_function_owner USING (true);
CREATE POLICY review_zero_append ON gmi.review_zero_steps FOR INSERT
    TO gmi_auth_function_owner WITH CHECK (true);
GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;

-- Fail closed until the single reviewed, non-caller binding source exists.
-- No role receives direct EXECUTE on this helper. Return no approval data
-- from a public wrapper. Approval, scope, deployment and principals are
-- independent checks, not assertions imported from the proposed request.
CREATE FUNCTION gmi.review_zero_environment(pending jsonb DEFAULT NULL,before_issue text DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC' SET datestyle='ISO, YMD' AS $environment$
DECLARE
    e jsonb;
    -- Static, aggregate, non-content commitments. No principal names or
    -- pre-issued request. Bind release and live deployment after installation.
    decisions constant text := '@DECISIONS@';
    policy constant text := '@POLICY@';
    archive_pin text;
    risk_pin text;
    root_pin text;
    fixed jsonb;
    principal uuid;
    issuer_pin text;
    worker_pin text;
    reader_pin text;
    write_as name;
    read_as name;
    tip text;
    ledger text;
    who name;
    parent name;
    k text;
    keys constant text[] := ARRAY[
        'revision','contract','approval','release','deployment','bundle','owner','request',
        'scope','origin','predecessor_seal','ledger_pin','issuer','executor','reader',
        'opens','cutoff','position','track','limits','D0_cap','D1_cap','V_cap','ballot_limit','live'];
BEGIN
    IF NOT EXISTS (
          SELECT 1 FROM pg_policies WHERE schemaname='gmi' AND tablename='review_zero_steps'
          AND policyname='review_zero_read' AND cmd='SELECT' AND permissive='PERMISSIVE'
          AND roles=ARRAY['gmi_auth_function_owner']::name[] AND qual='true' AND with_check IS NULL
       ) OR (SELECT count(*) FROM pg_policies WHERE schemaname='gmi'
              AND tablename='review_zero_steps' AND cmd IN ('SELECT','ALL'))<>1
    THEN RAISE EXCEPTION 'Unverified zero visibility' USING ERRCODE='Z3425'; END IF;
    -- Reconstruct observed metadata from the immutable DB history only.
    -- The EXPECTED root is from a separate archive and the original reviews.
    -- Pending means a one-use Operator registration, never service parameters.
    -- The immutable approved origin, role inventory and all SQL joins remain
    -- mandatory independently of the external controller's deployment checks.
    IF current_user<>'gmi_auth_function_owner' OR pg_is_in_recovery()
       OR current_setting('row_security')<>'on'
       OR NOT row_security_active('gmi.review_zero_steps'::regclass)
       OR has_schema_privilege(current_user,'gmi','CREATE')
       OR NOT @ZERO_TARGET@
       OR gmi.security_contract_version() IS DISTINCT FROM 'gml-security-v183-position-zero'
       OR policy IS DISTINCT FROM encode(sha256(
              convert_to('zero-policy-v1/'||decisions,'UTF8')),'hex')
    THEN RAISE EXCEPTION 'Inactive zero profile' USING ERRCODE='Z3425'; END IF;

    -- Nine registered generations, including the empty fourth. No ballot or
    -- packet column. Compare the fourth seal and check existence + uniqueness
    -- of its binding but do not pretend to have an independent binding value.
    WITH chain AS MATERIALIZED (
      SELECT a.singleton AS n,a.owner_id,a.old_study,a.old_task,a.ledger_pin,
             a.seal,t.binding,a.research_paid,p.trial_id
      FROM gmi.evaluation_panel_r2 a
      JOIN gmi.evaluation_plans p ON p.owner_id=a.owner_id AND p.study=a.study
         AND p.seal=a.seal AND p.withdrawn<=clock_timestamp()
      JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.owner_id=p.owner_id
         AND r.trial_id=p.trial_id AND r.approval=a.approval AND r.stopped=p.withdrawn
         AND r.deadline=a.deadline AND r.deadline=p.deadline AND cardinality(r.samples)=2 AND r.samples[1]<>r.samples[2]
      JOIN gmi.evaluation_tickets t ON t.ticket=a.ticket AND t.study=a.study AND t.lane=0
         AND t.stopped=p.withdrawn AND t.deadline<=r.deadline AND t.opens>=r.opens
      JOIN gmi.evaluation_decisions d ON d.study=p.study AND d.lane=-2 AND d.decided=p.withdrawn
      JOIN gmi.evaluation_plans o ON o.study=a.old_study AND o.owner_id=a.owner_id
         AND o.trial_id=p.trial_id AND o.withdrawn IS NOT NULL
      JOIN gmi.evaluation_tickets prior ON prior.study=o.study AND prior.ticket=a.old_task
         AND prior.lane=0 AND prior.stopped=o.withdrawn
      WHERE a.singleton BETWEEN 3 AND 11 AND t.binding ~ '^[a-f0-9]{64}$'
        AND t.binding<>repeat('0',64)
    ), proven AS (
      SELECT owner_id,old_study,old_task,ledger_pin,max(seal) FILTER (WHERE n=11) AS terminal,
             string_agg(n::text||':'||seal||':'||
                        CASE WHEN n=4 THEN '-' ELSE binding END,'/' ORDER BY n) AS ordered
      FROM chain GROUP BY owner_id,old_study,old_task,ledger_pin,trial_id,research_paid
      HAVING count(*)=9 AND count(DISTINCT n)=9 AND count(DISTINCT seal)=9
         AND count(DISTINCT binding)=9 AND (SELECT count(*) FROM chain)=9
    )
    SELECT owner_id,terminal,ledger_pin,
        encode(sha256(convert_to('zero-chain-v1/'||owner_id::text||'/'||old_study::text
          ||'/'||old_task::text||'/'||ledger_pin||'/'||ordered,'UTF8')),'hex')
        INTO STRICT principal,tip,ledger,archive_pin FROM proven;

    -- Original SC173 journal encoding as carried through SC178. These two
    -- relations contain only status and accounting metadata. Do not load votes.
    SELECT encode(sha256(convert_to(jsonb_agg(
          jsonb_build_array(to_jsonb(i),to_jsonb(a)) ORDER BY i.singleton
          )::text,'UTF8')),'hex') INTO STRICT risk_pin
      FROM gmi.evaluation_panel_isolations i
      JOIN gmi.evaluation_panel_assessments a USING(singleton,operation,owner_id,account_day)
      WHERE i.singleton BETWEEN 1 AND 6
      HAVING count(*)=6 AND count(DISTINCT i.operation)=6
         AND bool_and(i.owner_id=principal AND a.units=255076000)
         AND sum(a.units)=1530456000;

    IF pending IS NULL THEN
        IF EXISTS(TABLE gmi.review_zero_steps) THEN
            SELECT z.issued_context INTO STRICT fixed FROM gmi.review_zero_steps z
            WHERE z.step='issued';
        ELSIF before_issue IS NULL THEN
            RAISE EXCEPTION 'No zero issuance' USING ERRCODE='Z3408';
        END IF;
    ELSE
        IF EXISTS(TABLE gmi.review_zero_steps)
        THEN RAISE EXCEPTION 'Occupied zero claim' USING ERRCODE='Z3427'; END IF;
        fixed:=pending;
    END IF;

    -- The actor tuple must be real, eligible and unique for the independent
    -- host commitment. An arbitrary service cannot create a registration.
    WITH members AS MATERIALIZED (
      SELECT c.rolname AS parent_name,r.rolname AS login,
             encode(sha256(convert_to(jsonb_build_array(
                 current_database(),r.oid::bigint,r.rolname)::text,'UTF8')),'hex') AS pin
      FROM pg_roles r JOIN pg_auth_members m ON m.member=r.oid
      JOIN pg_roles c ON c.oid=m.roleid
      WHERE c.rolname IN ('gmi_operator_runtime','gmi_authenticated_runtime')
        AND r.rolcanlogin AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                                   OR r.rolbypassrls OR r.rolreplication)
        AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option
        AND NOT (c.rolcanlogin OR c.rolsuper OR c.rolcreatedb OR c.rolcreaterole
                 OR c.rolbypassrls OR c.rolreplication)
        AND (SELECT count(*) FROM pg_auth_members a WHERE a.member IN (r.oid,c.oid))=1
        AND NOT has_schema_privilege(r.oid,'gmi','CREATE')
        AND NOT has_any_column_privilege(r.oid,'gmi.review_zero_steps','SELECT,INSERT,UPDATE,REFERENCES')
        AND NOT has_table_privilege(r.oid,'gmi.review_zero_steps','DELETE,TRUNCATE,TRIGGER')
    )
    SELECT i.pin,w.pin,b.pin,i.login,b.login,
           encode(sha256(convert_to('zero-root-v1/'||policy||'/'||archive_pin||'/'||
                          risk_pin||'/'||i.pin||'/'||w.pin||'/'||b.pin,'UTF8')),'hex')
    INTO STRICT issuer_pin,worker_pin,reader_pin,write_as,read_as,root_pin
    FROM members i CROSS JOIN members w CROSS JOIN members b
    WHERE i.parent_name='gmi_operator_runtime' AND b.parent_name='gmi_operator_runtime'
      AND w.parent_name='gmi_authenticated_runtime'
      AND encode(sha256(convert_to('zero-root-v1/'||policy||'/'||archive_pin||'/'||
                          risk_pin||'/'||i.pin||'/'||w.pin||'/'||b.pin,'UTF8')),'hex')
          =CASE WHEN fixed IS NULL THEN before_issue ELSE fixed->>'approval' END;


    IF fixed IS NULL THEN
        IF session_user<>read_as OR current_setting('transaction_read_only')<>'on'
           OR current_setting('transaction_isolation')<>'read committed'
        THEN RAISE EXCEPTION 'No zero issuance' USING ERRCODE='Z3408'; END IF;
        RETURN jsonb_build_object('step','not_issued','position',0,'root',root_pin);
    ELSIF pending IS NOT NULL AND (session_user<>write_as
          OR current_setting('transaction_read_only')<>'off'
          OR current_setting('transaction_isolation')<>'read committed')
    THEN RAISE EXCEPTION 'Inactive zero issuer' USING ERRCODE='Z3427'; END IF;

    -- Context fields that the database cannot see are admitted only by the
    -- reviewed Operator process after independent deployment + archive checks.
    -- Never recurse into a caller's request, a setting or completed result.
    IF fixed->>'approval' IS DISTINCT FROM root_pin
       OR fixed->>'issuer' IS DISTINCT FROM issuer_pin
       OR fixed->>'reader' IS DISTINCT FROM reader_pin
       OR fixed->>'executor' IS DISTINCT FROM worker_pin
       OR fixed->>'owner' IS DISTINCT FROM principal::text
       OR fixed->>'predecessor_seal' IS DISTINCT FROM tip
       OR fixed->>'ledger_pin' IS DISTINCT FROM ledger
       OR fixed ? 'live'
    THEN RAISE EXCEPTION 'Different zero root' USING ERRCODE='Z3428'; END IF;
    FOREACH k IN ARRAY ARRAY['opens','cutoff'] LOOP
        IF jsonb_typeof(fixed->k) IS DISTINCT FROM 'string'
           OR fixed->>k !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,6})?Z$'
        THEN RAISE EXCEPTION 'Invalid zero interval' USING ERRCODE='Z3401'; END IF;
    END LOOP;
    e:=fixed || jsonb_build_object('live',(
        clock_timestamp()>=(fixed->>'opens')::timestamptz
        AND clock_timestamp()<(fixed->>'cutoff')::timestamptz
        AND gmi.designated_test_account(principal) IS TRUE
        AND NOT EXISTS(TABLE gmi.review_preparation)
        AND NOT EXISTS(TABLE gmi.review_receipts)
        AND NOT EXISTS(SELECT FROM gmi.evaluation_plans WHERE owner_id=principal AND withdrawn IS NULL)
    ) IS TRUE);
    IF current_user<>'gmi_auth_function_owner'
       OR jsonb_typeof(e) IS DISTINCT FROM 'object' OR NOT (e ?& keys)
       OR (e-keys) IS DISTINCT FROM '{}'::jsonb
       OR e->'revision' IS DISTINCT FROM '"r6pz0214"'::jsonb
       OR e->'contract' IS DISTINCT FROM '"gml-security-v183-position-zero"'::jsonb
       OR e->'limits' IS DISTINCT FROM '"v4"'::jsonb
       OR e->'track' IS DISTINCT FROM '"protected"'::jsonb
       OR e->'position' IS DISTINCT FROM '0'::jsonb
       OR jsonb_typeof(e->'live') IS DISTINCT FROM 'boolean'
       OR jsonb_typeof(e->'release') IS DISTINCT FROM 'string'
       OR e->>'release' !~ '^[0-9a-f]{40}$' OR e->>'release'=repeat('0',40)
       OR e->>'executor' IN (e->>'issuer',e->>'reader')
       OR e->>'owner'=e->>'request'
    THEN RAISE EXCEPTION 'Unbound environment' USING ERRCODE='Z3401'; END IF;
    FOREACH k IN ARRAY ARRAY['owner','request'] LOOP
        IF jsonb_typeof(e->k) IS DISTINCT FROM 'string'
           OR e->>k !~ '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
           OR e->>k='00000000-0000-0000-0000-000000000000'
        THEN RAISE EXCEPTION 'Unbound identity' USING ERRCODE='Z3401'; END IF;
    END LOOP;
    FOREACH k IN ARRAY ARRAY['opens','cutoff'] LOOP
        IF jsonb_typeof(e->k) IS DISTINCT FROM 'string'
           OR e->>k !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,6})?Z$'
        THEN RAISE EXCEPTION 'Unbound interval' USING ERRCODE='Z3401'; END IF;
    END LOOP;
    IF (e->>'opens')::timestamptz >= (e->>'cutoff')::timestamptz
    THEN RAISE EXCEPTION 'Empty interval' USING ERRCODE='Z3401'; END IF;
    FOREACH k IN ARRAY ARRAY['D0_cap','D1_cap','V_cap','ballot_limit'] LOOP
        IF jsonb_typeof(e->k) IS DISTINCT FROM 'number' OR e->>k !~ '^[1-9][0-9]{0,5}$'
           OR (e->>k)::int > (CASE WHEN k IN ('D0_cap','D1_cap') THEN 262144 ELSE 524288 END)
        THEN RAISE EXCEPTION 'Unbound local limit' USING ERRCODE='Z3401'; END IF;
    END LOOP;
    FOREACH k IN ARRAY ARRAY['approval','deployment','bundle','scope','origin',
                              'predecessor_seal','ledger_pin','issuer','executor','reader'] LOOP
        IF jsonb_typeof(e->k) IS DISTINCT FROM 'string' OR e->>k !~ '^[0-9a-f]{64}$'
           OR e->>k=repeat('0',64)
        THEN RAISE EXCEPTION 'Unbound pin' USING ERRCODE='Z3401'; END IF;
        CONTINUE WHEN k NOT IN ('issuer','reader','executor') OR e->'live'='false'::jsonb;
        parent := CASE WHEN k='executor' THEN 'gmi_authenticated_runtime' ELSE 'gmi_operator_runtime' END;
        SELECT r.rolname INTO STRICT who FROM pg_roles r
          JOIN pg_auth_members m ON m.member=r.oid
          JOIN pg_roles c ON c.oid=m.roleid
          WHERE encode(sha256(convert_to(jsonb_build_array(current_database(),r.oid::bigint,r.rolname)::text,
                                           'UTF8')),'hex')=e->>k
            AND r.rolcanlogin AND NOT (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole
                                      OR r.rolbypassrls OR r.rolreplication)
            AND c.rolname=parent AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option
            AND NOT (c.rolcanlogin OR c.rolsuper OR c.rolcreatedb OR c.rolcreaterole
                     OR c.rolbypassrls OR c.rolreplication);
        IF (SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname IN (who,parent))<>1
        THEN RAISE EXCEPTION 'Ambiguous actor' USING ERRCODE='Z3401'; END IF;
    END LOOP;
    RETURN e;
EXCEPTION WHEN no_data_found OR too_many_rows OR invalid_datetime_format OR datetime_field_overflow THEN
    RAISE EXCEPTION 'Unavailable approval' USING ERRCODE='Z3401';
END
$environment$;
REVOKE ALL ON FUNCTION gmi.review_zero_environment(jsonb,text) FROM PUBLIC;

-- Persist only a closed projection of #12463. Never the raw measurement,
-- excerpts, ballots, source identifiers, per-unit answers or credentials.
-- A non-fit in a conditional semantic projection is an observation, not
-- permission to split a request or to dispatch. 'completed' means the
-- measurement and cleanup are accounted for, not that the batch can run.
CREATE FUNCTION gmi.review_zero_validate(p jsonb)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $validate$
DECLARE
    fixed constant jsonb := '{
      "version":"12463","status":"measurement_only","position":0,
      "original_seals_reverified":false,"fourth_binding_reverified":false,
      "excluded":[1,2,3],"inheritance_new_nano":0,"operations":49,
      "logical":46,"logical_paid":42,"skipped":4,"research_paid":45,
      "unresolved_operations":6,"risk_nano":1530456000,"paid_history_nano":234991490,
      "candidates":33,"directions":66,"units":11,"dispatches":0,"new_nano":0,
      "authorized":false,"execution_eligible":false,"capacity_certified":false,
      "semantic_coverage":null,"execution_elapsed_us":null,"mandatory_calls":null,
      "future_objections":null,"full_cost_bound_nano":null,"verified_tokens":null,
      "revision_count_basis":"positions_on_existing_revision_side_only",
      "V_inputs":"conditional_template_only","cleanup_confirmed":true
    }'::jsonb;
    counts constant text[] := ARRAY[
        'ballot_limit','bound_max_bytes','legacy_max_bytes','registered_positions',
        'source_checks','contrary_checks','qualification_checks','contrary_and_qualified',
        'mandatory_semantic_items','report_opposing_links','actual_revision_checks',
        'confirmed_semantic_items','unresolved_outside_confirmed',
        'qualification_unknown_checks','declared_condition_checks','offer_scope_checks',
        'first_sides','second_sides','first_positions','second_positions',
        'first_contrary','second_contrary','excluded_no_revision',
        'D0_max','D1_max','V_max','D0_cap','D1_cap','V_cap','V_same_purpose_cap',
        'D0_nonfits','D1_nonfits','V_nonfits','V_first_bytes','flagged_units',
        'through_summary_us','snapshot_remaining_us','base_calls','base_nano',
        'if_one_each_calls','if_one_each_nano','if_one_each_seconds'];
    pins constant text[] := ARRAY['measurement','binding','fees_pin','cleanup_pin'];
    k text;
    n bigint;
    positions bigint;
BEGIN
    IF jsonb_typeof(p) IS DISTINCT FROM 'object'
       OR (p-counts-pins-'preview')::text IS DISTINCT FROM fixed::text
    THEN RETURN false; END IF;
    FOREACH k IN ARRAY pins LOOP
        IF jsonb_typeof(p->k) IS DISTINCT FROM 'string' OR p->>k !~ '^[0-9a-f]{64}$'
           OR p->>k=repeat('0',64)
        THEN RETURN false; END IF;
    END LOOP;
    IF (SELECT count(DISTINCT (p->>x)) FROM unnest(pins) AS items(x))<>cardinality(pins)
    THEN RETURN false; END IF;
    FOREACH k IN ARRAY counts LOOP
        IF jsonb_typeof(p->k) IS DISTINCT FROM 'number'
           OR (p->>k) !~ '^(0|[1-9][0-9]{0,10})$'
        THEN RETURN false; END IF;
    END LOOP;
    positions := (p->>'registered_positions')::bigint;
    -- Five initial non-inherited units and six second-round units.
    -- Missing revision arms are excluded only with a verified reason in the host.
    IF positions < 16 OR (p->>'source_checks')::bigint < 11
       OR (p->>'first_sides')::bigint<>10
       OR (p->>'second_sides')::bigint NOT BETWEEN 6 AND 12
       OR (p->>'first_positions')::bigint<10
       OR (p->>'first_positions')::bigint%2<>0
       OR (p->>'second_positions')::bigint<(p->>'second_sides')::bigint
       OR (p->>'first_positions')::bigint+(p->>'second_positions')::bigint<>positions
       OR (p->>'first_contrary')::bigint>(p->>'first_positions')::bigint
       OR (p->>'second_contrary')::bigint>(p->>'second_positions')::bigint
       OR (p->>'first_contrary')::bigint+(p->>'second_contrary')::bigint<>
             (p->>'contrary_checks')::bigint
       OR (p->>'actual_revision_checks')::bigint<(p->>'second_sides')::bigint-6
       OR (p->>'excluded_no_revision')::bigint<12-(p->>'second_sides')::bigint
       OR ((p->>'actual_revision_checks')::bigint=0) IS DISTINCT FROM
           ((p->>'second_sides')::bigint=6)
       OR ((p->>'excluded_no_revision')::bigint=0) IS DISTINCT FROM
           ((p->>'second_sides')::bigint=12)
       OR 2*(p->>'actual_revision_checks')::bigint+(p->>'excluded_no_revision')::bigint<>
             (p->>'second_positions')::bigint
       OR (p->>'ballot_limit')::bigint NOT BETWEEN 1 AND 524288
       OR (p->>'bound_max_bytes')::bigint NOT BETWEEN 1 AND (p->>'ballot_limit')::bigint
       -- Positive, bounded by the same 11-digit validation. No legacy dispatch.
       OR (p->>'legacy_max_bytes')::bigint < 1
       OR (p->>'V_same_purpose_cap')::bigint IS DISTINCT FROM (p->>'V_cap')::bigint
       OR (p->>'V_first_bytes')::bigint NOT BETWEEN 1 AND (p->>'V_max')::bigint
       OR (p->>'actual_revision_checks')::bigint>positions
       OR (p->>'mandatory_semantic_items')::bigint<>positions
       OR (p->>'confirmed_semantic_items')::bigint+
          (p->>'unresolved_outside_confirmed')::bigint<>positions
       OR (p->>'qualification_checks')::bigint+
          (p->>'qualification_unknown_checks')::bigint<>positions
       OR (p->>'qualification_checks')::bigint<>
          (p->>'declared_condition_checks')::bigint+(p->>'offer_scope_checks')::bigint
       OR (p->>'declared_condition_checks')::bigint<>(p->>'contrary_and_qualified')::bigint
       OR (p->>'contrary_and_qualified')::bigint>
            least((p->>'contrary_checks')::bigint,(p->>'qualification_checks')::bigint)
       OR (p->>'confirmed_semantic_items')::bigint<>
            (p->>'contrary_checks')::bigint+(p->>'qualification_checks')::bigint
            -(p->>'contrary_and_qualified')::bigint
       OR (p->>'flagged_units')::bigint>11
       OR (p->>'through_summary_us')::bigint NOT BETWEEN 1 AND 600000000
       OR (p->>'snapshot_remaining_us')::bigint NOT BETWEEN 1 AND 600000000
    THEN RETURN false; END IF;
    FOREACH k IN ARRAY ARRAY['D0','D1','V'] LOOP
        n := (p->>(k||'_cap'))::bigint;
        IF n NOT BETWEEN 1 AND (CASE WHEN k='V' THEN 524288 ELSE 262144 END)
           OR (p->>(k||'_max'))::bigint < 1 OR (p->>(k||'_nonfits'))::bigint>11
           OR ((p->>(k||'_max'))::bigint>n) IS DISTINCT FROM ((p->>(k||'_nonfits'))::bigint>0)
        THEN RETURN false; END IF;
    END LOOP;
    -- Position-zero counts only. No text, verdict, credential, role mapping,
    -- source identifier or user-selected dimension. Track is fixed at install.
    DECLARE
        info jsonb := p->'preview';
        row_data jsonb;
        vec bigint[];
        i integer := 0;
        a integer;
        m bigint;
        total bigint[] := array_fill(0::bigint,ARRAY[22]);
        peak bigint[] := ARRAY[0,0,0]::bigint[];
        misses bigint[] := ARRAY[0,0,0]::bigint[];
        phase_one bigint := 0;
        opposed_one bigint := 0;
        hits integer := 0;
    BEGIN
        IF jsonb_typeof(info) IS DISTINCT FROM 'object' THEN RETURN false; END IF;
        IF (info-ARRAY['track','cells','input_limit','output_limit_including_reasoning',
                      'research_paid_nano']) IS DISTINCT FROM '{}'::jsonb
           OR info->'track' IS DISTINCT FROM '"protected"'::jsonb
           OR info->'input_limit' IS DISTINCT FROM '922000'::jsonb
           OR jsonb_typeof(info->'cells') IS DISTINCT FROM 'array'
           OR jsonb_typeof(info->'output_limit_including_reasoning') IS DISTINCT FROM 'number'
           OR info->>'output_limit_including_reasoning' !~ '^[1-9][0-9]{0,6}$'
           OR jsonb_typeof(info->'research_paid_nano') IS DISTINCT FROM 'number'
           OR info->>'research_paid_nano' !~ '^[1-9][0-9]{0,10}$'
        THEN RETURN false; END IF;
        IF jsonb_array_length(info->'cells')<>11 THEN RETURN false; END IF;
        -- #12472 columns 1..22 plus #13411 columns 23..31.
        FOR row_data IN SELECT value FROM jsonb_array_elements(info->'cells') LOOP
            i := i+1;
            IF jsonb_typeof(row_data) IS DISTINCT FROM 'array' THEN RETURN false; END IF;
            IF jsonb_array_length(row_data)<>31 OR EXISTS (
                SELECT FROM jsonb_array_elements(row_data) WITH ORDINALITY AS entry(v,idx)
                WHERE NOT (idx IN (27,28) AND jsonb_typeof(v)='null')
                  AND (jsonb_typeof(v) IS DISTINCT FROM 'number'
                       OR v::text !~ '^(0|[1-9][0-9]{0,10})$'))
            THEN RETURN false; END IF;
            SELECT array_agg(v::bigint ORDER BY idx) INTO vec
              FROM jsonb_array_elements_text(row_data) WITH ORDINALITY AS valueset(v,idx);
            IF vec[1]<>i OR vec[2] NOT BETWEEN 1 AND 2 OR (i<=5 AND vec[2]<>2)
               OR vec[3]<1 OR vec[4]<vec[2] OR vec[4]%vec[2]<>0
               OR vec[7]>vec[6] OR vec[9]>vec[7] OR vec[7]+vec[8]>vec[4]
               OR vec[16]>vec[15] OR least(vec[17],vec[18],vec[19],vec[20],vec[21],vec[22])<1
            THEN RETURN false; END IF;
            m := vec[4]/vec[2];
            IF vec[10]<>(CASE WHEN i>=6 AND vec[2]=2 THEN m ELSE 0 END)
               OR vec[11]<>(CASE WHEN vec[2]=1 THEN m ELSE 0 END)
            THEN RETURN false; END IF;
            FOREACH a IN ARRAY ARRAY[7,8,9,12,13] LOOP
                IF vec[a]>vec[4] OR vec[a]%vec[2]<>0 THEN RETURN false; END IF;
            END LOOP;
            IF i<=5 THEN
                phase_one := phase_one + vec[4];
                opposed_one := opposed_one + vec[7];
            END IF;
            IF i=1 AND vec[19]<>(p->>'V_first_bytes')::bigint THEN RETURN false; END IF;
            IF vec[23]+vec[24]+vec[25]+vec[26] NOT BETWEEN 1 AND 144
               OR ((vec[24]+vec[26]>0) IS DISTINCT FROM (vec[7]>0))
               OR vec[7]>vec[2]*(vec[24]+vec[26]) OR vec[9]>vec[2]*vec[26]
               OR vec[29]<>8*vec[2]+vec[7] OR vec[29]+2*vec[2]+vec[8]>vec[4]
               OR (vec[27] IS NULL) IS DISTINCT FROM (vec[10]=0)
               OR (vec[28] IS NULL) IS DISTINCT FROM (vec[10]=0)
               OR vec[30] NOT BETWEEN 1 AND vec[21] OR vec[31]<1
            THEN RETURN false; END IF;
            IF vec[10]>0 AND (vec[27]>vec[23]+vec[24]+vec[25]+vec[26]
               OR vec[28] NOT BETWEEN vec[27] AND 7*vec[27])
            THEN RETURN false; END IF;
            IF vec[7]+vec[8]+vec[10]+vec[15]+vec[25]>0 THEN hits := hits+1; END IF;
            FOR a IN 2..22 LOOP total[a] := total[a]+vec[a]; END LOOP;
            a := 0;
            FOREACH k IN ARRAY ARRAY['D0','D1','V'] LOOP
                a := a+1;
                peak[a] := greatest(peak[a],vec[a+16]);
                IF vec[a+16]>(p->>(k||'_cap'))::bigint THEN misses[a] := misses[a]+1; END IF;
            END LOOP;
        END LOOP;
        a := 0;
        FOREACH k IN ARRAY ARRAY['D0','D1','V'] LOOP
            a := a+1;
            IF peak[a]<>(p->>(k||'_max'))::bigint OR misses[a]<>(p->>(k||'_nonfits'))::bigint
            THEN RETURN false; END IF;
        END LOOP;
        IF total[2]<>10+(p->>'second_sides')::bigint
           OR total[3]<>(p->>'source_checks')::bigint OR total[4]<>positions
           OR total[7]<>(p->>'contrary_checks')::bigint
           OR total[8]<>(p->>'offer_scope_checks')::bigint
           OR total[9]<>(p->>'declared_condition_checks')::bigint
           OR total[10]<>(p->>'actual_revision_checks')::bigint
           OR total[11]<>(p->>'excluded_no_revision')::bigint
           OR total[15]<>(p->>'report_opposing_links')::bigint
           OR hits<>(p->>'flagged_units')::bigint
           OR phase_one<>(p->>'first_positions')::bigint
           OR opposed_one<>(p->>'first_contrary')::bigint
        THEN RETURN false; END IF;
    END;
    -- Two scenarios under #12463. Neither is an approved trigger count.
    RETURN (p->>'base_calls')::bigint=45+8+6+33
       AND (p->>'base_nano')::bigint=(p->>'paid_history_nano')::bigint
           +(p->>'risk_nano')::bigint+33*255076000::bigint
       AND (p->>'if_one_each_calls')::bigint=(p->>'base_calls')::bigint+11*3
       AND (p->>'if_one_each_nano')::bigint=(p->>'base_nano')::bigint+11*3*255076000::bigint
       AND (p->>'if_one_each_seconds')::bigint=7045+11*3*180;
END
$validate$;
REVOKE ALL ON FUNCTION gmi.review_zero_validate(jsonb) FROM PUBLIC;

CREATE FUNCTION gmi.review_zero_reduce(
    op text,p_request uuid,p_owner uuid,p_position integer,p_release text,p_scope text,
    p_until timestamptz,p_claim text,p_check text,p_result jsonb,p_registration jsonb DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC' SET datestyle='ISO, YMD' AS $body$
DECLARE
    authority jsonb := gmi.review_zero_environment(p_registration,CASE WHEN op='read' THEN p_check END);
    cfg jsonb := authority-'live';
    limits jsonb := jsonb_build_object('D0_cap',cfg->'D0_cap','D1_cap',cfg->'D1_cap',
        'V_cap',cfg->'V_cap','V_same_purpose_cap',cfg->'V_cap','ballot_limit',cfg->'ballot_limit');
    actor text := CASE op WHEN 'issue' THEN 'issuer' WHEN 'withdraw' THEN 'issuer'
                  WHEN 'claim' THEN 'executor' WHEN 'take' THEN 'executor' WHEN 'finish' THEN 'executor'
                  WHEN 'read' THEN 'reader' END;
    runtime text := CASE WHEN actor='executor' THEN 'gmi_authenticated_runtime'
                         ELSE 'gmi_operator_runtime' END;
    auth_key text;
    stamp timestamptz;
    stop_at timestamptz;
    started timestamptz;
    recorded jsonb;
    issued text;
    claimed text;
    taken text;
    executor_pid_bound integer;
    completed text;
    withdrawn text;
    new_step text;
    link text;
    fingerprint text;
    row_seen gmi.review_zero_steps%ROWTYPE;
    salt_value uuid;
    ack text;
    previous_stamp timestamptz;
    prior_step text;
BEGIN
    IF (op='issue') IS DISTINCT FROM (p_registration IS NOT NULL) THEN
        RAISE EXCEPTION 'No approved registration' USING ERRCODE='Z3427';
    END IF;
    IF authority->>'step'='not_issued' THEN
        IF op IS DISTINCT FROM 'read' OR p_position IS DISTINCT FROM 0
           OR p_owner IS NOT NULL OR p_request IS NOT NULL OR p_release IS NOT NULL
           OR p_scope IS NOT NULL OR p_check IS DISTINCT FROM authority->>'root'
           OR pg_current_xact_id_if_assigned() IS NOT NULL
        THEN RAISE EXCEPTION 'Wrong empty audit' USING ERRCODE='Z3427'; END IF;
        IF NOT pg_try_advisory_xact_lock(18413,14)
        THEN RAISE EXCEPTION 'Zero operation busy' USING ERRCODE='Z3404'; END IF;
        IF authority IS DISTINCT FROM gmi.review_zero_environment(NULL,p_check)
        THEN RAISE EXCEPTION 'Changed approval' USING ERRCODE='Z3401'; END IF;
        RETURN authority;
    END IF;

    -- The reader recomputes this expected digest from its own frozen
    -- admission, not from any field returned by a prior read. All accepted
    -- field encodings exclude '/'. #12608 lists this same order explicitly.
    IF op='read' AND p_check IS DISTINCT FROM (
        SELECT encode(sha256(convert_to('zero-issued-v1/'||
                string_agg(cfg->>key,'/' ORDER BY idx),'UTF8')),'hex')
        FROM unnest(ARRAY[
           'revision','contract','approval','release','deployment','bundle','owner','request',
           'scope','origin','predecessor_seal','ledger_pin','issuer','executor','reader',
           'opens','cutoff','position','track','limits','D0_cap','D1_cap','V_cap','ballot_limit'
        ]) WITH ORDINALITY AS fields(key,idx))
    THEN RAISE EXCEPTION 'Different registered decision' USING ERRCODE='Z3428'; END IF;
    IF current_user<>'gmi_auth_function_owner' OR pg_is_in_recovery()
       OR row_security_active('gmi.review_zero_steps'::regclass) IS DISTINCT FROM true
       OR has_schema_privilege(current_user,'gmi','CREATE')
       OR cfg IS NULL OR authority->'live' IS NULL
       OR cfg->>'contract' IS DISTINCT FROM 'gml-security-v183-position-zero'
       OR (cfg->>'contract') IS DISTINCT FROM gmi.security_contract_version()
       OR cfg->>'request' IS DISTINCT FROM p_request::text
       OR cfg->>'owner' IS DISTINCT FROM p_owner::text
       OR cfg->>'scope' IS DISTINCT FROM p_scope
       OR p_owner IS NULL OR p_request IS NULL OR p_owner=p_request
       OR p_owner='00000000-0000-0000-0000-000000000000'::uuid
       OR p_request='00000000-0000-0000-0000-000000000000'::uuid
       OR p_position IS DISTINCT FROM 0 OR p_release IS DISTINCT FROM (cfg->>'release')
       OR p_scope IS NULL OR p_scope !~ '^[0-9a-f]{64}$' OR p_scope=repeat('0',64)
       OR current_setting('transaction_isolation') <> 'read committed'
       OR current_setting('transaction_read_only') IS DISTINCT FROM
           (CASE WHEN op='read' THEN 'on' ELSE 'off' END)
    THEN RAISE EXCEPTION 'Unbound zero request' USING ERRCODE='Z3402'; END IF;
    IF actor IS NULL
       OR NOT EXISTS (SELECT FROM pg_roles r JOIN pg_auth_members m ON m.member=r.oid
                      JOIN pg_roles c ON c.oid=m.roleid
                     WHERE r.rolname=session_user
                       AND encode(sha256(convert_to(jsonb_build_array(current_database(),r.oid::bigint,
                           r.rolname)::text,'UTF8')),'hex')=cfg->>actor
                       AND r.rolcanlogin AND NOT (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb
                           OR r.rolbypassrls OR r.rolreplication)
                       AND c.rolname=runtime AND m.inherit_option
                       AND NOT m.set_option AND NOT m.admin_option)
       OR (SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname IN (session_user,runtime))<>1
       OR has_schema_privilege(session_user,'gmi','CREATE')
       OR has_any_column_privilege(session_user,'gmi.review_zero_steps','SELECT,INSERT,UPDATE,REFERENCES')
       OR has_table_privilege(session_user,'gmi.review_zero_steps','DELETE,TRUNCATE,TRIGGER')
    THEN RAISE EXCEPTION 'Wrong zero actor' USING ERRCODE='Z3403'; END IF;
    IF actor='executor' THEN
        IF gmi.password_policy_lock() IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Zero policy refused' USING ERRCODE='Z3405'; END IF;
    END IF;
    IF NOT pg_try_advisory_xact_lock(18413,14)
    THEN RAISE EXCEPTION 'Zero operation busy' USING ERRCODE='Z3404'; END IF;
    IF actor='executor' THEN
        IF current_setting('app.current_user_id',true) IS DISTINCT FROM p_owner::text
           OR nullif(current_setting('app.password_session_id',true),'') IS NULL
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Zero session refused' USING ERRCODE='Z3405'; END IF;
    END IF;
    IF actor='executor' THEN
        auth_key:=encode(sha256(convert_to(current_setting('app.password_session_id'),'UTF8')),'hex');
        IF EXISTS (SELECT FROM gmi.review_zero_steps
                   WHERE step IN ('claimed','taken') AND auth_pin IS DISTINCT FROM auth_key)
        THEN RAISE EXCEPTION 'Different authorized session' USING ERRCODE='Z3405'; END IF;
    END IF;
    IF authority IS DISTINCT FROM gmi.review_zero_environment(p_registration)
    THEN RAISE EXCEPTION 'Changed approval' USING ERRCODE='Z3401'; END IF;
    IF EXISTS (SELECT FROM gmi.review_zero_steps
               WHERE writer_xid=pg_current_xact_id_if_assigned())
    THEN RAISE EXCEPTION 'Independent commit required' USING ERRCODE='Z3406'; END IF;

    -- Read committed gets a fresh statement snapshot after the nonblocking
    -- lock. Reconstruct each link, including the principal and result digest.
    link:=p_scope;
    FOR row_seen IN SELECT * FROM gmi.review_zero_steps
        ORDER BY CASE step WHEN 'issued' THEN 1 WHEN 'claimed' THEN 2
                     WHEN 'taken' THEN 3 WHEN 'completed' THEN 4 ELSE 5 END
    LOOP
        IF row_seen.request<>p_request OR row_seen.owner_id<>p_owner
           OR row_seen.release<>p_release OR row_seen.scope<>p_scope
           OR row_seen.prior<>link OR row_seen.stamped<previous_stamp
           OR row_seen.stamped<(cfg->>'opens')::timestamptz
           OR row_seen.deadline IS DISTINCT FROM (cfg->>'cutoff')::timestamptz
           OR row_seen.deadline>row_seen.stamped+interval '10 minutes'
           OR row_seen.deadline<>stop_at
           OR (CASE row_seen.step
                 WHEN 'issued' THEN prior_step IS NOT NULL
                 WHEN 'claimed' THEN prior_step IS DISTINCT FROM 'issued'
                 WHEN 'taken' THEN prior_step IS DISTINCT FROM 'claimed'
                 WHEN 'completed' THEN prior_step IS DISTINCT FROM 'taken'
                 ELSE prior_step IS NULL OR prior_step NOT IN ('issued','claimed','taken')
              END)
           OR (row_seen.step IN ('taken','completed') AND
               row_seen.executor_pid IS DISTINCT FROM executor_pid_bound)
           OR row_seen.proof IS DISTINCT FROM encode(sha256(convert_to(jsonb_build_array(
                'position-zero-11720',cfg,p_request,p_owner,0,p_release,p_scope,row_seen.deadline,
                row_seen.step,link,row_seen.result_meta,row_seen.stamped,row_seen.executor_pid,
                row_seen.auth_pin,row_seen.readback,row_seen.salt)::text,'UTF8')),'hex')
        THEN RAISE EXCEPTION 'Zero history unavailable' USING ERRCODE='Z3408'; END IF;
        IF op='read' AND row_seen.executor_pid=pg_backend_pid()
        THEN RAISE EXCEPTION 'Dedicated audit connection required' USING ERRCODE='Z3403'; END IF;
        prior_step:=row_seen.step;
        previous_stamp:=row_seen.stamped;
        link:=row_seen.proof;
        ack:=row_seen.readback;
        recorded:=row_seen.result_meta;
        IF prior_step='issued' THEN
            issued:=link;
            stop_at:=row_seen.deadline;
            started:=row_seen.stamped;
        ELSIF prior_step='claimed' THEN
            claimed:=link;
            executor_pid_bound:=row_seen.executor_pid;
        ELSIF prior_step='taken' THEN taken:=link;
        ELSIF prior_step='completed' THEN
            IF row_seen.result_meta->>'scope' IS DISTINCT FROM p_scope
               OR (row_seen.result_meta @> limits) IS DISTINCT FROM true
               OR gmi.review_zero_validate(row_seen.result_meta-'scope') IS DISTINCT FROM true
            THEN RAISE EXCEPTION 'Incomplete receipt' USING ERRCODE='Z3408'; END IF;
            completed:=link;
        ELSE withdrawn:=link;
        END IF;
    END LOOP;
    stamp:=clock_timestamp();
    IF stamp<previous_stamp
    THEN RAISE EXCEPTION 'Zero history unavailable' USING ERRCODE='Z3408'; END IF;
    IF op='read' THEN
        -- A handoff digest is visible only in the independent reader
        -- response, and is useless without the original executor handle.
        RETURN jsonb_build_object(
            'position',0,'request',p_request,'scope',p_scope,'release',p_release,
            'until',stop_at,'step',coalesce(prior_step,'not_issued'),
            'issued',issued,'claimed',claimed IS NOT NULL,'taken',taken IS NOT NULL,
            'completed',completed IS NOT NULL,
            'revoked',withdrawn IS NOT NULL OR authority->'live' IS DISTINCT FROM 'true'::jsonb,
            'expired',stamp>=stop_at,'completion',completed,
            'check',CASE WHEN stamp<stop_at AND authority->'live'='true'::jsonb
                        THEN ack END,'result',recorded);
    END IF;
    IF op<>'withdraw' AND (
       authority->'live' IS DISTINCT FROM 'true'::jsonb
       OR stamp<(cfg->>'opens')::timestamptz OR stamp>=(cfg->>'cutoff')::timestamptz
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR EXISTS(TABLE gmi.review_preparation) OR EXISTS(TABLE gmi.review_receipts)
       OR (SELECT count(*) FROM gmi.evaluation_panel_r2 g
           JOIN gmi.evaluation_plans p ON p.study=g.study AND p.seal=g.seal
               AND p.owner_id=g.owner_id AND p.withdrawn IS NOT NULL
           WHERE g.singleton=11 AND g.owner_id=p_owner AND g.ticket<>p_request
             AND g.seal=cfg->>'predecessor_seal' AND g.ledger_pin=cfg->>'ledger_pin'
             AND (op<>'finish' OR g.research_paid::text=p_result#>>'{preview,research_paid_nano}')
             AND g.seal<>p_scope AND p.withdrawn<=stamp)<>1
       OR EXISTS (SELECT FROM gmi.evaluation_plans AS active_plan
                  WHERE active_plan.owner_id=p_owner AND active_plan.withdrawn IS NULL)
       OR EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE ticket=p_request))
    THEN RAISE EXCEPTION 'Inactive predecessor' USING ERRCODE='Z3408'; END IF;
    IF op='issue' THEN
        IF started IS NOT NULL OR p_until IS NULL OR NOT isfinite(p_until)
           OR p_check IS DISTINCT FROM (cfg->>'bundle')
           OR p_until<=stamp OR p_until>stamp+interval '10 minutes'
           OR p_until IS DISTINCT FROM (cfg->>'cutoff')::timestamptz
        THEN RAISE EXCEPTION 'Zero issue refused' USING ERRCODE='Z3407'; END IF;
        stop_at:=p_until;
        new_step:='issued';
    ELSE
        IF issued IS NULL
        THEN RAISE EXCEPTION 'Zero history unavailable' USING ERRCODE='Z3408'; END IF;
        IF withdrawn IS NOT NULL OR completed IS NOT NULL OR stamp>=stop_at
        THEN RAISE EXCEPTION 'Zero closed' USING ERRCODE='Z3409'; END IF;
        IF op='claim' THEN
            IF claimed IS NOT NULL
            THEN RAISE EXCEPTION 'Zero already claimed' USING ERRCODE='Z3410'; END IF;
            new_step:='claimed';
        ELSIF op IN ('take','finish') THEN
            IF claimed IS NULL OR p_claim IS DISTINCT FROM claimed
               OR pg_backend_pid() IS DISTINCT FROM executor_pid_bound
            THEN RAISE EXCEPTION 'No matching original executor' USING ERRCODE='Z3414'; END IF;
            IF op='take' AND taken IS NOT NULL
            THEN RAISE EXCEPTION 'Already consumed' USING ERRCODE='Z3415'; END IF;
            IF p_check IS NULL OR p_check IS DISTINCT FROM ack
            THEN RAISE EXCEPTION 'Missing independent receipt' USING ERRCODE='Z3416'; END IF;
            IF op='take' THEN
                -- Commit and independently confirm before the sole projection.
                new_step:='taken';
                -- SC178 lab transition. A session lock survives rollback.
                -- The executor must be physically discarded on every stop.
                IF EXISTS (SELECT FROM pg_locks l
                           WHERE l.locktype='advisory' AND l.objsubid=2 AND l.classid=10997
                             AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
                             AND l.objid::bigint=4294967296::bigint-pg_backend_pid())
                THEN RAISE EXCEPTION 'Occupied zero handoff' USING ERRCODE='Z3420'; END IF;
                IF pg_try_advisory_lock(10997,-pg_backend_pid()) IS DISTINCT FROM true
                THEN RAISE EXCEPTION 'Unavailable zero handoff' USING ERRCODE='Z3420'; END IF;
            ELSE
                IF taken IS NULL OR EXISTS (SELECT FROM pg_locks l
                      WHERE l.locktype='advisory' AND l.objsubid=2 AND l.classid=10997
                       AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
                       AND l.objid::bigint=4294967296::bigint-pg_backend_pid())
                   OR p_result->>'scope' IS DISTINCT FROM p_scope
                   OR jsonb_typeof(p_result->'scope') IS DISTINCT FROM 'string'
                   OR (p_result @> limits) IS DISTINCT FROM true
                   OR gmi.review_zero_validate(p_result-'scope') IS DISTINCT FROM true
                THEN RAISE EXCEPTION 'Zero completion refused' USING ERRCODE='Z3411'; END IF;
                new_step:='completed';
            END IF;
        ELSIF op='withdraw' THEN
            new_step:='revoked';
        ELSE
            RAISE EXCEPTION 'No zero action' USING ERRCODE='Z3412';
        END IF;
    END IF;
    salt_value:=gen_random_uuid();
    ack:=CASE WHEN new_step IN ('claimed','taken') THEN
        encode(sha256(convert_to(jsonb_build_array('readback-11720',new_step,link,
            gen_random_uuid())::text,'UTF8')),'hex') END;
    fingerprint:=encode(sha256(convert_to(jsonb_build_array(
        'position-zero-11720',cfg,p_request,p_owner,0,p_release,p_scope,stop_at,new_step,link,
        p_result,stamp,pg_backend_pid(),auth_key,ack,salt_value)::text,'UTF8')),'hex');
    IF authority IS DISTINCT FROM gmi.review_zero_environment(p_registration)
    THEN RAISE EXCEPTION 'Changed approval' USING ERRCODE='Z3401'; END IF;
    IF clock_timestamp()>=stop_at OR clock_timestamp()<stamp
    THEN RAISE EXCEPTION 'Zero deadline' USING ERRCODE='Z3409'; END IF;
    INSERT INTO gmi.review_zero_steps(step,request,owner_id,release,scope,stamped,deadline,
                                      prior,proof,salt,auth_pin,readback,result_meta,issued_context)
        VALUES(new_step,p_request,p_owner,p_release,p_scope,stamp,stop_at,
               link,fingerprint,salt_value,auth_key,ack,p_result,
               CASE WHEN new_step='issued' THEN cfg END);
    IF authority IS DISTINCT FROM gmi.review_zero_environment()
    THEN RAISE EXCEPTION 'Changed approval' USING ERRCODE='Z3401'; END IF;
    IF clock_timestamp()>=stop_at OR clock_timestamp()<stamp
    THEN RAISE EXCEPTION 'Zero deadline' USING ERRCODE='Z3409'; END IF;
    IF op='claim' THEN
        RETURN jsonb_build_object('step','claimed','handle',fingerprint,'position',0);
    END IF;
    RETURN jsonb_build_object('position',0,'step',new_step);
END
$body$;
REVOKE ALL ON FUNCTION gmi.review_zero_reduce(text,uuid,uuid,integer,text,text,timestamptz,text,text,jsonb,jsonb)
    FROM PUBLIC;

CREATE FUNCTION gmi.review_zero_issue(uuid,uuid,integer,text,text,timestamptz,text,jsonb)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('issue',$1,$2,$3,$4,$5,$6,NULL,$7,NULL,$8)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_issue(uuid,uuid,integer,text,text,timestamptz,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_issue(uuid,uuid,integer,text,text,timestamptz,text,jsonb) TO gmi_operator_runtime;

CREATE FUNCTION gmi.review_zero_withdraw(uuid,uuid,integer,text,text)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('withdraw',$1,$2,$3,$4,$5,NULL,NULL,NULL,NULL)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_withdraw(uuid,uuid,integer,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_withdraw(uuid,uuid,integer,text,text) TO gmi_operator_runtime;

CREATE FUNCTION gmi.review_zero_receipt(uuid,uuid,integer,text,text,text)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('read',$1,$2,$3,$4,$5,NULL,NULL,$6,NULL)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_receipt(uuid,uuid,integer,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_receipt(uuid,uuid,integer,text,text,text) TO gmi_operator_runtime;

CREATE FUNCTION gmi.review_zero_claim(uuid,uuid,integer,text,text)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('claim',$1,$2,$3,$4,$5,NULL,NULL,NULL,NULL)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_claim(uuid,uuid,integer,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_claim(uuid,uuid,integer,text,text) TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.review_zero_take(uuid,uuid,integer,text,text,text,text)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('take',$1,$2,$3,$4,$5,NULL,$6,$7,NULL)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_take(uuid,uuid,integer,text,text,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_take(uuid,uuid,integer,text,text,text,text) TO gmi_authenticated_runtime;

CREATE FUNCTION gmi.review_zero_finish(uuid,uuid,integer,text,text,text,text,jsonb)
RETURNS jsonb LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
AS $wrapper$
    SELECT gmi.review_zero_reduce('finish',$1,$2,$3,$4,$5,NULL,$6,$7,$8)
$wrapper$;
REVOKE ALL ON FUNCTION gmi.review_zero_finish(uuid,uuid,integer,text,text,text,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_finish(uuid,uuid,integer,text,text,text,text,jsonb) TO gmi_authenticated_runtime;
CREATE FUNCTION gmi.review_zero_project(
    p_request uuid,p_owner uuid,p_position integer,p_release text,p_scope text,
    p_claim text,p_taken_check text,p_live_pid integer)
RETURNS TABLE(section_name text,lane_no integer,item_no integer,info_out jsonb,body_out bytea)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp SET row_security=on SET timezone='UTC'
SET datestyle='ISO, MDY' SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4
AS $zero_project$
DECLARE
  prior_study uuid;
  prior_task uuid;
  z_ledger text;
  z_four text;
  expected_paid bigint;
  p_trial uuid;
  p_first_study uuid;
  p_second_study uuid;
  p_first_ticket uuid;
  p_pointer uuid;
  p_second_ticket uuid;
  p_first_seal text;
  p_second_seal text;
  p_first_head text;
  p_pointer_binding text;
  p_second_head text;
  p_first_pin text;
  p_second_pin text;
  heads jsonb;
  held uuid;
  page jsonb;
  z_count bigint;
  z_auth CONSTANT jsonb := gmi.review_zero_environment();
  z_end timestamptz;
  z_cut CONSTANT text := pg_current_snapshot()::text;
  z_login text;
  z_lock CONSTANT bigint := 4294967296::bigint-pg_backend_pid();
BEGIN
  IF NOT @ZERO_TARGET@ OR current_user<>'gmi_auth_function_owner' OR pg_is_in_recovery()
     OR row_security_active('gmi.review_zero_steps'::regclass) IS DISTINCT FROM true
     OR has_schema_privilege(current_user,'gmi','CREATE')
     OR current_setting('transaction_read_only')<>'on'
     OR current_setting('transaction_isolation')<>'repeatable read'
     OR current_setting('row_security')<>'on' OR current_setting('TimeZone')<>'UTC'
     OR pg_current_xact_id_if_assigned() IS NOT NULL
     OR p_position IS DISTINCT FROM 0 OR p_live_pid IS NULL OR p_live_pid=pg_backend_pid()
     OR z_auth->'live' IS DISTINCT FROM 'true'::jsonb
     OR z_auth->>'owner' IS DISTINCT FROM p_owner::text
     OR z_auth->>'request' IS DISTINCT FROM p_request::text
     OR z_auth->>'scope' IS DISTINCT FROM p_scope
     OR z_auth->>'release' IS DISTINCT FROM p_release
     OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
     OR EXISTS(TABLE gmi.review_preparation) OR EXISTS(TABLE gmi.review_receipts)
     OR EXISTS(SELECT FROM gmi.evaluation_plans WHERE owner_id=p_owner AND withdrawn IS NULL)
     OR (SELECT count(*) FROM gmi.review_zero_steps)<>3
  THEN RAISE EXCEPTION 'Inactive projection' USING ERRCODE='Z3421'; END IF;
  SELECT encode(sha256(convert_to(jsonb_build_array(
             current_database(),r.oid::bigint,r.rolname)::text,'UTF8')),'hex')
    INTO STRICT z_login FROM pg_roles r WHERE r.rolname=session_user;
  IF z_login IS DISTINCT FROM z_auth->>'executor'
     OR current_setting('app.current_user_id',true) IS DISTINCT FROM p_owner::text
     OR nullif(current_setting('app.password_session_id',true),'') IS NULL
  THEN RAISE EXCEPTION 'Unbound projection' USING ERRCODE='Z3421'; END IF;

  -- Enforce row identity as well as step counts. The observer separately
  -- runs the complete #12600 chain and fingerprint check on a fresh backend.
  SELECT t.deadline INTO STRICT z_end
  FROM gmi.review_zero_steps i
  JOIN gmi.review_zero_steps c USING(request,owner_id,release,scope,deadline)
  JOIN gmi.review_zero_steps t USING(request,owner_id,release,scope,deadline)
  JOIN gmi.evaluation_panel_r2 h ON h.singleton=11 AND h.owner_id=t.owner_id
    AND h.ticket<>t.request AND h.seal=z_auth->>'predecessor_seal' AND h.ledger_pin=z_auth->>'ledger_pin'
  JOIN gmi.evaluation_plans p ON p.study=h.study AND p.owner_id=h.owner_id AND p.seal=h.seal
    AND p.withdrawn<=i.stamped
  WHERE i.step='issued' AND c.step='claimed' AND t.step='taken'
    AND i.request=p_request AND i.owner_id=p_owner AND i.scope=p_scope AND i.release=p_release
    AND i.prior=p_scope AND i.proof=c.prior AND c.proof=t.prior AND c.proof=p_claim
    AND t.readback=p_taken_check AND c.readback<>p_taken_check
    AND c.executor_pid=pg_backend_pid() AND t.executor_pid=c.executor_pid
    AND c.auth_pin=t.auth_pin AND t.auth_pin=encode(sha256(convert_to(
        current_setting('app.password_session_id',true),'UTF8')),'hex')
    AND i.stamped>=(z_auth->>'opens')::timestamptz AND i.stamped<=c.stamped AND c.stamped<=t.stamped
    AND t.stamped<=clock_timestamp() AND i.deadline=(z_auth->>'cutoff')::timestamptz
    AND i.deadline<=i.stamped+interval '10 minutes' AND clock_timestamp()<t.deadline;
  -- Require the separate live service connection. A held lock proves neither
  -- entitlement nor the actual guard verdict. Bind the PID to the host guard.
  IF NOT EXISTS (
       SELECT FROM pg_locks l JOIN pg_stat_activity a ON a.pid=l.pid
       WHERE l.locktype='advisory' AND l.database=a.datid AND a.datname=current_database()
         AND l.pid=p_live_pid AND a.usename=session_user
         AND l.classid=10997 AND l.objid=pg_backend_pid()::oid AND l.objsubid=2
         AND l.mode='ExclusiveLock' AND l.granted)
     OR NOT EXISTS (
       SELECT FROM pg_locks l WHERE l.locktype='advisory' AND l.pid=pg_backend_pid()
         AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
         AND l.classid=10997 AND l.objid::bigint=z_lock AND l.objsubid=2
         AND l.mode='ExclusiveLock' AND l.granted)
  THEN RAISE EXCEPTION 'Missing projection handoff' USING ERRCODE='Z3422'; END IF;
  -- Release only our session-level handoff before the first possible frame.
  -- A rollback does not restore a released session lock. Never re-arm it.
  IF pg_advisory_unlock(10997,-pg_backend_pid()) IS DISTINCT FROM true
  THEN RAISE EXCEPTION 'Unconfirmed projection handoff' USING ERRCODE='Z3422'; END IF;
  IF EXISTS (SELECT FROM pg_locks l WHERE l.locktype='advisory'
             AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
             AND l.classid=10997 AND l.objid::bigint=z_lock AND l.objsubid=2)
     OR clock_timestamp()>=z_end OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Invalid projection handoff' USING ERRCODE='Z3422'; END IF;

  -- The private receiver derives both studies solely from the approved #11
  -- antecedent and the panel ledger. The caller supplies NO research selector.
  -- All metadata and both research fragments use this single RR snapshot.
  IF (
WITH expected(tab,rule_name,cmd,grantees) AS (VALUES ('evaluation_attestations','evaluation_attestations_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_comparison_tasks','evaluation_comparison_tasks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_contacts','evaluation_contacts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_decisions','evaluation_decisions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_drafts','evaluation_drafts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_entries','evaluation_entries_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_holds','evaluation_holds_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_leases','evaluation_leases_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_packets','evaluation_packets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_marker_receipts','evaluation_panel_marker_receipts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_starts','evaluation_panel_starts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_plans','evaluation_plans_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_positions','evaluation_positions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_postings','evaluation_postings_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_prefixes','evaluation_prefixes_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_projections','evaluation_projections_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_results','evaluation_results_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_risk_checks','evaluation_risk_checks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_rosters','evaluation_rosters_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_plan','evaluation_source_plan_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_proposals','evaluation_source_proposals_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_windows','evaluation_source_windows_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_tickets','evaluation_tickets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_transfers','evaluation_transfers_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_read','SELECT','{gmi_auth_function_owner,gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_insert','INSERT','{gmi_schema_owner}'),
('model_queue','model_queue_functions','ALL','{gmi_auth_function_owner}'),
('source_turns','source_turns_functions','ALL','{gmi_auth_function_owner}'),
('model_queue','model_queue_operator','SELECT','{gmi_operator_runtime}'),
('source_turns','source_turns_operator','SELECT','{gmi_operator_runtime}'), ('model_queue','administration_incident_source','SELECT','{gmi_operator_function_owner}'),
('evaluation_panel_isolations','evaluation_panel_isolations_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_assessments','evaluation_assessment_read','SELECT','{gmi_auth_function_owner}')), 
principal AS (
    SELECT r.rolname, r.rolcanlogin, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
        r.rolreplication, r.rolbypassrls, current_setting('row_security') AS rls,
        pg_get_userbyid(n.nspowner) AS schema_owner,
        has_schema_privilege(n.oid,'USAGE') AS usage_ok,
        has_schema_privilege(n.oid,'CREATE') AS can_create,
        EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
            WHERE m.member=r.oid) AS member_of_other
    FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_namespace n
    WHERE r.rolname=current_user AND n.nspname='gmi'
), relations AS (
    SELECT c.relname AS tab, c.relkind, c.relpersistence,
        pg_get_userbyid(c.relowner) AS table_owner,
        c.relrowsecurity, c.relforcerowsecurity, row_security_active(c.oid) AS active,
        has_table_privilege(c.oid,'SELECT') AS can_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND NOT a.is_grantable
            AND a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                           WHERE rolname=current_user)) AS direct_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND a.grantee<>c.relowner
              AND (a.is_grantable OR NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_roles gr WHERE gr.oid=a.grantee
                  AND (gr.rolname=current_user OR (gr.rolname='gmi_operator_runtime'
                      AND c.relname IN ('model_queue','source_turns')))
              ))) AS unsafe_read,
        EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i
            WHERE i.inhparent=c.oid OR i.inhrelid=c.oid) AS inherited
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname IN (SELECT tab FROM expected)
), incident_columns AS (
    SELECT col.attname AS field, (
        a.privilege_type='SELECT' AND NOT a.is_grantable AND
        a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                   WHERE rolname='gmi_operator_function_owner')
    ) AS permitted
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_catalog.pg_attribute col ON col.attrelid=c.oid
    CROSS JOIN LATERAL pg_catalog.aclexplode(col.attacl) a
    WHERE n.nspname='gmi' AND c.relname='model_queue'
        AND col.attnum>0 AND NOT col.attisdropped
), policies AS (
    SELECT tablename AS tab, policyname AS rule_name, cmd,
        ARRAY(SELECT id FROM pg_catalog.unnest(roles) x(id)
              ORDER BY id::text COLLATE "C")::text AS grantees,
        permissive, qual, with_check
    FROM pg_catalog.pg_policies
    WHERE schemaname='gmi' AND tablename IN (SELECT tab FROM expected)
)
,
required_cols(tab,field) AS (VALUES ('evaluation_panel_isolations','singleton'),('evaluation_panel_isolations','owner_id'),('evaluation_panel_isolations','study'),('evaluation_panel_isolations','ticket'),('evaluation_panel_isolations','operation'),('evaluation_panel_isolations','contact'),('evaluation_panel_isolations','seal'),('evaluation_panel_isolations','head'),('evaluation_panel_isolations','account_day'),('evaluation_panel_isolations','withdrawn'),('evaluation_panel_isolations','decision_pin'),('evaluation_panel_assessments','singleton'),('evaluation_panel_assessments','owner_id'),('evaluation_panel_assessments','operation'),('evaluation_panel_assessments','account_day'),('evaluation_panel_assessments','units')),
allowed AS (
 SELECT r.tab, r.field
 FROM required_cols r JOIN pg_catalog.pg_namespace n ON n.nspname='gmi'
 JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname=r.tab
 JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attname=r.field
 WHERE a.attnum>0 AND NOT a.attisdropped
 AND has_column_privilege(c.oid,a.attnum,'SELECT')
 AND NOT has_any_column_privilege(c.oid,'INSERT,UPDATE')
 AND NOT EXISTS (SELECT FROM pg_catalog.pg_attribute u
    CROSS JOIN LATERAL pg_catalog.aclexplode(u.attacl) x
    WHERE u.attrelid=c.oid AND u.attnum>0 AND NOT u.attisdropped
      AND x.privilege_type='SELECT' AND x.grantee<>c.relowner
      AND (x.is_grantable OR x.grantee<>current_user::regrole::oid))
)
SELECT (
SELECT (
    (SELECT count(*) FROM principal WHERE rolname='gmi_auth_function_owner'
        AND schema_owner='gmi_schema_owner' AND rls='on' AND usage_ok
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls OR can_create OR member_of_other))=1
    AND (SELECT count(*) FROM relations)=31
    AND (SELECT count(*) FROM policies)=37
    AND (SELECT count(*) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM incident_columns
        WHERE NOT permitted OR permitted IS NULL OR field NOT IN (
            'owner_user_id','kind','operation_id','state','created_at','deadline','finished_at'
        )
    )
    AND (SELECT count(DISTINCT field) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE NOT EXISTS (
            SELECT 1 FROM relations c JOIN policies p ON p.tab=c.tab
            WHERE c.tab=e.tab AND c.relkind='r' AND c.relpersistence='p'
                AND c.table_owner='gmi_schema_owner' AND NOT c.inherited
                AND c.relrowsecurity AND c.relforcerowsecurity AND c.active
                AND c.can_read AND c.direct_read AND NOT c.unsafe_read
                AND p.rule_name=e.rule_name AND p.cmd=e.cmd AND p.grantees=e.grantees
                AND p.permissive='PERMISSIVE'
                AND ((p.cmd='INSERT' AND p.qual IS NULL)
                  OR (p.cmd IN ('ALL','SELECT') AND p.qual='true'))
                AND ((p.cmd='SELECT' AND p.with_check IS NULL)
                  OR (p.cmd IN ('ALL','INSERT') AND p.with_check='true'))
        )
    )
) AS fourth_visible
) IS TRUE
 AND (SELECT count(DISTINCT (tab,field)) FROM allowed)=16 AS fourth_visible
) IS DISTINCT FROM TRUE
  THEN RAISE EXCEPTION 'Incomplete visibility' USING ERRCODE='Z3423'; END IF;
  SELECT h.old_study,h.old_task,h.ledger_pin,h.research_paid,f.seal,p.trial_id,
         p.seal,i.operation
    INTO STRICT prior_study,prior_task,z_ledger,expected_paid,z_four,p_trial,
                p_second_seal,held
    FROM gmi.evaluation_panel_r2 h
    JOIN gmi.evaluation_panel_r2 f ON f.singleton=4 AND f.owner_id=h.owner_id
       AND f.old_study=h.old_study AND f.old_task=h.old_task AND f.ledger_pin=h.ledger_pin
    JOIN gmi.evaluation_plans p ON p.study=h.old_study AND p.owner_id=h.owner_id
       AND p.withdrawn<=clock_timestamp()
    JOIN gmi.evaluation_panel_isolations i ON i.singleton=1 AND i.owner_id=h.owner_id
       AND i.ticket=h.old_task AND i.study=h.old_study AND i.seal=p.seal AND i.withdrawn=p.withdrawn
    JOIN gmi.evaluation_positions v ON v.operation=i.operation AND v.ticket=i.ticket
       AND v.position=1 AND v.slot=24
    WHERE h.singleton=11 AND h.owner_id=p_owner
       AND h.ledger_pin=z_auth->>'ledger_pin' AND h.seal=z_auth->>'predecessor_seal';

  -- Exact native 49-address ledger, including the paid invalid predecessor.
  -- No dynamic SQL and no fallback to broad table access.
  IF (
WITH source AS MATERIALIZED (
    SELECT p.trial_id AS trial,p.seal,p.withdrawn,first_lane.binding AS first_binding,
        first_lane.stopped AS first_end,second_lane.ticket AS second_ticket,
        second_lane.stopped AS second_end,r.samples[2] AS sample,
        att.pin,att.proof,att.checksum,att.approved,pair.head,
        z_old_page.doc,z_old_page.doc->'continuation' AS link
    FROM gmi.evaluation_plans p
    JOIN gmi.evaluation_packets packet ON packet.study=p.study
        AND p.seal=encode(sha256(packet.packet),'hex')
    CROSS JOIN LATERAL (
        SELECT convert_from(packet.packet,'UTF8')::jsonb doc OFFSET 0) z_old_page
    JOIN gmi.evaluation_rosters r ON r.study=p.study AND p.owner_id=r.owner_id
        AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn
        AND r.deadline=p.deadline AND cardinality(r.samples)=2
        AND r.budget=z_old_page.doc->'budget'
    JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
        AND stop.decided=p.withdrawn
    JOIN gmi.evaluation_tickets first_lane ON first_lane.study=p.study
        AND first_lane.lane=1
        AND first_lane.ticket::text=z_old_page.doc#>>'{continuation,ticket}'
    JOIN gmi.evaluation_drafts d ON d.ticket=first_lane.ticket AND d.frozen_retry
        AND d.approved=first_lane.stopped AND d.expires=p.deadline
    JOIN gmi.evaluation_tickets second_lane ON second_lane.study=p.study
        AND second_lane.lane=2 AND second_lane.opens>=first_lane.stopped
    JOIN gmi.evaluation_attestations att ON att.ticket=second_lane.ticket
        AND att.pin=encode(sha256(att.document),'hex')
    JOIN gmi.evaluation_entries rubric ON rubric.ticket=att.ticket
        AND rubric.kind='inventory' AND rubric.position=3 AND rubric.prior=att.prior
        AND rubric.evidence=att.proof AND rubric.checksum=att.checksum
        AND rubric.recorded>=att.approved
    JOIN gmi.evaluation_entries pair ON pair.ticket=att.ticket AND pair.kind='pair'
        AND pair.position=23
        AND pair.recorded BETWEEN rubric.recorded AND second_lane.stopped
    JOIN gmi.evaluation_tickets blind ON blind.study=p.study AND blind.lane=0
        AND blind.ticket=prior_task AND blind.stopped=p.withdrawn
        AND blind.opens>=second_lane.stopped
    WHERE p.owner_id=p_owner AND p.study=prior_study
        AND z_old_page.doc#>>'{order,rules,review_protocol}'='6ed36b436f1eba0c8d993d624329770b8c7095219591c65d8fa9a6b1132c6f0c'
        AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e
            WHERE e.ticket=att.ticket AND e.seq>pair.seq)
        AND (SELECT count(*) FROM gmi.evaluation_positions v
            WHERE v.ticket=second_lane.ticket)=16
), addresses AS MATERIALIZED (
    SELECT jsonb_array_elements_text(
        (link->'operations') || jsonb_build_array(link#>>'{draft,operation}')
        || (link#>'{review,operations}') || jsonb_build_array(link#>>'{review,failed}',
            link#>>'{recovery,operation}') || (link#>'{recheck,operations}')
        || jsonb_build_array(link#>>'{recheck,failed}') || (link#>'{sealed,operations}')
        || (link#>'{lookup_retry,comparison,operations}')
        || jsonb_build_array(link#>>'{lookup_retry,third,operation}')
        || (doc#>'{frozen,operations}') || jsonb_build_array(doc#>>'{frozen,failed}')
    )::uuid AS operation FROM source
    UNION ALL
    SELECT v.operation FROM source s
    JOIN gmi.evaluation_positions v ON v.ticket=s.second_ticket
        AND v.sample=s.sample AND v.position=v.slot AND v.slot BETWEEN 8 AND 23
), books AS MATERIALIZED (
    SELECT v.operation,x.state,x.consumed,
        jsonb_build_array(v.operation,v.ticket,v.slot,v.sample,v.pin,v.request,
            h.issued,h.dispatched,h.account_day,
            encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
            x.state,x.recorded,x.evidence,x.consumed,x.bill,
            posts.items,contacts.items,checks.items) AS item
    FROM addresses a JOIN gmi.evaluation_positions v USING(operation)
    JOIN gmi.evaluation_tickets t USING(ticket)
    JOIN gmi.evaluation_plans p ON p.study=t.study
    JOIN gmi.evaluation_results x USING(operation)
    LEFT JOIN gmi.evaluation_holds h USING(operation)
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(b) ORDER BY b.reason) AS items,
            max(b.held_change) AS reserved,
            count(*) AS n, sum(b.held_change) AS held,sum(b.spent_change) AS spent,
            count(*) FILTER(WHERE b.reason IN ('reserve','settle')
                AND b.account_day=h.account_day
                AND ((b.reason='reserve' AND b.spent_change=0
                    AND b.held_change>=x.consumed)
                OR (b.reason='settle' AND b.spent_change=x.consumed
                    AND b.held_change<0))) AS accounted
        FROM gmi.evaluation_postings b WHERE b.operation=v.operation
    ) posts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(c)-'transition_xid' ORDER BY c.ordinal) AS items,
            count(*) AS n,max(c.ordinal) AS last,
            count(*) FILTER(WHERE c.status='completed') AS complete,
            bool_and((c.received BETWEEN c.checked AND x.recorded
                AND c.checked>=c.issued AND c.fingerprint IS NOT NULL) IS TRUE) AS done
        FROM gmi.evaluation_contacts c WHERE c.operation=v.operation
    ) contacts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(k) ORDER BY k.reason) AS items,
            count(*) AS n,
            count(DISTINCT k.reason) FILTER (WHERE k.reason IN (
                'reserve','dispatch','confirm') AND k.ticket=v.ticket
                AND k.checked BETWEEN h.issued AND x.recorded
                AND k.exposure=posts.reserved) AS checked
        FROM gmi.evaluation_risk_checks k WHERE k.operation=v.operation
    ) checks
    WHERE p.owner_id=p_owner AND p.trial_id=(SELECT trial FROM source)
        AND t.lane IN (1,2) AND v.position=v.slot AND v.slot BETWEEN 1 AND 23
        AND x.recorded BETWEEN t.opens AND t.stopped
        AND ((x.state='skipped' AND v.request IS NULL AND h.operation IS NULL
              AND posts.n=0 AND contacts.n=0 AND checks.n=0)
          OR (x.state IN ('answered','invalid') AND v.request IS NOT NULL
              AND h.dispatched BETWEEN h.issued AND x.recorded
              AND h.response_id IS NOT NULL AND x.consumed>0
              AND posts.n=2 AND posts.accounted=2 AND posts.held=0
              AND posts.spent=x.consumed AND checks.n=3 AND checks.checked=3
              AND contacts.done AND contacts.complete=1 AND contacts.n=contacts.last+1
              AND contacts.items->-1->>'status'='completed'))
)
SELECT encode(sha256(convert_to(jsonb_build_array(
    (SELECT to_jsonb(s)-'doc'-'link' FROM source s),
    jsonb_agg(item ORDER BY operation))::text,'UTF8')),'hex')
FROM books
HAVING count(*)=49 AND count(DISTINCT operation)=49
    AND count(*) FILTER(WHERE state='invalid')=4
    AND count(*) FILTER(WHERE state='skipped')=4
    AND count(*) FILTER(WHERE state='answered')=41
    AND sum(consumed)=expected_paid AND expected_paid>0
    AND expected_paid+9437812000::bigint<=14000000000::bigint
) IS DISTINCT FROM z_ledger
     OR clock_timestamp()>=z_end OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Changed research history' USING ERRCODE='Z3423'; END IF;
  p_second_study:=prior_study;
  SELECT convert_from(k.packet,'UTF8')::jsonb INTO STRICT page
    FROM gmi.evaluation_packets k WHERE k.study=prior_study
     AND encode(sha256(k.packet),'hex')=p_second_seal;
  p_first_seal:=page#>>'{continuation,sealed,seal}';
  p_first_pin:=page#>>'{continuation,sealed,receipt}';
  p_first_head:=page#>>'{continuation,sealed,head}';
  SELECT t.study,t.ticket INTO STRICT p_first_study,p_first_ticket
    FROM gmi.evaluation_tickets t JOIN gmi.evaluation_plans p USING(study)
    WHERE t.ticket::text=page#>>'{continuation,sealed,ticket}' AND t.lane=1
      AND p.owner_id=p_owner AND p.trial_id=p_trial AND p.seal=p_first_seal
      AND t.stopped<=p.withdrawn;
  SELECT t.ticket,t.binding INTO STRICT p_pointer,p_pointer_binding
    FROM gmi.evaluation_tickets t WHERE t.study=prior_study AND t.lane=1
      AND t.ticket::text=page#>>'{continuation,ticket}';
  SELECT t.ticket,j.head,a.pin INTO STRICT p_second_ticket,p_second_head,p_second_pin
    FROM gmi.evaluation_tickets t JOIN gmi.evaluation_entries j USING(ticket)
    JOIN gmi.evaluation_attestations a USING(ticket)
    WHERE t.study=prior_study AND t.lane=2 AND j.kind='pair' AND j.position=23
      AND a.pin=encode(sha256(a.document),'hex');
  heads:=jsonb_build_array(p_pointer_binding,p_second_head);
  
DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH gate AS MATERIALIZED (
    SELECT checked.fourth_visible AND (
pg_catalog.current_setting('transaction_read_only') = 'on'
AND pg_catalog.current_setting('transaction_isolation')
    IN ('repeatable read', 'serializable')
) AS fourth_visible
    FROM (WITH expected(tab,rule_name,cmd,grantees) AS (VALUES ('evaluation_attestations','evaluation_attestations_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_comparison_tasks','evaluation_comparison_tasks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_contacts','evaluation_contacts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_decisions','evaluation_decisions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_drafts','evaluation_drafts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_entries','evaluation_entries_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_holds','evaluation_holds_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_leases','evaluation_leases_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_packets','evaluation_packets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_marker_receipts','evaluation_panel_marker_receipts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_starts','evaluation_panel_starts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_plans','evaluation_plans_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_positions','evaluation_positions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_postings','evaluation_postings_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_prefixes','evaluation_prefixes_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_projections','evaluation_projections_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_results','evaluation_results_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_risk_checks','evaluation_risk_checks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_rosters','evaluation_rosters_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_plan','evaluation_source_plan_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_proposals','evaluation_source_proposals_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_windows','evaluation_source_windows_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_tickets','evaluation_tickets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_transfers','evaluation_transfers_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_read','SELECT','{gmi_auth_function_owner,gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_insert','INSERT','{gmi_schema_owner}'),
('model_queue','model_queue_functions','ALL','{gmi_auth_function_owner}'),
('source_turns','source_turns_functions','ALL','{gmi_auth_function_owner}'),
('model_queue','model_queue_operator','SELECT','{gmi_operator_runtime}'),
('source_turns','source_turns_operator','SELECT','{gmi_operator_runtime}'), ('model_queue','administration_incident_source','SELECT','{gmi_operator_function_owner}')), 
principal AS (
    SELECT r.rolname, r.rolcanlogin, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
        r.rolreplication, r.rolbypassrls, current_setting('row_security') AS rls,
        pg_get_userbyid(n.nspowner) AS schema_owner,
        has_schema_privilege(n.oid,'USAGE') AS usage_ok,
        has_schema_privilege(n.oid,'CREATE') AS can_create,
        EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
            WHERE m.member=r.oid) AS member_of_other
    FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_namespace n
    WHERE r.rolname=current_user AND n.nspname='gmi'
), relations AS (
    SELECT c.relname AS tab, c.relkind, c.relpersistence,
        pg_get_userbyid(c.relowner) AS table_owner,
        c.relrowsecurity, c.relforcerowsecurity, row_security_active(c.oid) AS active,
        has_table_privilege(c.oid,'SELECT') AS can_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND NOT a.is_grantable
            AND a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                           WHERE rolname=current_user)) AS direct_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND a.grantee<>c.relowner
              AND (a.is_grantable OR NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_roles gr WHERE gr.oid=a.grantee
                  AND (gr.rolname=current_user OR (gr.rolname='gmi_operator_runtime'
                      AND c.relname IN ('model_queue','source_turns')))
              ))) AS unsafe_read,
        EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i
            WHERE i.inhparent=c.oid OR i.inhrelid=c.oid) AS inherited
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname IN (SELECT tab FROM expected)
), incident_columns AS (
    SELECT col.attname AS field, (
        a.privilege_type='SELECT' AND NOT a.is_grantable AND
        a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                   WHERE rolname='gmi_operator_function_owner')
    ) AS permitted
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_catalog.pg_attribute col ON col.attrelid=c.oid
    CROSS JOIN LATERAL pg_catalog.aclexplode(col.attacl) a
    WHERE n.nspname='gmi' AND c.relname='model_queue'
        AND col.attnum>0 AND NOT col.attisdropped
), policies AS (
    SELECT tablename AS tab, policyname AS rule_name, cmd,
        ARRAY(SELECT id FROM pg_catalog.unnest(roles) x(id)
              ORDER BY id::text COLLATE "C")::text AS grantees,
        permissive, qual, with_check
    FROM pg_catalog.pg_policies
    WHERE schemaname='gmi' AND tablename IN (SELECT tab FROM expected)
)
 
SELECT (
    (SELECT count(*) FROM principal WHERE rolname='gmi_auth_function_owner'
        AND schema_owner='gmi_schema_owner' AND rls='on' AND usage_ok
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls OR can_create OR member_of_other))=1
    AND (SELECT count(*) FROM relations)=29
    AND (SELECT count(*) FROM policies)=35
    AND (SELECT count(*) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM incident_columns
        WHERE NOT permitted OR permitted IS NULL OR field NOT IN (
            'owner_user_id','kind','operation_id','state','created_at','deadline','finished_at'
        )
    )
    AND (SELECT count(DISTINCT field) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE NOT EXISTS (
            SELECT 1 FROM relations c JOIN policies p ON p.tab=c.tab
            WHERE c.tab=e.tab AND c.relkind='r' AND c.relpersistence='p'
                AND c.table_owner='gmi_schema_owner' AND NOT c.inherited
                AND c.relrowsecurity AND c.relforcerowsecurity AND c.active
                AND c.can_read AND c.direct_read AND NOT c.unsafe_read
                AND p.rule_name=e.rule_name AND p.cmd=e.cmd AND p.grantees=e.grantees
                AND p.permissive='PERMISSIVE'
                AND ((p.cmd='INSERT' AND p.qual IS NULL)
                  OR (p.cmd IN ('ALL','SELECT') AND p.qual='true'))
                AND ((p.cmd='SELECT' AND p.with_check IS NULL)
                  OR (p.cmd IN ('ALL','INSERT') AND p.with_check='true'))
        )
    )
) AS fourth_visible
) AS checked
)
SELECT gate.fourth_visible, h.*
FROM gate
LEFT JOIN LATERAL (
    
WITH enrolled AS MATERIALIZED (
    SELECT singleton, owner_id, old_study, old_task, ledger_pin, study, ticket, seal, protocol_hash, release, history_pin, projection_pin, approval, deadline, research_paid
    FROM gmi.evaluation_panel_r2
    WHERE singleton IN (4,5) AND owner_id=p_owner AND old_study=prior_study
        AND old_task=prior_task AND ledger_pin=z_ledger
), tickets AS MATERIALIZED (
    SELECT t.ticket FROM gmi.evaluation_tickets t
    JOIN enrolled g ON g.singleton=4 AND g.study=t.study
), positions AS MATERIALIZED (
    SELECT v.operation FROM gmi.evaluation_positions v JOIN tickets USING(ticket)
), registration AS MATERIALIZED (
    SELECT g.study,k.registered, CASE WHEN encode(sha256(k.packet),'hex')=g.seal
        THEN convert_from(k.packet,'UTF8')::jsonb END AS doc
    FROM enrolled g
    JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id
        AND p.seal=g.seal
    JOIN gmi.evaluation_panel_preview x ON x.singleton=1 AND x.old_seal=g.seal
        AND x.owner_id=g.owner_id AND x.ledger_pin=g.ledger_pin
    JOIN gmi.evaluation_packets k ON k.study=g.study
    WHERE g.singleton=4 AND g.seal=z_four
)
SELECT
    (g4.protocol_hash='a72701867aa4ff7416d289b5067bcc00295b38d6b2c3da0321f950233bcea061' AND r4.review=9182736000
    AND 
    g4.approval=r4.approval AND g4.deadline>r4.opens AND g4.deadline<=p4.deadline
    AND r4.trial_id=p4.trial_id AND r4.deadline=p4.deadline
    AND r4.day_receipt IS NOT DISTINCT FROM p4.day_receipt
    AND cardinality(r4.samples)=2
    AND EXISTS (SELECT 1 FROM gmi.evaluation_mandates m
        JOIN gmi.evaluation_decisions d ON d.study=m.study AND d.lane=-1
        WHERE m.study=p4.study AND m.owner_id=p4.owner_id AND m.trial_id=p4.trial_id
            AND m.seal=p4.seal AND m.scope=p4.scope AND m.deadline=p4.deadline
            AND m.budget=r4.budget
            AND m.budget#>>'{daily,receipt}' IS NOT DISTINCT FROM p4.day_receipt
            AND d.decided<=saved.registered AND saved.registered<=mr.installed)
    AND saved.doc->>'version'='paired-continuation-v1'
    AND saved.doc->>'scope'=p4.scope AND saved.doc->'budget'=r4.budget
    AND (saved.doc#>>'{order,opens}')::timestamptz=r4.opens
    AND (saved.doc#>>'{order,closes}')::timestamptz=r4.deadline

    AND 
    saved.doc#>>'{continuation,ticket}'=mr.first_ticket::text
    AND saved.doc#>>'{order,rules,study}'=g4.study::text
    AND saved.doc#>>'{order,rules,review_protocol}'=g4.protocol_hash
    AND saved.doc#>>'{order,owner}'=g4.owner_id::text
    AND saved.doc#>>'{order,approval}'=r4.approval
    AND saved.doc->>'trial'=r4.trial_id::text
    AND saved.doc->>'deployment'=g4.release
    AND CASE WHEN jsonb_typeof(saved.doc#>'{order,selections}')='array'
        THEN jsonb_array_length(saved.doc#>'{order,selections}')=2 ELSE false END
    AND saved.doc#>>'{order,selections,0,sample}'=r4.samples[1]::text
    AND saved.doc#>>'{order,selections,1,sample}'=r4.samples[2]::text
    AND duration.seconds BETWEEN 1 AND 10800
    AND t1.deadline=least(r4.deadline,r4.opens+duration.seconds*interval '1 second')
    AND t2.deadline=t1.deadline
    AND (SELECT count(*) FROM gmi.evaluation_source_windows w WHERE w.study=g4.study)=2
    AND (SELECT count(*) FROM gmi.evaluation_source_windows w
        WHERE w.study=g4.study AND w.owner_id=g4.owner_id AND w.trial_id=r4.trial_id
            AND w.approval=r4.approval AND w.opens=r4.opens AND w.stopped_at=r4.opens
            AND w.activated_at IS NULL AND w.deadline=t1.deadline
            AND ((w.sample=r4.samples[1]
                    AND w.target=saved.doc#>>'{order,selections,0,target}')
              OR (w.sample=r4.samples[2]
                    AND w.target=saved.doc#>>'{order,selections,1,target}')))=2
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_decisions d
        WHERE d.study=g4.study AND d.lane>0)
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_source_plan v
        WHERE v.sample IN (r4.samples[1],r4.samples[2]))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_positions v
        WHERE (v.sample IN (r4.samples[1],r4.samples[2])
            AND (v.ticket<>g4.ticket OR v.slot<24))
           OR v.operation IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.model_queue a
        WHERE a.operation_id IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.source_turns a
        WHERE a.operation_id IN (t1.ticket,t2.ticket))

    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_drafts a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_prefixes a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_attestations a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_transfers a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_projections a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_source_proposals a WHERE a.ticket IN (t1.ticket,t2.ticket))
    AND NOT EXISTS (SELECT 1 FROM gmi.evaluation_comparison_tasks a WHERE a.ticket IN (t1.ticket,t2.ticket))) IS TRUE AS marker__matches,
    g4.singleton AS enrollment__singleton,
    g4.owner_id AS enrollment__owner_id,
    g4.old_study AS enrollment__old_study,
    g4.old_task AS enrollment__old_task,
    g4.ledger_pin AS enrollment__ledger_pin,
    g4.study AS enrollment__study,
    g4.ticket AS enrollment__ticket,
    g4.seal AS enrollment__seal,
    g4.protocol_hash AS enrollment__protocol_hash,
    g4.release AS enrollment__release,
    g4.history_pin AS enrollment__history_pin,
    g4.projection_pin AS enrollment__projection_pin,
    g4.approval AS enrollment__approval,
    g4.deadline AS enrollment__deadline,
    g4.research_paid AS enrollment__research_paid,
    p4.study AS plan__study,
    p4.owner_id AS plan__owner_id,
    p4.trial_id AS plan__trial_id,
    p4.seal AS plan__seal,
    p4.deadline AS plan__deadline,
    p4.withdrawn AS plan__withdrawn,
    r4.study AS roster__study,
    r4.owner_id AS roster__owner_id,
    r4.trial_id AS roster__trial_id,
    r4.approval AS roster__approval,
    r4.samples AS roster__samples,
    r4.review AS roster__review,
    r4.opens AS roster__opens,
    r4.deadline AS roster__deadline,
    r4.stopped AS roster__stopped,
    mr.study AS markers__study,
    mr.first_ticket AS markers__first_ticket,
    mr.second_ticket AS markers__second_ticket,
    mr.installed AS markers__installed,
    t1.study AS first__study,
    t1.ticket AS first__ticket,
    t1.lane AS first__lane,
    t1.binding AS first__binding,
    t1.opens AS first__opens,
    t1.deadline AS first__deadline,
    t1.stopped AS first__stopped,
    t2.study AS second__study,
    t2.ticket AS second__ticket,
    t2.lane AS second__lane,
    t2.binding AS second__binding,
    t2.opens AS second__opens,
    t2.deadline AS second__deadline,
    t2.stopped AS second__stopped,
    t0.study AS registration__study,
    t0.ticket AS registration__ticket,
    t0.lane AS registration__lane,
    t0.binding AS registration__binding,
    t0.opens AS registration__opens,
    t0.deadline AS registration__deadline,
    t0.stopped AS registration__stopped,
    permit.study AS permit__study,
    permit.request_id AS permit__request_id,
    permit.lane AS permit__lane,
    permit.decided AS permit__decided,
    withdrawal.study AS stop__study,
    withdrawal.request_id AS stop__request_id,
    withdrawal.lane AS stop__lane,
    withdrawal.decided AS stop__decided,
    q.operation_id AS queue__operation_id,
    q.owner_user_id AS queue__owner_user_id,
    q.kind AS queue__kind,
    q.state AS queue__state,
    q.created_at AS queue__created_at,
    q.deadline AS queue__deadline,
    q.finished_at AS queue__finished_at,
    admit.ticket AS admit__ticket,
    admit.operation AS admit__operation,
    admit.reason AS admit__reason,
    admit.exposure AS admit__exposure,
    admit.checked AS admit__checked,
    totals.study AS counts__study,
    totals.binding_uses AS counts__binding_uses,
    totals.tickets AS counts__tickets,
    totals.risk_checks AS counts__risk_checks,
    totals.starts AS counts__starts,
    totals.leases AS counts__leases,
    totals.entries AS counts__entries,
    totals.positions AS counts__positions,
    totals.holds AS counts__holds,
    totals.contacts AS counts__contacts,
    totals.results AS counts__results,
    totals.postings AS counts__postings,
    pv.singleton AS preview__singleton,
    pv.owner_id AS preview__owner_id,
    pv.study AS preview__study,
    pv.ticket AS preview__ticket,
    pv.seal AS preview__seal,
    pv.release AS preview__release,
    pv.history_pin AS preview__history_pin,
    pv.projection_pin AS preview__projection_pin,
    pv.ledger_pin AS preview__ledger_pin,
    pv.old_seal AS preview__old_seal,
    pv.decision AS preview__decision,
    pv.born AS preview__born,
    pv.cutoff AS preview__cutoff,
    g5.singleton AS successor__singleton,
    g5.owner_id AS successor__owner_id,
    g5.old_study AS successor__old_study,
    g5.old_task AS successor__old_task,
    g5.ledger_pin AS successor__ledger_pin,
    g5.study AS successor__study,
    g5.ticket AS successor__ticket,
    g5.seal AS successor__seal,
    g5.protocol_hash AS successor__protocol_hash,
    g5.release AS successor__release,
    g5.history_pin AS successor__history_pin,
    g5.projection_pin AS successor__projection_pin,
    g5.approval AS successor__approval,
    g5.deadline AS successor__deadline,
    g5.research_paid AS successor__research_paid,
    r5.study AS successor_roster__study,
    r5.owner_id AS successor_roster__owner_id,
    r5.trial_id AS successor_roster__trial_id,
    r5.approval AS successor_roster__approval,
    r5.samples AS successor_roster__samples,
    r5.review AS successor_roster__review,
    r5.opens AS successor_roster__opens,
    r5.deadline AS successor_roster__deadline,
    r5.stopped AS successor_roster__stopped
FROM enrolled g4
JOIN registration saved ON saved.study=g4.study
CROSS JOIN LATERAL (
    SELECT CASE WHEN jsonb_typeof(saved.doc#>'{order,rules,max_seconds}')='number'
        AND saved.doc#>>'{order,rules,max_seconds}' ~ '^[1-9][0-9]{0,4}$'
        THEN (saved.doc#>>'{order,rules,max_seconds}')::integer END AS seconds
) duration
JOIN enrolled g5 ON g5.singleton=5
JOIN gmi.evaluation_plans p4 ON p4.study=g4.study AND p4.owner_id=g4.owner_id
JOIN gmi.evaluation_rosters r4 ON r4.study=g4.study AND r4.owner_id=g4.owner_id
JOIN gmi.evaluation_rosters r5 ON r5.study=g5.study AND r5.owner_id=g5.owner_id
JOIN gmi.evaluation_panel_marker_receipts mr ON mr.study=g4.study
JOIN gmi.evaluation_tickets t1 ON t1.study=g4.study AND t1.lane=1
JOIN gmi.evaluation_tickets t2 ON t2.study=g4.study AND t2.lane=2
JOIN gmi.evaluation_tickets t0 ON t0.study=g4.study AND t0.lane=0
JOIN gmi.evaluation_decisions permit ON permit.study=g4.study AND permit.lane=0
JOIN gmi.evaluation_decisions withdrawal
    ON withdrawal.study=g4.study AND withdrawal.lane=-2
JOIN gmi.model_queue q ON q.operation_id=t0.ticket AND q.kind='experiment'
    AND q.owner_user_id=g4.owner_id
JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t0.ticket AND admit.reason='admit'
JOIN gmi.evaluation_panel_preview pv ON pv.singleton=1
    AND pv.owner_id=g4.owner_id AND pv.ledger_pin=g4.ledger_pin
CROSS JOIN LATERAL (
    SELECT g4.study,
        (SELECT count(t.ticket) FROM gmi.evaluation_tickets t
            WHERE t.binding=t0.binding) AS binding_uses,
        (SELECT count(ticket) FROM tickets) AS tickets,
        (SELECT count(k.ticket) FROM gmi.evaluation_risk_checks k
            JOIN tickets USING(ticket)) AS risk_checks,
        (SELECT count(s.ticket) FROM gmi.evaluation_panel_starts s
            JOIN tickets USING(ticket)) AS starts,
        (SELECT count(l.ticket) FROM gmi.evaluation_leases l
            JOIN tickets USING(ticket)) AS leases,
        (SELECT count(e.ticket) FROM gmi.evaluation_entries e
            JOIN tickets USING(ticket)) AS entries,
        (SELECT count(operation) FROM positions) AS positions,
        (SELECT count(h.operation) FROM gmi.evaluation_holds h
            JOIN positions USING(operation)) AS holds,
        (SELECT count(c.operation) FROM gmi.evaluation_contacts c
            JOIN positions USING(operation)) AS contacts,
        (SELECT count(x.operation) FROM gmi.evaluation_results x
            JOIN positions USING(operation)) AS results,
        (SELECT count(b.operation) FROM gmi.evaluation_postings b
            JOIN positions USING(operation)) AS postings
) totals
WHERE g4.singleton=4

    LIMIT CASE WHEN gate.fourth_visible IS TRUE THEN 2 ELSE 0 END
) h ON true
 LOOP
    z_count:=z_count+1;
    IF z_count>1 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    IF z_each_12617.fourth_visible IS DISTINCT FROM true OR z_each_12617.marker__matches IS DISTINCT FROM true
       OR z_each_12617.enrollment__singleton IS DISTINCT FROM 4 OR z_each_12617.enrollment__seal IS DISTINCT FROM z_four
       OR z_each_12617.counts__binding_uses IS DISTINCT FROM 1
       OR z_each_12617.counts__tickets IS DISTINCT FROM 3 OR z_each_12617.counts__risk_checks IS DISTINCT FROM 1
       OR (z_each_12617.counts__starts,z_each_12617.counts__leases,z_each_12617.counts__entries,z_each_12617.counts__positions,
           z_each_12617.counts__holds,z_each_12617.counts__contacts,z_each_12617.counts__results,z_each_12617.counts__postings)
          IS DISTINCT FROM (0,0,0,0,0,0,0,0)
    THEN RAISE EXCEPTION 'Inactive history changed' USING ERRCODE='Z3423'; END IF;
    RETURN QUERY SELECT 'meta_fourth'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>1 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH permit AS MATERIALIZED (
 SELECT @ZERO_TARGET@ AND current_user='gmi_auth_function_owner'
  AND current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND current_setting('TimeZone')='UTC' AND current_setting('DateStyle')='ISO, MDY'
  AND current_setting('app.current_user_id',true)=CAST(CAST(p_owner AS uuid) AS text)
  AND (
WITH expected(tab,rule_name,cmd,grantees) AS (VALUES ('evaluation_attestations','evaluation_attestations_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_comparison_tasks','evaluation_comparison_tasks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_contacts','evaluation_contacts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_decisions','evaluation_decisions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_drafts','evaluation_drafts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_entries','evaluation_entries_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_holds','evaluation_holds_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_leases','evaluation_leases_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_packets','evaluation_packets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_marker_receipts','evaluation_panel_marker_receipts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_starts','evaluation_panel_starts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_plans','evaluation_plans_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_positions','evaluation_positions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_postings','evaluation_postings_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_prefixes','evaluation_prefixes_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_projections','evaluation_projections_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_results','evaluation_results_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_risk_checks','evaluation_risk_checks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_rosters','evaluation_rosters_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_plan','evaluation_source_plan_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_proposals','evaluation_source_proposals_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_windows','evaluation_source_windows_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_tickets','evaluation_tickets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_transfers','evaluation_transfers_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_read','SELECT','{gmi_auth_function_owner,gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_insert','INSERT','{gmi_schema_owner}'),
('model_queue','model_queue_functions','ALL','{gmi_auth_function_owner}'),
('source_turns','source_turns_functions','ALL','{gmi_auth_function_owner}'),
('model_queue','model_queue_operator','SELECT','{gmi_operator_runtime}'),
('source_turns','source_turns_operator','SELECT','{gmi_operator_runtime}'), ('model_queue','administration_incident_source','SELECT','{gmi_operator_function_owner}'),
('evaluation_panel_isolations','evaluation_panel_isolations_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_assessments','evaluation_assessment_read','SELECT','{gmi_auth_function_owner}')), 
principal AS (
    SELECT r.rolname, r.rolcanlogin, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
        r.rolreplication, r.rolbypassrls, current_setting('row_security') AS rls,
        pg_get_userbyid(n.nspowner) AS schema_owner,
        has_schema_privilege(n.oid,'USAGE') AS usage_ok,
        has_schema_privilege(n.oid,'CREATE') AS can_create,
        EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
            WHERE m.member=r.oid) AS member_of_other
    FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_namespace n
    WHERE r.rolname=current_user AND n.nspname='gmi'
), relations AS (
    SELECT c.relname AS tab, c.relkind, c.relpersistence,
        pg_get_userbyid(c.relowner) AS table_owner,
        c.relrowsecurity, c.relforcerowsecurity, row_security_active(c.oid) AS active,
        has_table_privilege(c.oid,'SELECT') AS can_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND NOT a.is_grantable
            AND a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                           WHERE rolname=current_user)) AS direct_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND a.grantee<>c.relowner
              AND (a.is_grantable OR NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_roles gr WHERE gr.oid=a.grantee
                  AND (gr.rolname=current_user OR (gr.rolname='gmi_operator_runtime'
                      AND c.relname IN ('model_queue','source_turns')))
              ))) AS unsafe_read,
        EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i
            WHERE i.inhparent=c.oid OR i.inhrelid=c.oid) AS inherited
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname IN (SELECT tab FROM expected)
), incident_columns AS (
    SELECT col.attname AS field, (
        a.privilege_type='SELECT' AND NOT a.is_grantable AND
        a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                   WHERE rolname='gmi_operator_function_owner')
    ) AS permitted
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_catalog.pg_attribute col ON col.attrelid=c.oid
    CROSS JOIN LATERAL pg_catalog.aclexplode(col.attacl) a
    WHERE n.nspname='gmi' AND c.relname='model_queue'
        AND col.attnum>0 AND NOT col.attisdropped
), policies AS (
    SELECT tablename AS tab, policyname AS rule_name, cmd,
        ARRAY(SELECT id FROM pg_catalog.unnest(roles) x(id)
              ORDER BY id::text COLLATE "C")::text AS grantees,
        permissive, qual, with_check
    FROM pg_catalog.pg_policies
    WHERE schemaname='gmi' AND tablename IN (SELECT tab FROM expected)
)
,
required_cols(tab,field) AS (VALUES ('evaluation_panel_isolations','singleton'),('evaluation_panel_isolations','owner_id'),('evaluation_panel_isolations','study'),('evaluation_panel_isolations','ticket'),('evaluation_panel_isolations','operation'),('evaluation_panel_isolations','contact'),('evaluation_panel_isolations','seal'),('evaluation_panel_isolations','head'),('evaluation_panel_isolations','account_day'),('evaluation_panel_isolations','withdrawn'),('evaluation_panel_isolations','decision_pin'),('evaluation_panel_assessments','singleton'),('evaluation_panel_assessments','owner_id'),('evaluation_panel_assessments','operation'),('evaluation_panel_assessments','account_day'),('evaluation_panel_assessments','units')),
allowed AS (
 SELECT r.tab, r.field
 FROM required_cols r JOIN pg_catalog.pg_namespace n ON n.nspname='gmi'
 JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname=r.tab
 JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attname=r.field
 WHERE a.attnum>0 AND NOT a.attisdropped
 AND has_column_privilege(c.oid,a.attnum,'SELECT')
 AND NOT has_any_column_privilege(c.oid,'INSERT,UPDATE')
 AND NOT EXISTS (SELECT FROM pg_catalog.pg_attribute u
    CROSS JOIN LATERAL pg_catalog.aclexplode(u.attacl) x
    WHERE u.attrelid=c.oid AND u.attnum>0 AND NOT u.attisdropped
      AND x.privilege_type='SELECT' AND x.grantee<>c.relowner
      AND (x.is_grantable OR x.grantee<>current_user::regrole::oid))
)
SELECT (
SELECT (
    (SELECT count(*) FROM principal WHERE rolname='gmi_auth_function_owner'
        AND schema_owner='gmi_schema_owner' AND rls='on' AND usage_ok
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls OR can_create OR member_of_other))=1
    AND (SELECT count(*) FROM relations)=31
    AND (SELECT count(*) FROM policies)=37
    AND (SELECT count(*) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM incident_columns
        WHERE NOT permitted OR permitted IS NULL OR field NOT IN (
            'owner_user_id','kind','operation_id','state','created_at','deadline','finished_at'
        )
    )
    AND (SELECT count(DISTINCT field) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE NOT EXISTS (
            SELECT 1 FROM relations c JOIN policies p ON p.tab=c.tab
            WHERE c.tab=e.tab AND c.relkind='r' AND c.relpersistence='p'
                AND c.table_owner='gmi_schema_owner' AND NOT c.inherited
                AND c.relrowsecurity AND c.relforcerowsecurity AND c.active
                AND c.can_read AND c.direct_read AND NOT c.unsafe_read
                AND p.rule_name=e.rule_name AND p.cmd=e.cmd AND p.grantees=e.grantees
                AND p.permissive='PERMISSIVE'
                AND ((p.cmd='INSERT' AND p.qual IS NULL)
                  OR (p.cmd IN ('ALL','SELECT') AND p.qual='true'))
                AND ((p.cmd='SELECT' AND p.with_check IS NULL)
                  OR (p.cmd IN ('ALL','INSERT') AND p.with_check='true'))
        )
    )
) AS fourth_visible
) IS TRUE
 AND (SELECT count(DISTINCT (tab,field)) FROM allowed)=16 AS fourth_visible
) IS TRUE AS ok
)
SELECT proof.* FROM permit
CROSS JOIN LATERAL (
 
WITH r5_enrollment AS MATERIALIZED (
 SELECT g.singleton,g.study,g.owner_id,g.ticket,g.seal,g.release,g.approval,
        g.protocol_hash,g.history_pin,g.old_study,g.old_task,g.projection_pin,
        g.ledger_pin,g.research_paid,g.deadline
 FROM gmi.evaluation_panel_r2 g
 WHERE g.singleton=5 AND g.owner_id=CAST(p_owner AS uuid) AND g.old_study=prior_study
   AND g.old_task=prior_task AND g.ledger_pin=z_ledger
   AND g.protocol_hash='a72701867aa4ff7416d289b5067bcc00295b38d6b2c3da0321f950233bcea061'
   AND g.research_paid+8769857170::bigint<=8907575490::bigint
), r5_successor AS MATERIALIZED (
 SELECT n.singleton,n.owner_id,n.old_study,n.old_task,n.ledger_pin,n.release,
        n.study,n.ticket,n.seal,n.history_pin,n.projection_pin
 FROM gmi.evaluation_panel_r2 n JOIN r5_enrollment g
   ON n.owner_id=g.owner_id AND n.old_study=g.old_study AND n.old_task=g.old_task
   AND n.ledger_pin=g.ledger_pin AND n.research_paid=g.research_paid
 WHERE n.singleton=6 AND n.protocol_hash='d16b2e57390531c49a70340281f142c1621e5de237ab3285913eca9635e133b2'
), r5_plans AS MATERIALIZED (
 SELECT p.study,p.owner_id,p.seal,p.trial_id,p.withdrawn
 FROM r5_enrollment g JOIN gmi.evaluation_plans p
   ON p.study=g.study AND p.owner_id=g.owner_id AND p.seal=g.seal
 JOIN gmi.evaluation_plans base ON base.study=g.old_study
   AND base.owner_id=p.owner_id AND base.trial_id=p.trial_id
 JOIN gmi.evaluation_decisions d ON d.study=g.study AND d.lane=-2
   AND d.decided=p.withdrawn
 WHERE p.withdrawn<=clock_timestamp() AND base.withdrawn IS NOT NULL
), r5_preview AS MATERIALIZED (
 SELECT pin.singleton,pin.owner_id,pin.old_seal,pin.ledger_pin,pin.release,pin.decision
 FROM r5_enrollment g JOIN r5_plans p ON p.study=g.study
 JOIN gmi.evaluation_panel_preview pin ON pin.singleton=2 AND pin.old_seal=g.seal
   AND pin.owner_id=g.owner_id AND pin.ledger_pin=g.ledger_pin AND p.withdrawn<=pin.born
   AND pin.history_pin<>g.history_pin AND pin.projection_pin<>g.projection_pin
 JOIN gmi.evaluation_plans origin ON origin.study=g.old_study
   AND origin.owner_id=g.owner_id AND origin.withdrawn<=pin.born
 JOIN gmi.evaluation_panel_preview first_pin ON first_pin.singleton=1
   AND first_pin.owner_id=g.owner_id AND first_pin.ledger_pin=g.ledger_pin
   AND first_pin.old_seal=z_four AND first_pin.release=g.release
   AND first_pin.study NOT IN (pin.study,pin.ticket)
   AND first_pin.ticket NOT IN (pin.study,pin.ticket) AND first_pin.seal<>pin.seal
   AND first_pin.history_pin<>pin.history_pin AND first_pin.projection_pin<>pin.projection_pin
   AND first_pin.decision<>pin.decision
 JOIN r5_successor n ON n.release=pin.release AND pin.study NOT IN (n.study,n.ticket)
   AND pin.ticket NOT IN (n.study,n.ticket) AND pin.seal<>n.seal
   AND pin.history_pin<>n.history_pin AND pin.projection_pin<>n.projection_pin
   AND first_pin.study NOT IN (n.study,n.ticket) AND first_pin.ticket NOT IN (n.study,n.ticket)
   AND first_pin.seal<>n.seal AND first_pin.history_pin<>n.history_pin
   AND first_pin.projection_pin<>n.projection_pin
), r5_tickets AS MATERIALIZED (
 SELECT t.ticket,t.study,t.lane,t.opens,t.stopped,a.binding,a.accepted,
        a.auth_until,r.samples[1] AS sample
 FROM r5_enrollment g JOIN r5_plans p ON p.study=g.study
 JOIN gmi.evaluation_rosters r ON r.study=g.study AND r.owner_id=g.owner_id
   AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn AND r.approval=g.approval
 JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket AND t.study=g.study
   AND t.lane=0 AND t.stopped=p.withdrawn AND t.opens>=r.opens
 JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket AND a.binding=t.binding
   AND a.history_pin=g.history_pin AND a.protocol_hash=g.protocol_hash
   AND a.auth_until=least(a.idle_deadline,t.deadline,g.deadline)
 JOIN gmi.evaluation_entries f ON f.ticket=t.ticket AND f.seq=1 AND f.kind='panel'
   AND f.head=a.checkpoint AND f.position=0 AND f.evidence=t.binding
   AND f.prior=t.binding AND f.recorded<=a.accepted
 JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
   AND admit.reason='admit' AND admit.operation IS NULL AND admit.exposure=r.review
 WHERE (SELECT count(*) FROM gmi.evaluation_entries j WHERE j.ticket=t.ticket)=7
   AND (SELECT count(*) FROM gmi.evaluation_positions v
        JOIN gmi.evaluation_tickets u ON v.ticket=u.ticket WHERE u.study=g.study)=4
), r5_positions AS MATERIALIZED (
 SELECT v.operation,v.ticket,v.position,v.slot,v.sample,v.pin,v.request
 FROM r5_tickets t JOIN gmi.evaluation_positions v
   ON v.ticket=t.ticket AND v.sample=t.sample AND v.position=4 AND v.slot=27
), r5_holds AS MATERIALIZED (
 SELECT h.operation,h.issued,h.dispatched,h.account_day,
        encode(sha256(convert_to(h.response_id,'UTF8')),'hex') AS response
 FROM r5_positions v JOIN r5_tickets t ON t.ticket=v.ticket
 JOIN gmi.evaluation_holds h ON h.operation=v.operation AND h.issued>=t.accepted
 WHERE h.response_id IS NOT NULL
), r5_results AS MATERIALIZED (
 SELECT x.operation,x.state,x.recorded,x.evidence,x.consumed,x.bill
 FROM r5_positions v JOIN r5_tickets t ON t.ticket=v.ticket
 JOIN gmi.evaluation_results x ON x.operation=v.operation AND x.recorded<t.auth_until
), r5_contacts AS MATERIALIZED (
 SELECT c.operation,c.ordinal,c.contact,c.worker,c.generation,c.head,
        c.issued,c.checked,c.received,c.status,c.fingerprint
 FROM r5_positions v JOIN gmi.evaluation_contacts c ON c.operation=v.operation
), r5_postings AS MATERIALIZED (
 SELECT b.operation,b.reason,b.account_day,b.held_change,b.spent_change,b.prior,b.balances
 FROM r5_positions v JOIN gmi.evaluation_postings b ON b.operation=v.operation
), r5_risk_checks AS MATERIALIZED (
 SELECT k.ticket,k.operation,k.reason,k.checked,k.policy_id,k.ordinary,k.day_receipt,
        k.effective,k.owner_limit,k.site_limit,k.exposure,k.balances
 FROM r5_positions v JOIN gmi.evaluation_risk_checks k ON k.operation=v.operation
), r5_terminal AS MATERIALIZED (
 SELECT t.ticket,7 AS seq,'response'::text AS kind,4 AS position,c.head AS prior,
        x.evidence,x.evidence AS checksum,
        encode(sha256(convert_to('paired-entry-v1/'||t.ticket::text||'/7/'||
            c.head||'/response/4/'||x.evidence||'/'||x.evidence||'/-/-','UTF8')),'hex') AS head
 FROM r5_positions v JOIN r5_tickets t ON t.ticket=v.ticket
 JOIN r5_results x ON x.operation=v.operation
 JOIN r5_contacts c ON c.operation=v.operation AND c.ordinal=0
 JOIN gmi.evaluation_entries skip ON skip.ticket=t.ticket AND skip.seq=4
   AND skip.position=3 AND skip.kind='skip'
 JOIN gmi.evaluation_entries b ON b.ticket=t.ticket AND b.seq=5 AND b.kind='request'
   AND b.position=4 AND b.prior=skip.head AND b.evidence=v.pin AND b.checksum=v.request
 JOIN gmi.evaluation_entries z ON z.ticket=t.ticket AND z.seq=6 AND z.kind='dispatch'
   AND z.position=4 AND z.prior=b.head AND z.evidence=v.pin AND z.head=c.head
   AND z.checksum=encode(sha256(uuid_send(v.operation)||decode(v.request,'hex')),'hex')
   AND z.worker=c.worker AND z.generation=c.generation AND z.recorded<=c.issued
)
SELECT g.singleton,g.owner_id AS owner,g.old_study,g.old_task,g.ledger_pin,g.study,
       g.ticket,g.seal,t.binding,t.sample,p.withdrawn,pin.decision,m.head AS tip
FROM r5_enrollment g JOIN r5_plans p ON p.study=g.study
JOIN r5_tickets t ON t.ticket=g.ticket JOIN r5_terminal m ON m.ticket=t.ticket
JOIN r5_preview pin ON pin.old_seal=g.seal
JOIN gmi.evaluation_entries e ON e.ticket=m.ticket AND e.seq=m.seq AND e.kind=m.kind
  AND e.position=m.position AND e.prior=m.prior AND e.head=m.head
  AND e.evidence=m.evidence AND e.checksum=m.checksum AND e.recorded<=t.stopped
  AND e.worker IS NULL AND e.generation IS NULL
WHERE (
WITH source AS MATERIALIZED (
 SELECT g.singleton,g.study,g.owner_id,g.ticket,g.seal,g.release,g.approval,
        g.protocol_hash,g.history_pin,g.old_study,g.old_task,g.projection_pin,
        g.ledger_pin,g.research_paid,g.deadline,p.trial_id AS trial,p.withdrawn,
        v.operation,v.pin,v.request,h.response,e.head,x.consumed,x.evidence
 FROM r5_enrollment g
 JOIN r5_plans p ON p.study=g.study AND p.owner_id=g.owner_id AND p.seal=g.seal
 JOIN r5_tickets t ON t.ticket=g.ticket AND t.study=g.study AND t.stopped=p.withdrawn
 JOIN r5_positions v ON v.ticket=t.ticket AND v.position=4 AND v.slot=27
 JOIN r5_holds h ON h.operation=v.operation
 JOIN r5_results x ON x.operation=v.operation AND x.state='invalid'
    AND x.consumed=12513425 AND jsonb_typeof(x.bill)='object'
 JOIN r5_contacts c ON c.operation=v.operation AND c.ordinal=0 AND c.status='completed'
 JOIN r5_terminal e ON e.ticket=t.ticket AND e.seq=7 AND e.kind='response'
    AND e.position=4 AND e.prior=c.head AND e.evidence=x.evidence AND e.checksum=x.evidence
 WHERE g.singleton=5 AND g.protocol_hash='a72701867aa4ff7416d289b5067bcc00295b38d6b2c3da0321f950233bcea061'
    AND h.response ~ '^[a-f0-9]{64}$' AND v.pin IS NOT NULL AND v.request IS NOT NULL
    AND e.head IS NOT NULL AND x.evidence IS NOT NULL
    AND g.approval IS NOT NULL AND g.history_pin IS NOT NULL
    AND g.research_paid>0 AND g.release IS NOT NULL AND g.deadline IS NOT NULL
    AND g.projection_pin IS NOT NULL AND v.sample IS NOT NULL
    AND EXISTS (SELECT FROM r5_postings d WHERE d.operation=v.operation
         AND d.reason='reserve' AND d.held_change=255076000)
), addresses AS (SELECT operation FROM source),
books AS MATERIALIZED (
    SELECT v.operation,x.state,x.consumed,
        jsonb_build_array(v.operation,v.ticket,v.slot,v.sample,v.pin,v.request,
            h.issued,h.dispatched,h.account_day,
            h.response,
            x.state,x.recorded,x.evidence,x.consumed,x.bill,
            posts.items,contacts.items,checks.items) AS item
    FROM addresses a JOIN r5_positions v USING(operation)
    JOIN r5_tickets t USING(ticket)
    JOIN r5_plans p ON p.study=t.study
    JOIN r5_results x USING(operation)
    LEFT JOIN r5_holds h USING(operation)
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(b) ORDER BY b.reason) AS items,
            max(b.held_change) AS reserved,
            count(*) AS n, sum(b.held_change) AS held,sum(b.spent_change) AS spent,
            count(*) FILTER(WHERE b.reason IN ('reserve','settle')
                AND b.account_day=h.account_day
                AND ((b.reason='reserve' AND b.spent_change=0
                    AND b.held_change>=x.consumed)
                OR (b.reason='settle' AND b.spent_change=x.consumed
                    AND b.held_change<0))) AS accounted
        FROM r5_postings b WHERE b.operation=v.operation
    ) posts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(c)-'transition_xid' ORDER BY c.ordinal) AS items,
            count(*) AS n,max(c.ordinal) AS last,
            count(*) FILTER(WHERE c.status='completed') AS complete,
            bool_and((c.received BETWEEN c.checked AND x.recorded
                AND c.checked>=c.issued AND c.fingerprint IS NOT NULL) IS TRUE) AS done
        FROM r5_contacts c WHERE c.operation=v.operation
    ) contacts
    CROSS JOIN LATERAL (
        SELECT jsonb_agg(to_jsonb(k) ORDER BY k.reason) AS items,
            count(*) AS n,
            count(DISTINCT k.reason) FILTER (WHERE k.reason IN (
                'reserve','dispatch','confirm') AND k.ticket=v.ticket
                AND k.checked BETWEEN h.issued AND x.recorded
                AND k.exposure=posts.reserved) AS checked
        FROM r5_risk_checks k WHERE k.operation=v.operation
    ) checks
    WHERE p.owner_id=(SELECT owner_id FROM source) AND p.trial_id=(SELECT trial FROM source)
        AND t.lane=0 AND v.position=4 AND v.slot=27
        AND contacts.n=1 AND x.state='invalid'
        AND x.recorded BETWEEN t.opens AND t.stopped
        AND ((x.state='skipped' AND v.request IS NULL AND h.operation IS NULL
              AND posts.n=0 AND contacts.n=0 AND checks.n=0)
          OR (x.state IN ('answered','invalid') AND v.request IS NOT NULL
              AND h.dispatched BETWEEN h.issued AND x.recorded
              AND h.response IS NOT NULL AND x.consumed>0
              AND posts.n=2 AND posts.accounted=2 AND posts.held=0
              AND posts.spent=x.consumed AND checks.n=3 AND checks.checked=3
              AND contacts.done AND contacts.complete=1 AND contacts.n=contacts.last+1
              AND contacts.items->-1->>'status'='completed'))
)
SELECT (SELECT count(*) FROM source)=1 AND (SELECT count(*) FROM books)=1
 AND (SELECT count(*) FROM r5_preview WHERE singleton=2)=1
 AND (SELECT count(*) FROM r5_successor WHERE singleton=6)=1
 AND EXISTS (
   SELECT FROM source s JOIN books b USING(operation)
   JOIN r5_preview pin ON pin.singleton=2 AND pin.old_seal=s.seal
       AND pin.owner_id=s.owner_id AND pin.ledger_pin=s.ledger_pin
   JOIN r5_successor n ON n.singleton=6 AND n.owner_id=s.owner_id
       AND n.old_study=s.old_study AND n.old_task=s.old_task
       AND n.ledger_pin=s.ledger_pin AND n.release=pin.release
   WHERE pin.decision=encode(sha256(convert_to(
         jsonb_build_array('excluded-v6',to_jsonb(s),b.item)::text,'UTF8')),'hex')
 )
) IS TRUE

 LIMIT CASE WHEN permit.ok IS TRUE THEN 2 ELSE 0 END
) proof
 LOOP
    z_count:=z_count+1;
    IF z_count>1 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_fifth'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>1 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH gate AS MATERIALIZED (
 SELECT @ZERO_TARGET@ AND current_user='gmi_auth_function_owner'
    AND current_setting('transaction_read_only')='on'
    AND current_setting('transaction_isolation')='repeatable read'
    AND current_setting('app.current_user_id',true)=CAST(CAST(p_owner AS uuid) AS text)
    AND (
WITH expected(tab,rule_name,cmd,grantees) AS (VALUES ('evaluation_attestations','evaluation_attestations_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_comparison_tasks','evaluation_comparison_tasks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_contacts','evaluation_contacts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_decisions','evaluation_decisions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_drafts','evaluation_drafts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_entries','evaluation_entries_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_holds','evaluation_holds_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_leases','evaluation_leases_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_packets','evaluation_packets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_marker_receipts','evaluation_panel_marker_receipts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_panel_starts','evaluation_panel_starts_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_plans','evaluation_plans_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_positions','evaluation_positions_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_postings','evaluation_postings_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_prefixes','evaluation_prefixes_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_projections','evaluation_projections_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_results','evaluation_results_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_risk_checks','evaluation_risk_checks_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_rosters','evaluation_rosters_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_plan','evaluation_source_plan_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_proposals','evaluation_source_proposals_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_source_windows','evaluation_source_windows_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_tickets','evaluation_tickets_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_transfers','evaluation_transfers_internal','ALL','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_mandates','evaluation_mandates_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_r2','evaluation_panel_r2_enroll','INSERT','{gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_read','SELECT','{gmi_auth_function_owner,gmi_schema_owner}'),
('evaluation_panel_preview','evaluation_panel_preview_insert','INSERT','{gmi_schema_owner}'),
('model_queue','model_queue_functions','ALL','{gmi_auth_function_owner}'),
('source_turns','source_turns_functions','ALL','{gmi_auth_function_owner}'),
('model_queue','model_queue_operator','SELECT','{gmi_operator_runtime}'),
('source_turns','source_turns_operator','SELECT','{gmi_operator_runtime}'), ('model_queue','administration_incident_source','SELECT','{gmi_operator_function_owner}'),
('evaluation_panel_isolations','evaluation_panel_isolations_read','SELECT','{gmi_auth_function_owner}'),
('evaluation_panel_assessments','evaluation_assessment_read','SELECT','{gmi_auth_function_owner}')), 
principal AS (
    SELECT r.rolname, r.rolcanlogin, r.rolsuper, r.rolcreatedb, r.rolcreaterole,
        r.rolreplication, r.rolbypassrls, current_setting('row_security') AS rls,
        pg_get_userbyid(n.nspowner) AS schema_owner,
        has_schema_privilege(n.oid,'USAGE') AS usage_ok,
        has_schema_privilege(n.oid,'CREATE') AS can_create,
        EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
            WHERE m.member=r.oid) AS member_of_other
    FROM pg_catalog.pg_roles r CROSS JOIN pg_catalog.pg_namespace n
    WHERE r.rolname=current_user AND n.nspname='gmi'
), relations AS (
    SELECT c.relname AS tab, c.relkind, c.relpersistence,
        pg_get_userbyid(c.relowner) AS table_owner,
        c.relrowsecurity, c.relforcerowsecurity, row_security_active(c.oid) AS active,
        has_table_privilege(c.oid,'SELECT') AS can_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND NOT a.is_grantable
            AND a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                           WHERE rolname=current_user)) AS direct_read,
        EXISTS (SELECT 1 FROM pg_catalog.aclexplode(c.relacl) a
            WHERE a.privilege_type='SELECT' AND a.grantee<>c.relowner
              AND (a.is_grantable OR NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_roles gr WHERE gr.oid=a.grantee
                  AND (gr.rolname=current_user OR (gr.rolname='gmi_operator_runtime'
                      AND c.relname IN ('model_queue','source_turns')))
              ))) AS unsafe_read,
        EXISTS (SELECT 1 FROM pg_catalog.pg_inherits i
            WHERE i.inhparent=c.oid OR i.inhrelid=c.oid) AS inherited
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND c.relname IN (SELECT tab FROM expected)
), incident_columns AS (
    SELECT col.attname AS field, (
        a.privilege_type='SELECT' AND NOT a.is_grantable AND
        a.grantee=(SELECT oid FROM pg_catalog.pg_roles
                   WHERE rolname='gmi_operator_function_owner')
    ) AS permitted
    FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    JOIN pg_catalog.pg_attribute col ON col.attrelid=c.oid
    CROSS JOIN LATERAL pg_catalog.aclexplode(col.attacl) a
    WHERE n.nspname='gmi' AND c.relname='model_queue'
        AND col.attnum>0 AND NOT col.attisdropped
), policies AS (
    SELECT tablename AS tab, policyname AS rule_name, cmd,
        ARRAY(SELECT id FROM pg_catalog.unnest(roles) x(id)
              ORDER BY id::text COLLATE "C")::text AS grantees,
        permissive, qual, with_check
    FROM pg_catalog.pg_policies
    WHERE schemaname='gmi' AND tablename IN (SELECT tab FROM expected)
)
,
required_cols(tab,field) AS (VALUES ('evaluation_panel_isolations','singleton'),('evaluation_panel_isolations','owner_id'),('evaluation_panel_isolations','study'),('evaluation_panel_isolations','ticket'),('evaluation_panel_isolations','operation'),('evaluation_panel_isolations','contact'),('evaluation_panel_isolations','seal'),('evaluation_panel_isolations','head'),('evaluation_panel_isolations','account_day'),('evaluation_panel_isolations','withdrawn'),('evaluation_panel_isolations','decision_pin'),('evaluation_panel_assessments','singleton'),('evaluation_panel_assessments','owner_id'),('evaluation_panel_assessments','operation'),('evaluation_panel_assessments','account_day'),('evaluation_panel_assessments','units')),
allowed AS (
 SELECT r.tab, r.field
 FROM required_cols r JOIN pg_catalog.pg_namespace n ON n.nspname='gmi'
 JOIN pg_catalog.pg_class c ON c.relnamespace=n.oid AND c.relname=r.tab
 JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attname=r.field
 WHERE a.attnum>0 AND NOT a.attisdropped
 AND has_column_privilege(c.oid,a.attnum,'SELECT')
 AND NOT has_any_column_privilege(c.oid,'INSERT,UPDATE')
 AND NOT EXISTS (SELECT FROM pg_catalog.pg_attribute u
    CROSS JOIN LATERAL pg_catalog.aclexplode(u.attacl) x
    WHERE u.attrelid=c.oid AND u.attnum>0 AND NOT u.attisdropped
      AND x.privilege_type='SELECT' AND x.grantee<>c.relowner
      AND (x.is_grantable OR x.grantee<>current_user::regrole::oid))
)
SELECT (
SELECT (
    (SELECT count(*) FROM principal WHERE rolname='gmi_auth_function_owner'
        AND schema_owner='gmi_schema_owner' AND rls='on' AND usage_ok
        AND NOT (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole
            OR rolreplication OR rolbypassrls OR can_create OR member_of_other))=1
    AND (SELECT count(*) FROM relations)=31
    AND (SELECT count(*) FROM policies)=37
    AND (SELECT count(*) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM incident_columns
        WHERE NOT permitted OR permitted IS NULL OR field NOT IN (
            'owner_user_id','kind','operation_id','state','created_at','deadline','finished_at'
        )
    )
    AND (SELECT count(DISTINCT field) FROM incident_columns)=7
    AND NOT EXISTS (
        SELECT 1 FROM expected e
        WHERE NOT EXISTS (
            SELECT 1 FROM relations c JOIN policies p ON p.tab=c.tab
            WHERE c.tab=e.tab AND c.relkind='r' AND c.relpersistence='p'
                AND c.table_owner='gmi_schema_owner' AND NOT c.inherited
                AND c.relrowsecurity AND c.relforcerowsecurity AND c.active
                AND c.can_read AND c.direct_read AND NOT c.unsafe_read
                AND p.rule_name=e.rule_name AND p.cmd=e.cmd AND p.grantees=e.grantees
                AND p.permissive='PERMISSIVE'
                AND ((p.cmd='INSERT' AND p.qual IS NULL)
                  OR (p.cmd IN ('ALL','SELECT') AND p.qual='true'))
                AND ((p.cmd='SELECT' AND p.with_check IS NULL)
                  OR (p.cmd IN ('ALL','INSERT') AND p.with_check='true'))
        )
    )
) AS fourth_visible
) IS TRUE
 AND (SELECT count(DISTINCT (tab,field)) FROM allowed)=16 AS fourth_visible
) IS TRUE AS ok
)
SELECT proof.* FROM gate CROSS JOIN LATERAL (
 
SELECT retired.singleton,retired.owner_id AS owner,retired.old_study,retired.old_task,
       retired.ledger_pin,retired.study,retired.ticket,retired.seal,t.binding,
       roster.samples[1] AS sample,plan.withdrawn,pin.decision,NULL::text AS tip
FROM gmi.evaluation_panel_r2 retired
JOIN gmi.evaluation_plans plan ON plan.study=retired.study AND plan.seal=retired.seal
 AND plan.owner_id=retired.owner_id AND plan.withdrawn<=clock_timestamp()
JOIN gmi.evaluation_rosters roster ON roster.study=retired.study AND roster.owner_id=retired.owner_id
 AND roster.approval=retired.approval AND roster.trial_id=plan.trial_id
 AND roster.stopped=plan.withdrawn AND roster.deadline=retired.deadline
 AND roster.deadline<=roster.opens+interval '3 hours'
JOIN gmi.evaluation_decisions stop ON stop.study=retired.study
 AND stop.lane=-2 AND stop.decided=plan.withdrawn
JOIN gmi.evaluation_panel_marker_receipts mr ON mr.study=retired.study
JOIN gmi.evaluation_decisions permit ON permit.study=retired.study
 AND permit.lane=0 AND permit.decided>=mr.installed
JOIN gmi.evaluation_tickets t ON t.ticket=retired.ticket AND t.study=retired.study
 AND t.lane=0 AND t.stopped=plan.withdrawn AND t.opens>=permit.decided
 AND t.opens<=t.stopped AND t.deadline<=retired.deadline
JOIN gmi.evaluation_leases lease ON lease.ticket=t.ticket AND lease.fence=1
 AND lease.until_at>t.opens AND lease.until_at<plan.withdrawn
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
 AND q.owner_user_id=retired.owner_id AND q.deadline=t.deadline
 AND q.state='cancelled' AND q.finished_at=plan.withdrawn
JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
 AND admit.reason='admit' AND admit.operation IS NULL AND admit.exposure=roster.review
 AND admit.checked BETWEEN t.opens AND t.stopped AND admit.checked<t.deadline
JOIN gmi.evaluation_panel_r2 former ON former.singleton=6
 AND former.owner_id=retired.owner_id AND former.protocol_hash='d16b2e57390531c49a70340281f142c1621e5de237ab3285913eca9635e133b2'
 AND former.old_study=retired.old_study AND former.old_task=retired.old_task
 AND former.ledger_pin=retired.ledger_pin AND former.research_paid=retired.research_paid
JOIN gmi.evaluation_panel_isolations i ON i.singleton=2 AND i.owner_id=former.owner_id
 AND i.study=former.study AND i.ticket=former.ticket AND i.seal=former.seal
JOIN gmi.evaluation_panel_preview original ON original.singleton=3
 AND original.owner_id=retired.owner_id AND original.old_seal=former.seal
 AND original.release=retired.release AND original.ledger_pin=retired.ledger_pin
 AND original.born BETWEEN i.withdrawn AND roster.opens AND original.decision=i.decision_pin
JOIN gmi.evaluation_panel_r2 successor ON successor.singleton=8
 AND successor.owner_id=retired.owner_id AND successor.protocol_hash='d16b2e57390531c49a70340281f142c1621e5de237ab3285913eca9635e133b2'
 AND successor.old_study=retired.old_study AND successor.old_task=retired.old_task
 AND successor.ledger_pin=retired.ledger_pin AND successor.research_paid=retired.research_paid
JOIN gmi.evaluation_panel_preview pin ON pin.singleton=4 AND pin.owner_id=retired.owner_id
 AND pin.old_seal=retired.seal AND pin.release=successor.release
 AND pin.ledger_pin=retired.ledger_pin AND pin.born>=plan.withdrawn
 AND pin.decision=encode(sha256(convert_to(
          'gml-panel-unstarted-v1:'||retired.seal||':'||t.binding||':'||
          original.decision,'UTF8')),'hex')
WHERE retired.singleton=7 AND retired.protocol_hash='d16b2e57390531c49a70340281f142c1621e5de237ab3285913eca9635e133b2'
 AND retired.owner_id=CAST(p_owner AS uuid) AND retired.old_study=prior_study
 AND retired.old_task=prior_task AND retired.ledger_pin=z_ledger
 AND NOT EXISTS (SELECT FROM gmi.evaluation_panel_starts WHERE ticket=t.ticket)
 AND NOT EXISTS (SELECT FROM gmi.evaluation_entries WHERE ticket=t.ticket)
 AND NOT EXISTS (SELECT FROM gmi.evaluation_positions pos
                 JOIN gmi.evaluation_tickets peer ON peer.ticket=pos.ticket
                 WHERE peer.study=retired.study)
 AND (SELECT count(*) FROM gmi.evaluation_risk_checks WHERE ticket=t.ticket)=1

 LIMIT CASE WHEN gate.ok IS TRUE THEN 2 ELSE 0 END
) proof
 LOOP
    z_count:=z_count+1;
    IF z_count>1 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_seventh'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>1 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH origin AS MATERIALIZED (
 SELECT g.singleton,g.owner_id AS owner,g.old_study,g.old_task,g.ledger_pin,
        g.study,g.ticket,g.seal,t.binding,r.samples[1] AS first_sample,
        p.withdrawn,pv.decision,g.protocol_hash,t.opens AS opened,l.fence AS lease_fence,
        a.checkpoint,pv.old_seal AS fourth_seal,a.accepted,a.auth_until
 FROM gmi.evaluation_panel_r2 g
 JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id
      AND p.seal=g.seal AND p.withdrawn<=clock_timestamp()
 JOIN gmi.evaluation_rosters r ON r.study=g.study AND r.owner_id=p.owner_id
      AND r.trial_id=p.trial_id AND r.approval=g.approval AND r.stopped=p.withdrawn
      AND cardinality(r.samples)=2 AND r.samples[1]<>r.samples[2] AND r.deadline=g.deadline
 JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket AND t.study=g.study
      AND t.lane=0 AND t.stopped=p.withdrawn AND t.opens>=r.opens AND t.deadline<=g.deadline
 JOIN gmi.evaluation_decisions d ON d.study=g.study AND d.lane=-2 AND d.decided=t.stopped
 JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket AND a.binding=t.binding
      AND a.protocol_hash=g.protocol_hash AND a.history_pin=g.history_pin
      AND a.auth_until=least(a.idle_deadline,t.deadline,g.deadline)
 JOIN gmi.evaluation_leases l ON l.ticket=t.ticket AND (l.fence>a.generation
      OR (l.fence=a.generation AND l.worker=a.worker))
 JOIN gmi.evaluation_entries start_entry ON start_entry.ticket=t.ticket
      AND start_entry.seq=1 AND start_entry.head=a.checkpoint
      AND start_entry.recorded BETWEEN t.opens AND a.accepted
      AND (start_entry.generation<a.generation OR
           (start_entry.generation=a.generation AND start_entry.worker=a.worker))
 JOIN gmi.evaluation_panel_r2 f ON f.singleton=4 AND f.seal=z_four AND f.owner_id=g.owner_id
      AND f.old_task=g.old_task AND f.old_study=g.old_study AND f.ledger_pin=g.ledger_pin
 JOIN gmi.evaluation_panel_preview pv ON pv.singleton=1 AND pv.old_seal=f.seal
      AND pv.owner_id=f.owner_id AND pv.ledger_pin=f.ledger_pin
 WHERE @ZERO_TARGET@
   AND current_user='gmi_auth_function_owner' AND session_user<>current_user
   AND current_setting('transaction_read_only')='on'
   AND current_setting('transaction_isolation')='repeatable read'
   AND current_setting('row_security')='on' AND current_setting('TimeZone')='UTC'
   AND pg_current_xact_id_if_assigned() IS NULL
   AND current_setting('app.current_user_id',true)=p_owner::text
   AND g.owner_id=p_owner AND g.old_study=prior_study AND g.old_task=prior_task AND g.ledger_pin=z_ledger
   AND g.singleton=3 AND a.accepted<=t.stopped
   AND (SELECT count(*) FROM gmi.evaluation_positions v
        JOIN gmi.evaluation_tickets k ON k.ticket=v.ticket WHERE k.study=g.study)=5
   AND (SELECT count(*) FROM gmi.evaluation_entries e WHERE e.ticket=g.ticket)=16
), calls AS MATERIALIZED (
 SELECT v.ticket,v.position,v.slot,v.sample,v.operation,v.pin,v.request,x.state,
        x.consumed,x.evidence,c.head AS sent,c.worker AS actor,c.generation AS epoch,
        (SELECT count(*) FROM gmi.evaluation_holds h WHERE h.operation=v.operation) AS holds,
        (SELECT count(*) FROM gmi.evaluation_contacts z WHERE z.operation=v.operation) AS contacts,
        (SELECT count(*) FROM gmi.evaluation_postings b WHERE b.operation=v.operation) AS postings,
        (SELECT count(*) FROM gmi.evaluation_risk_checks k WHERE k.operation=v.operation) AS risk_checks
 FROM origin s JOIN gmi.evaluation_positions v ON v.ticket=s.ticket
      AND v.sample=s.first_sample AND v.position BETWEEN 1 AND 5 AND v.slot=23+v.position
 JOIN gmi.evaluation_holds h ON h.operation=v.operation AND h.issued>=s.accepted
      AND h.dispatched IS NOT NULL
 JOIN gmi.evaluation_contacts c ON c.operation=v.operation AND c.ordinal=0 AND c.status='completed'
 JOIN gmi.evaluation_results x ON x.operation=v.operation AND x.recorded<s.auth_until
 WHERE NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks k
                  WHERE k.operation=v.operation AND k.ticket<>v.ticket)
)
SELECT s.singleton,s.owner,s.old_study,s.old_task,s.ledger_pin,s.study,s.ticket,s.seal,
       s.binding,s.first_sample,s.withdrawn,s.decision,s.protocol_hash,s.opened,
       s.lease_fence,s.checkpoint,s.fourth_seal,
       e.seq,e.kind,e.position AS event_position,e.prior,e.evidence AS event_evidence,
       e.checksum,e.head,e.worker,e.generation,
       v.position,v.slot,v.sample,v.operation,v.pin,v.request,v.state,v.consumed,
       v.evidence,v.holds,v.contacts,v.postings,v.risk_checks,v.sent,v.actor,v.epoch,
       pg_backend_pid() AS executor_pid,pg_current_snapshot()::text AS snapshot
FROM origin s JOIN gmi.evaluation_entries e ON e.ticket=s.ticket
LEFT JOIN calls v ON v.ticket=e.ticket AND v.position=e.position AND e.kind='dispatch'
WHERE e.recorded<=s.withdrawn
ORDER BY e.seq
 LOOP
    z_count:=z_count+1;
    IF z_count>16 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_third'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>16 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH scoped AS MATERIALIZED (
 SELECT g.singleton AS n,g.owner_id AS owner,g.old_study,g.old_task,g.ledger_pin,
        g.study,g.ticket,g.seal,t.binding,r.samples[1] AS sample,p.withdrawn,
        g.release,g.research_paid,g.protocol_hash,r.opens,t.opens AS opened,
        a.checkpoint,p.trial_id
 FROM gmi.evaluation_panel_r2 g
 JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id
  AND p.seal=g.seal AND p.withdrawn<=clock_timestamp()
 JOIN gmi.evaluation_plans base ON base.study=g.old_study AND base.owner_id=g.owner_id
  AND base.trial_id=p.trial_id AND base.withdrawn IS NOT NULL
 JOIN gmi.evaluation_tickets src ON src.ticket=g.old_task AND src.study=base.study
  AND src.lane=0 AND src.stopped=base.withdrawn
 JOIN gmi.evaluation_rosters r ON r.study=g.study AND r.owner_id=g.owner_id
  AND r.approval=g.approval AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn
  AND r.deadline=g.deadline AND r.opens<r.deadline AND cardinality(r.samples)=2
  AND r.samples[1]<>r.samples[2]
 JOIN gmi.evaluation_tickets t ON t.study=g.study AND t.ticket=g.ticket AND t.lane=0
  AND t.stopped=p.withdrawn AND t.opens>=r.opens AND t.opens<=t.stopped
 JOIN gmi.evaluation_decisions d ON d.study=g.study AND d.lane=-2 AND d.decided=p.withdrawn
 LEFT JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket
 WHERE @ZERO_TARGET@
  AND current_user='gmi_auth_function_owner' AND session_user<>current_user
  AND current_setting('transaction_read_only')='on'
  AND current_setting('transaction_isolation')='repeatable read'
  AND current_setting('TimeZone')='UTC' AND current_setting('row_security')='on'
  AND current_setting('app.current_user_id',true)=p_owner::text
  AND g.owner_id=p_owner AND g.old_study=prior_study AND g.old_task=prior_task AND g.ledger_pin=z_ledger
  AND g.singleton BETWEEN 3 AND 11
  AND CASE WHEN g.singleton IN (4,7) THEN a.ticket IS NULL
           ELSE a.binding=t.binding AND a.protocol_hash=g.protocol_hash
            AND a.history_pin=g.history_pin AND a.checkpoint IS NOT NULL
            AND a.auth_until=least(a.idle_deadline,t.deadline,g.deadline) END
), links(n,preview_no,old_n,next_n,isolation_no) AS (
 VALUES (3,1,4,5,NULL),(5,2,5,6,NULL),(6,3,6,7,2),(7,4,7,8,NULL),
        (8,5,8,9,3),(9,6,9,10,4),(10,7,10,11,5),(11,NULL,NULL,NULL,6)
), bound AS MATERIALIZED (
 SELECT b.n,b.owner,b.old_study,b.old_task,b.ledger_pin,b.study,b.ticket,b.seal,
        b.binding,b.sample,b.withdrawn,b.protocol_hash,b.opened,b.checkpoint,
        CASE WHEN k.isolation_no IS NULL THEN pv.decision ELSE i.decision_pin END AS decision,
        i.operation AS held_op,i.contact AS held_contact,i.head AS held_head
 FROM links k JOIN scoped b ON b.n=k.n
 JOIN scoped f ON f.n=4 AND f.seal=z_four AND f.trial_id=b.trial_id
  AND f.research_paid=b.research_paid
 LEFT JOIN scoped prev ON prev.n=k.old_n
 LEFT JOIN scoped succ ON succ.n=k.next_n
 LEFT JOIN gmi.evaluation_panel_preview pv ON pv.singleton=k.preview_no
 LEFT JOIN gmi.evaluation_panel_isolations i ON i.singleton=k.isolation_no
 WHERE (SELECT count(*) FROM scoped)=9
  AND (k.preview_no IS NULL OR (pv.owner_id=b.owner AND pv.ledger_pin=b.ledger_pin
       AND pv.old_seal=prev.seal AND pv.release=succ.release
       AND pv.born BETWEEN prev.withdrawn AND succ.opens
       AND pv.cutoff>pv.born AND pv.cutoff<=pv.born+interval '3 hours'))
  AND (k.isolation_no IS NULL OR (i.owner_id=b.owner AND i.study=b.study
       AND i.ticket=b.ticket AND i.withdrawn=b.withdrawn AND i.seal=b.seal
       AND (k.preview_no IS NULL OR pv.decision=i.decision_pin)))
  AND (SELECT count(*) FROM gmi.evaluation_positions q WHERE q.ticket=b.ticket)
       =CASE b.n WHEN 3 THEN 5 WHEN 7 THEN 0 ELSE 4 END
)
SELECT b.n,b.owner,b.old_study,b.old_task,b.ledger_pin,b.study,b.ticket,b.seal,
       b.binding,b.sample,b.withdrawn,b.decision,b.protocol_hash,b.opened,b.checkpoint,
       v.position,v.operation,c.contact,c.head,x.evidence,b.held_contact,b.held_head,
       pg_backend_pid() AS executor_pid,pg_current_snapshot()::text AS snapshot,
       CASE WHEN b.n IN (5,6,8,9,10,11) THEN (
           SELECT jsonb_agg(jsonb_build_array(s.ticket,s.position,s.sample,s.operation,s.slot)
                            ORDER BY s.position,s.operation)
           FROM gmi.evaluation_positions s
           WHERE s.ticket=b.ticket AND s.position BETWEEN 1 AND 3
       ) ELSE '[]'::jsonb END AS inherited
FROM bound b
LEFT JOIN gmi.evaluation_positions v ON v.ticket=b.ticket AND (b.n=3 OR v.position=4)
LEFT JOIN gmi.evaluation_contacts c ON c.operation=v.operation
LEFT JOIN gmi.evaluation_results x ON x.operation=v.operation
WHERE (SELECT count(*) FROM bound)=8
 AND (b.n=7 OR (v.sample=b.sample AND v.slot=23+v.position AND c.ordinal=0
      AND (SELECT count(*) FROM gmi.evaluation_contacts z WHERE z.operation=v.operation)=1
      AND CASE WHEN b.n IN (3,5) THEN c.status='completed' AND x.evidence IS NOT NULL
               ELSE c.status IS NULL AND x.operation IS NULL AND v.operation=b.held_op
                AND c.contact=b.held_contact AND c.head=b.held_head END))
ORDER BY b.n,v.position
 LOOP
    z_count:=z_count+1;
    IF z_count>12 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_registered'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>12 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
SELECT g.singleton AS n,p.ticket,p.operation,p.position,p.sample,p.slot,
       c.ordinal,c.contact,c.worker,c.generation,c.head,c.status,
       x.state,x.consumed,x.evidence,h.account_day AS hold_day,
       (h.issued AT TIME ZONE 'UTC')::date AS issued_day,
       b.account_day AS reserve_day,b.held_change AS held,b.spent_change AS initial,
       (SELECT count(*) FROM gmi.evaluation_postings j WHERE j.operation=p.operation) AS posts,
       s.account_day AS settled_day,s.held_change AS decrease,s.spent_change AS spent,
       i.singleton AS isolation,i.account_day AS isolated_day,
       a.account_day AS assessed_day,a.units
FROM gmi.evaluation_panel_r2 g
JOIN gmi.evaluation_plans plan ON plan.study=g.study AND plan.owner_id=g.owner_id
 AND plan.seal=g.seal AND plan.withdrawn<=clock_timestamp()
JOIN gmi.evaluation_tickets t ON t.study=g.study AND t.ticket=g.ticket
 AND t.lane=0 AND t.stopped=plan.withdrawn
JOIN gmi.evaluation_positions p ON p.ticket=t.ticket
JOIN gmi.evaluation_contacts c ON c.operation=p.operation
JOIN gmi.evaluation_holds h ON h.operation=p.operation AND h.dispatched IS NOT NULL
JOIN gmi.evaluation_postings b ON b.operation=h.operation AND b.reason='reserve'
LEFT JOIN gmi.evaluation_postings s ON s.operation=h.operation AND s.reason='settle'
LEFT JOIN gmi.evaluation_results x ON x.operation=p.operation
LEFT JOIN gmi.evaluation_panel_isolations i ON i.operation=p.operation
LEFT JOIN gmi.evaluation_panel_assessments a ON a.operation=p.operation
WHERE current_user='gmi_auth_function_owner'
 AND current_setting('transaction_read_only')='on'
 AND current_setting('transaction_isolation')='repeatable read'
 AND current_setting('app.current_user_id',true)=p_owner::text
 AND g.owner_id=p_owner AND g.old_study=prior_study AND g.old_task=prior_task AND g.ledger_pin=z_ledger
 AND EXISTS (SELECT FROM gmi.evaluation_panel_r2 f WHERE f.singleton=4
             AND f.owner_id=p_owner AND f.old_study=prior_study AND f.old_task=prior_task
             AND f.ledger_pin=z_ledger AND f.seal=z_four)
 AND ((g.singleton=3 AND p.position BETWEEN 1 AND 5)
      OR (g.singleton IN (5,6,8,9,10,11) AND p.position=4))
 AND (i.operation IS NULL OR (i.ticket=t.ticket AND i.study=g.study AND i.owner_id=p_owner
      AND i.seal=g.seal AND i.withdrawn=plan.withdrawn
      AND i.contact=c.contact AND i.head=c.head))
 AND (a.operation IS NULL OR (a.singleton=i.singleton AND a.owner_id=p_owner))
ORDER BY g.singleton,p.position,c.ordinal
 LOOP
    z_count:=z_count+1;
    IF z_count>11 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_settled'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>11 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
SELECT g.singleton,g.owner_id AS owner,g.old_study,g.old_task,g.ledger_pin,
  g.study,g.ticket,g.seal,t.binding,r.samples[1] AS sample,p.withdrawn,
  CASE WHEN g.singleton IN (3,4,5,7) THEN pv.decision ELSE i.decision_pin END AS decision,
  g.protocol_hash,t.opens AS opened,l.fence AS lease_fence,a.checkpoint,
  coalesce((SELECT jsonb_agg(jsonb_build_object(
      'ticket',j.ticket,'seq',j.seq,'kind',j.kind,'position',j.position,
      'prior',j.prior,'evidence',j.evidence,'checksum',j.checksum,'head',j.head,
      'worker',j.worker,'generation',j.generation) ORDER BY j.seq)
    FROM gmi.evaluation_entries j WHERE j.ticket=t.ticket),'[]'::jsonb) AS entries,
  coalesce((SELECT jsonb_agg(jsonb_build_object(
      'position',q.position,'slot',q.slot,'sample',q.sample,'operation',q.operation,
      'pin',q.pin,'request',q.request,'state',x.state,'consumed',x.consumed,
      'evidence',x.evidence,
      'holds',(SELECT count(*) FROM gmi.evaluation_holds h WHERE h.operation=q.operation),
      'contacts',(SELECT count(*) FROM gmi.evaluation_contacts c WHERE c.operation=q.operation),
      'postings',(SELECT count(*) FROM gmi.evaluation_postings b WHERE b.operation=q.operation),
      'risk_checks',(SELECT count(*) FROM gmi.evaluation_risk_checks k WHERE k.operation=q.operation)
    ) ORDER BY q.position)
    FROM gmi.evaluation_positions q LEFT JOIN gmi.evaluation_results x USING(operation)
    WHERE q.ticket=t.ticket),'[]'::jsonb) AS positions
FROM gmi.evaluation_panel_r2 g
JOIN gmi.evaluation_plans p ON p.study=g.study AND p.owner_id=g.owner_id AND p.seal=g.seal
JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.owner_id=p.owner_id
  AND r.trial_id=p.trial_id AND r.approval=g.approval AND r.stopped=p.withdrawn
JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket AND t.lane=0 AND t.study=p.study
  AND t.stopped=p.withdrawn
LEFT JOIN gmi.evaluation_panel_preview pv
  ON pv.singleton=CASE g.singleton WHEN 3 THEN 1 WHEN 4 THEN 1 WHEN 5 THEN 2 WHEN 7 THEN 4 END
  AND pv.owner_id=p_owner AND pv.ledger_pin=z_ledger
LEFT JOIN gmi.evaluation_panel_isolations i ON i.ticket=g.ticket AND i.study=g.study
  AND i.owner_id=g.owner_id AND i.seal=g.seal AND i.withdrawn=p.withdrawn
LEFT JOIN gmi.evaluation_panel_starts a ON a.ticket=g.ticket
LEFT JOIN gmi.evaluation_leases l ON l.ticket=g.ticket
WHERE g.singleton BETWEEN 3 AND 11 AND g.owner_id=p_owner AND g.old_study=prior_study
  AND g.old_task=prior_task AND g.ledger_pin=z_ledger AND p.trial_id=p_trial
  AND (g.singleton NOT IN (3,4) OR pv.old_seal=z_four)
ORDER BY g.singleton
 LOOP
    z_count:=z_count+1;
    IF z_count>9 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_plans'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>9 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH eligible AS MATERIALIZED (
 SELECT v.* FROM gmi.evaluation_panel_r2 g JOIN gmi.evaluation_positions v USING(ticket)
 WHERE g.owner_id=p_owner AND g.old_study=prior_study AND g.old_task=prior_task
   AND g.ledger_pin=z_ledger AND ((g.singleton=3 AND v.position BETWEEN 1 AND 5)
     OR (g.singleton IN (5,6,8,9,10,11) AND v.position=4))
)
SELECT v.ticket,v.operation,v.position,v.sample,v.slot,c.ordinal,c.head,c.status,
       c.worker,c.generation,c.contact,i.account_day,x.state,x.consumed,x.evidence,
       i.singleton,i.decision_pin,i.seal,i.owner_id,i.withdrawn,i.study,a.units,
       pv.decision AS first_decision,pv.old_seal AS first_seal,
       pv.owner_id AS first_owner,pv.ledger_pin AS first_ledger,
       o.old_task AS first_task,o.old_study AS first_study,
       ARRAY[(SELECT count(*) FROM eligible),
             (SELECT count(*) FROM eligible JOIN gmi.evaluation_contacts USING(operation)),
             (SELECT count(*) FROM eligible JOIN gmi.evaluation_results USING(operation)),
             (SELECT count(*) FROM eligible JOIN gmi.evaluation_panel_isolations USING(operation)),
             (SELECT count(*) FROM eligible JOIN gmi.evaluation_panel_assessments USING(operation))]
         AS totals
FROM eligible v
JOIN gmi.evaluation_contacts c ON c.operation=v.operation
LEFT JOIN gmi.evaluation_results x ON x.operation=v.operation
LEFT JOIN gmi.evaluation_panel_isolations i ON i.operation=v.operation
   AND i.ticket=v.ticket AND i.contact=c.contact AND i.head=c.head
LEFT JOIN gmi.evaluation_panel_assessments a ON a.operation=i.operation
   AND a.singleton=i.singleton AND a.account_day=i.account_day AND a.owner_id=i.owner_id
JOIN gmi.evaluation_panel_preview pv ON pv.singleton=1 AND pv.old_seal=z_four
    AND pv.owner_id=p_owner AND pv.ledger_pin=z_ledger
JOIN gmi.evaluation_panel_r2 o ON o.singleton=4 AND o.seal=z_four AND o.owner_id=p_owner
    AND o.old_study=prior_study AND o.old_task=prior_task AND o.ledger_pin=z_ledger
ORDER BY v.ticket,v.position,c.ordinal
 LOOP
    z_count:=z_count+1;
    IF z_count>11 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_contacts'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>11 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;


DECLARE z_each_12617 record;
BEGIN
  z_count:=0;
  FOR z_each_12617 IN 
WITH split AS MATERIALIZED (
 SELECT page AS doc,page->'continuation' AS link
), slots AS MATERIALIZED (
 SELECT (s.ordinality)::int AS ord,s.op::uuid AS operation
 FROM split a, LATERAL jsonb_array_elements_text(
   (link->'operations') || jsonb_build_array(link#>>'{draft,operation}')
   || (link#>'{review,operations}') || jsonb_build_array(link#>>'{recovery,operation}')
   || (link#>'{recheck,operations}') || (link#>'{sealed,operations}')
   || (link#>'{lookup_retry,comparison,operations}')
   || jsonb_build_array(link#>>'{lookup_retry,third,operation}')
   || (doc#>'{frozen,operations}')) WITH ORDINALITY s(op,ordinality)
 UNION ALL
 SELECT 23+v.position,v.operation FROM gmi.evaluation_positions v
 WHERE v.ticket=p_second_ticket AND v.position=v.slot AND v.slot BETWEEN 8 AND 23
), source AS MATERIALIZED (
 SELECT page AS doc,page->'continuation' AS link,p_second_ticket AS second_ticket,
        r.samples[2] AS sample FROM gmi.evaluation_rosters r
 WHERE r.study=prior_study AND r.owner_id=p_owner
), physical AS MATERIALIZED (
    SELECT jsonb_array_elements_text(
        (link->'operations') || jsonb_build_array(link#>>'{draft,operation}')
        || (link#>'{review,operations}') || jsonb_build_array(link#>>'{review,failed}',
            link#>>'{recovery,operation}') || (link#>'{recheck,operations}')
        || jsonb_build_array(link#>>'{recheck,failed}') || (link#>'{sealed,operations}')
        || (link#>'{lookup_retry,comparison,operations}')
        || jsonb_build_array(link#>>'{lookup_retry,third,operation}')
        || (doc#>'{frozen,operations}') || jsonb_build_array(doc#>>'{frozen,failed}')
    )::uuid AS operation FROM source
    UNION ALL
    SELECT v.operation FROM source s
    JOIN gmi.evaluation_positions v ON v.ticket=s.second_ticket
        AND v.sample=s.sample AND v.position=v.slot AND v.slot BETWEEN 8 AND 23
), paid AS MATERIALIZED (
 SELECT p.operation FROM physical p JOIN gmi.evaluation_results x USING(operation)
 WHERE x.state IN ('answered','invalid') AND x.consumed>0
)
SELECT (SELECT jsonb_agg(operation ORDER BY ord) FROM slots) AS logical,
       (SELECT jsonb_agg(operation ORDER BY operation) FROM paid) AS paid
WHERE (SELECT count(*)=46 AND count(DISTINCT ord)=46 AND min(ord)=1 AND max(ord)=46
       AND count(DISTINCT operation)=46 FROM slots)
 AND (SELECT count(*)=45 AND count(DISTINCT operation)=45 FROM paid)
 AND (SELECT count(*) FROM slots JOIN paid USING(operation))=42
 AND NOT EXISTS (SELECT operation FROM slots EXCEPT SELECT operation FROM physical)
 LOOP
    z_count:=z_count+1;
    IF z_count>1 THEN RAISE EXCEPTION 'Repeated history' USING ERRCODE='Z3423'; END IF;
    
    RETURN QUERY SELECT 'meta_addresses'::text,0,z_count::integer,to_jsonb(z_each_12617),NULL::bytea;
  END LOOP;
  IF z_count<>1 OR clock_timestamp()>=z_end
     OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
  THEN RAISE EXCEPTION 'Incomplete history' USING ERRCODE='Z3423'; END IF;
END;

  -- No accessible raw rows until the whole PL/pgSQL SRF returns. Every
  -- exception drops the entire result set. Never log results or parameters.
  
    RETURN QUERY WITH source AS MATERIALIZED (
        SELECT page AS doc,page->'continuation' AS link,b.ticket AS second_ticket,
            r.samples[2] AS sample
        FROM gmi.evaluation_tickets b JOIN gmi.evaluation_rosters r USING(study)
        WHERE b.study=prior_study AND b.lane=2
    ), addresses AS MATERIALIZED (
        
    SELECT jsonb_array_elements_text(
        (link->'operations') || jsonb_build_array(link#>>'{draft,operation}')
        || (link#>'{review,operations}') || jsonb_build_array(link#>>'{review,failed}',
            link#>>'{recovery,operation}') || (link#>'{recheck,operations}')
        || jsonb_build_array(link#>>'{recheck,failed}') || (link#>'{sealed,operations}')
        || (link#>'{lookup_retry,comparison,operations}')
        || jsonb_build_array(link#>>'{lookup_retry,third,operation}')
        || (doc#>'{frozen,operations}') || jsonb_build_array(doc#>>'{frozen,failed}')
    )::uuid AS operation FROM source
    UNION ALL
    SELECT v.operation FROM source s
    JOIN gmi.evaluation_positions v ON v.ticket=s.second_ticket
        AND v.sample=s.sample AND v.position=v.slot AND v.slot BETWEEN 8 AND 23

        UNION ALL SELECT held
    )
    SELECT CASE WHEN w.lane=0 THEN 'panel' ELSE 'research' END,w.lane,v.position,
        jsonb_build_object('record',item.record,'ticket',to_jsonb(w)-'study',
            'trial',p.trial_id,'seal',p.seal,'budget',r.budget,'recorded',x.recorded,
            'checks',coalesce((
                SELECT jsonb_agg(to_jsonb(c) ORDER BY CASE c.reason WHEN 'admit' THEN 0
                    WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2 ELSE 3 END)
                FROM gmi.evaluation_risk_checks c WHERE c.ticket=w.ticket
                    AND (c.operation=v.operation OR (w.lane=0 AND c.reason='admit'))
            ),'[]'::jsonb))
        || CASE WHEN w.lane=0 THEN
            jsonb_build_object('withdrawn',p.withdrawn,'heads',heads,
                'unresolved',jsonb_build_array(held),'new_evidence',false)
           ELSE '{}'::jsonb END,NULL::bytea
    FROM addresses a JOIN gmi.evaluation_positions v USING(operation)
    JOIN gmi.evaluation_tickets w USING(ticket)
    JOIN gmi.evaluation_plans p USING(study)
    JOIN gmi.evaluation_rosters r USING(study)
    LEFT JOIN gmi.evaluation_results x USING(operation)
    CROSS JOIN LATERAL (
SELECT jsonb_build_object(
    'study',t.study,'owner',t.owner_id,'approval',t.approval,
    'sample',v.sample,'operation',v.operation,'slot',v.slot,'pin',v.pin,
    'request',v.request,'issued',h.issued,'dispatched',h.dispatched,
    'response',encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
    'state',x.state,'consumed',x.consumed,'evidence',x.evidence,'bill',x.bill,
    'postings',coalesce((SELECT jsonb_agg(to_jsonb(p)-'operation'
        ORDER BY CASE p.reason WHEN 'reserve' THEN 0 ELSE 1 END)
        FROM gmi.evaluation_postings p WHERE p.operation=v.operation),'[]'::jsonb)
) AS record
FROM gmi.evaluation_rosters t
JOIN gmi.evaluation_tickets w USING(study)
JOIN gmi.evaluation_positions v USING(ticket)
LEFT JOIN gmi.evaluation_holds h USING(operation)
LEFT JOIN gmi.evaluation_results x USING(operation)
WHERE v.operation=a.operation AND t.owner_id=p_owner
    AND (h.operation IS NOT NULL OR x.operation IS NOT NULL)
ORDER BY (w.lane=0),w.lane,v.position
) item
    WHERE p.owner_id=p_owner AND r.owner_id=p_owner
      AND ((w.lane IN (1,2) AND v.operation<>held)
           OR (w.lane=0 AND w.ticket=prior_task AND v.operation=held));
    GET DIAGNOSTICS z_count = ROW_COUNT;
    IF z_count<>50 THEN RAISE EXCEPTION 'Incomplete research statement'; END IF;
  IF clock_timestamp()>=z_end OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
      OR NOT EXISTS (SELECT FROM pg_locks l
            WHERE l.pid=p_live_pid AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
            AND l.classid=10997 AND l.objid=pg_backend_pid()::oid AND l.objsubid=2
            AND l.locktype='advisory' AND l.mode='ExclusiveLock' AND l.granted)
  THEN RAISE EXCEPTION 'Projection guard expired' USING ERRCODE='Z3424'; END IF;
  
DECLARE
    original_study uuid;
    origin text;
    approved text;
    p_bodies CONSTANT boolean := true;
    z_ticket uuid;
    z_seal text;
    z_pin text;
    z_head text;
    z_doc jsonb;
    z_budget jsonb;
    z_source jsonb;
    z_link jsonb;
    z_samples uuid[];
    z_ops jsonb;
    z_original_ops jsonb;
    z_end timestamptz;
    z_end_first timestamptz;
    z_closed timestamptz;
    z_open timestamptz;
    z_order_start timestamptz;
    z_order_end timestamptz;
BEGIN
    IF p_position IS DISTINCT FROM 0 OR current_user <> 'gmi_auth_function_owner'
       OR current_setting('transaction_read_only') <> 'on'
       OR current_setting('transaction_isolation') <> 'repeatable read'
       OR current_setting('row_security') <> 'on' OR current_setting('TimeZone') <> 'UTC'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
       OR current_setting('app.current_user_id',true) IS DISTINCT FROM p_owner::text
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
       OR (SELECT count(DISTINCT x) FROM unnest(ARRAY[p_owner,p_trial,p_first_study,
            p_second_study,p_first_ticket,p_pointer,p_second_ticket]) x
            WHERE x<>'00000000-0000-0000-0000-000000000000'::uuid)<>7
       OR (SELECT count(DISTINCT x) FROM unnest(ARRAY[p_first_seal,p_second_seal,
            p_first_head,p_pointer_binding,p_second_head,p_first_pin,p_second_pin]) x
            WHERE x ~ '^[0-9a-f]{64}$' AND x<>repeat('0',64))<>7
    THEN RAISE EXCEPTION 'Research scope unavailable' USING ERRCODE='Z5401'; END IF;

    -- Verify both closed plans and journals before projecting any research body.
    FOR lim IN 1..2 LOOP
        original_study:=CASE WHEN lim=1 THEN p_first_study ELSE p_second_study END;
        z_seal:=CASE WHEN lim=1 THEN p_first_seal ELSE p_second_seal END;
        z_ticket:=CASE WHEN lim=1 THEN p_first_ticket ELSE p_second_ticket END;
        z_pin:=CASE WHEN lim=1 THEN p_first_pin ELSE p_second_pin END;
        z_head:=CASE WHEN lim=1 THEN p_first_head ELSE p_second_head END;

        SELECT convert_from(k.packet,'UTF8')::jsonb,r.samples,p.withdrawn,
               r.opens,r.deadline,t.opens,t.stopped,r.approval,r.budget
          INTO z_doc,z_samples,z_end,z_order_start,z_order_end,z_open,z_closed,approved,z_budget
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_mandates m USING(study)
        JOIN gmi.evaluation_decisions d ON d.study=p.study AND d.lane=-2
            AND d.decided=p.withdrawn
        JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.ticket=z_ticket
            AND t.lane=lim AND t.opens>=r.opens AND t.deadline<=r.deadline
            AND t.stopped>=t.opens AND t.stopped<t.deadline AND t.stopped<=p.withdrawn
        JOIN gmi.evaluation_attestations a ON a.ticket=t.ticket
            AND a.pin=z_pin AND encode(sha256(a.document),'hex')=z_pin
        JOIN gmi.evaluation_entries i ON i.ticket=t.ticket AND i.kind='inventory'
            AND i.position=3 AND i.prior=a.prior AND i.evidence=a.proof
            AND i.checksum=a.checksum AND i.recorded>=a.approved
        JOIN gmi.evaluation_entries f ON f.ticket=t.ticket AND f.kind='pair'
            AND f.position=23 AND f.head=z_head AND f.recorded BETWEEN i.recorded AND t.stopped
        WHERE p.study=original_study AND p.owner_id=p_owner AND p.trial_id=p_trial
          AND p.seal=z_seal AND p.withdrawn=r.stopped AND p.withdrawn<=clock_timestamp()
          AND r.owner_id=p_owner AND r.trial_id=p_trial AND r.deadline=p.deadline
          AND r.day_receipt IS NOT DISTINCT FROM p.day_receipt AND cardinality(r.samples)=2
          AND r.samples[1]<>r.samples[2] AND encode(sha256(k.packet),'hex')=z_seal
          AND m.owner_id=p_owner AND m.trial_id=p_trial AND m.scope=p.scope
          AND m.deadline=p.deadline AND m.seal=z_seal AND m.budget=r.budget
          AND r.budget->>'scope'=p.scope AND r.budget->>'approval'=r.approval
          AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e
              WHERE e.ticket=t.ticket AND e.seq>f.seq);
        IF NOT FOUND OR (z_doc->>'version'='paired-continuation-v1'
            AND z_doc->>'trial'=p_trial::text AND z_doc#>>'{order,owner}'=p_owner::text
            AND z_doc#>>'{order,rules,study}'=original_study::text
            AND z_doc#>>'{order,approval}'=approved
            AND (z_doc#>>'{order,opens}')::timestamptz=z_order_start
            AND (z_doc#>>'{order,closes}')::timestamptz=z_order_end
            AND z_doc#>'{budget,samples}'=to_jsonb(z_samples)
            AND z_doc->'budget'=z_budget AND z_budget->>'owner'=p_owner::text
            AND z_budget->>'study'=original_study::text
            AND z_doc->>'scope'=z_doc#>>'{budget,scope}'
            AND z_doc#>>'{continuation,ticket}'=
                (CASE WHEN lim=1 THEN p_first_ticket ELSE p_pointer END)::text)
                IS DISTINCT FROM TRUE
        THEN RAISE EXCEPTION 'Unbound research plan' USING ERRCODE='Z5402'; END IF;

        IF EXISTS (
            SELECT FROM (
                SELECT e.seq,e.kind,e.position,e.prior,e.recorded,
                    row_number() OVER w AS n,lag(e.head,1,t.binding) OVER w AS prev,
                    lag(e.recorded,1,t.opens) OVER w AS stamp
                FROM gmi.evaluation_tickets t JOIN gmi.evaluation_entries e USING(ticket)
                WHERE t.study=original_study AND t.lane=lim AND t.ticket=z_ticket
                WINDOW w AS (ORDER BY e.seq)
            ) chain WHERE seq<>n OR prior<>prev OR recorded<stamp OR recorded>z_closed
                OR kind IN ('panel','review') OR position>23
                OR (seq=1 AND (kind<>'collection' OR position<>0))
        ) OR EXISTS (
            SELECT FROM gmi.evaluation_risk_checks c WHERE c.ticket=z_ticket
              AND c.operation IS NOT NULL AND NOT EXISTS (
                  SELECT FROM gmi.evaluation_positions v
                  WHERE v.ticket=z_ticket AND v.operation=c.operation)
        ) THEN RAISE EXCEPTION 'Broken research journal' USING ERRCODE='Z5403'; END IF;

        SELECT jsonb_agg(v.operation ORDER BY v.position) INTO z_ops
        FROM gmi.evaluation_positions v LEFT JOIN gmi.evaluation_results x USING(operation)
        WHERE v.ticket=z_ticket
        HAVING count(*)=CASE WHEN lim=1 THEN 5 ELSE 16 END
            AND count(x.operation)=count(*)
            AND count(*) FILTER (WHERE x.state='skipped')=lim-1
            AND bool_and(v.sample=z_samples[lim] AND v.position=v.slot
                AND v.slot BETWEEN (CASE WHEN lim=1 THEN 19 ELSE 8 END) AND 23
                AND x.state IN ('answered','skipped') AND x.recorded BETWEEN z_open AND z_closed);
        IF NOT FOUND THEN RAISE EXCEPTION 'Incomplete research positions'
            USING ERRCODE='Z5404'; END IF;

        IF lim=1 THEN
            z_source:=z_doc;
            z_original_ops:=z_ops;
            z_link:=jsonb_build_object('ticket',p_first_ticket,'seal',p_first_seal,
                'receipt',p_first_pin,'head',p_first_head);
            z_end_first:=z_end;
        ELSE
            IF (z_doc#>'{continuation,sealed}' @> z_link
                AND z_doc#>'{continuation,sealed,operations}'=z_original_ops
                AND (z_doc#>>'{continuation,sealed,withdrawn}')::timestamptz=z_end_first
                AND z_end_first<=z_order_start
                AND NOT ((z_source#>'{budget,samples}') ?| z_samples::text[])
                AND z_doc#>'{continuation,origin}'=z_source#>'{continuation,origin}'
                AND z_doc#>'{continuation,original_seal}'=z_source#>'{continuation,original_seal}'
                AND z_doc#>'{continuation,recheck}'=z_source#>'{continuation,recheck}'
                AND jsonb_typeof(z_doc->'frozen')='object'
                AND z_doc#>>'{continuation,sealed,usage}' ~ '^[0-9a-f]{64}$'
                AND p_pointer_binding=encode(sha256(convert_to('sealed-pair-v1:'||
                    p_second_seal||':'||p_first_head||':'||
                    (z_doc#>>'{continuation,sealed,usage}'),'UTF8')),'hex'))
                    IS DISTINCT FROM TRUE OR NOT EXISTS (
                SELECT FROM gmi.evaluation_tickets t JOIN gmi.evaluation_drafts d USING(ticket)
                WHERE t.study=p_second_study AND t.lane=1 AND t.ticket=p_pointer
                  AND t.binding=p_pointer_binding AND t.opens=z_order_start
                  AND t.deadline=least(z_order_end,t.opens+
                     (z_doc#>>'{order,rules,max_seconds}')::integer * interval '1 second')
                  AND t.stopped BETWEEN t.opens AND z_open AND t.stopped<t.deadline
                  AND d.frozen_retry AND d.approved=t.stopped AND d.expires=z_order_end
                  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=t.ticket)
                  AND NOT EXISTS (SELECT FROM gmi.evaluation_positions v WHERE v.ticket=t.ticket)
                  AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks c WHERE c.ticket=t.ticket)
                  AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations a WHERE a.ticket=t.ticket)
            ) THEN RAISE EXCEPTION 'Unbound research pointer' USING ERRCODE='Z5405'; END IF;
        END IF;
    END LOOP;

    FOR lim IN 1..2 LOOP
        original_study:=CASE WHEN lim=1 THEN p_first_study ELSE p_second_study END;
        z_ticket:=CASE WHEN lim=1 THEN p_first_ticket ELSE p_second_ticket END;
        origin:=CASE WHEN lim=1 THEN 'first_' ELSE 'second_' END;
        approved:=(CASE WHEN lim=1 THEN z_source ELSE z_doc END) #>> '{order,approval}';
        
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=original_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.withdrawn IS NOT NULL AND p.withdrawn=r.stopped
          AND encode(sha256(k.packet),'hex')=p.seal AND r.approval=approved
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
        WHERE t.stopped IS NOT NULL AND (
             (t.lane=lim AND t.ticket=z_ticket AND lim IN (1,2))
             OR (lim=2 AND t.lane=1 AND t.ticket=p_pointer
                 AND t.binding=p_pointer_binding))
    ), positions AS MATERIALIZED (
        SELECT t.lane,v.* FROM tickets t JOIN gmi.evaluation_positions v USING(ticket)
    ), statement_rows AS MATERIALIZED (
SELECT jsonb_build_object(
    'study',t.study,'owner',t.owner_id,'approval',t.approval,
    'sample',v.sample,'operation',v.operation,'slot',v.slot,'pin',v.pin,
    'request',v.request,'issued',h.issued,'dispatched',h.dispatched,
    'response',encode(sha256(convert_to(h.response_id,'UTF8')),'hex'),
    'state',x.state,'consumed',x.consumed,'evidence',x.evidence,'bill',x.bill,
    'postings',coalesce((SELECT jsonb_agg(to_jsonb(p)-'operation'
        ORDER BY CASE p.reason WHEN 'reserve' THEN 0 ELSE 1 END)
        FROM gmi.evaluation_postings p WHERE p.operation=v.operation),'[]'::jsonb)
) AS record
FROM gmi.evaluation_rosters t
JOIN tickets w USING(study)
JOIN gmi.evaluation_positions v USING(ticket)
LEFT JOIN gmi.evaluation_holds h USING(operation)
LEFT JOIN gmi.evaluation_results x USING(operation)
WHERE t.study=original_study AND t.owner_id=p_owner AND t.approval=approved
    AND (h.operation IS NOT NULL OR x.operation IS NOT NULL)
ORDER BY (w.lane=0),w.lane,v.position

    ), rows AS (
        SELECT 'packet'::text AS section,-1 AS lane,0 AS idx,
            jsonb_build_object('scope',scope,'seal',seal,'day',day_receipt,
              'tickets',(SELECT count(*) FROM tickets),
              'positions',(SELECT count(*) FROM positions),
              'contacts',(SELECT count(*) FROM gmi.evaluation_contacts
                  JOIN positions USING(operation))) AS info,packet AS body
            FROM roster
        UNION ALL
        SELECT 'ticket',t.lane,0,jsonb_build_object('ticket',to_jsonb(t)-'study',
            'head',coalesce((SELECT e.head FROM gmi.evaluation_entries e
               WHERE e.ticket=t.ticket ORDER BY e.seq DESC LIMIT 1),t.binding),
            'entries',(SELECT count(*) FROM gmi.evaluation_entries e
               WHERE e.ticket=t.ticket)),NULL FROM tickets t
        UNION ALL
        SELECT 'entry',t.lane,e.seq,jsonb_build_object(
            'ticket',e.ticket,'seq',e.seq,'kind',e.kind,'position',e.position,
            'prior',e.prior,'evidence',e.evidence,'checksum',e.checksum,'head',e.head,
            'recorded',e.recorded,'worker',e.worker,'generation',e.generation),
            e.content FROM tickets t JOIN gmi.evaluation_entries e USING(ticket)
            WHERE t.ticket=z_ticket AND t.lane=lim AND e.kind NOT IN ('panel','review')
        UNION ALL
        SELECT 'record',p.lane,p.position,s.record,NULL FROM statement_rows s
            JOIN positions p ON p.operation=(s.record->>'operation')::uuid
        UNION ALL
        SELECT 'check',t.lane,coalesce(v.position*3,0)+CASE c.reason
            WHEN 'admit' THEN 0 WHEN 'reserve' THEN 1 WHEN 'dispatch' THEN 2 ELSE 3 END,
            to_jsonb(c),NULL FROM gmi.evaluation_risk_checks c
            JOIN tickets t USING(ticket) LEFT JOIN positions v USING(operation)
        UNION ALL
        SELECT 'contact',v.lane,v.position*31+c.ordinal,
            to_jsonb(c)-'transition_xid',NULL FROM gmi.evaluation_contacts c
            JOIN positions v USING(operation)
    ) SELECT 
        origin||s.section,s.lane,s.idx,s.info,
        CASE WHEN p_bodies IS TRUE THEN s.body ELSE sha256(s.body) END FROM rows s
        ORDER BY s.lane=0,s.lane,s.section,s.idx;
    IF NOT FOUND THEN RAISE EXCEPTION 'No closed research'; END IF;
    END LOOP;
END;

  IF NOT EXISTS (SELECT FROM pg_locks l
            WHERE l.pid=p_live_pid AND l.database=(SELECT oid FROM pg_database WHERE datname=current_database())
            AND l.classid=10997 AND l.objid=pg_backend_pid()::oid AND l.objsubid=2
            AND l.locktype='advisory' AND l.mode='ExclusiveLock' AND l.granted)
  THEN RAISE EXCEPTION 'Projection guard gone' USING ERRCODE='Z3424'; END IF;

  IF clock_timestamp()>=z_end OR pg_current_snapshot()::text IS DISTINCT FROM z_cut
     OR z_auth IS DISTINCT FROM gmi.review_zero_environment()
  THEN RAISE EXCEPTION 'Projection expired' USING ERRCODE='Z3424'; END IF;
  -- The trusted service must check live status again outside the frozen cut
  -- before accepting anything. Rollback or loss never gives a second read.
END;
$zero_project$;
REVOKE ALL ON FUNCTION gmi.review_zero_project(uuid,uuid,integer,text,text,text,text,integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.review_zero_project(uuid,uuid,integer,text,text,text,text,integer) TO gmi_authenticated_runtime;
SET LOCAL ROLE gmi_schema_owner;
REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
DO $verify$
BEGIN
    IF EXISTS(TABLE gmi.review_zero_steps)
       OR EXISTS(TABLE gmi.review_preparation) OR EXISTS(TABLE gmi.review_receipts)
       OR has_schema_privilege(current_user,'gmi','CREATE')
       OR (SELECT relowner='gmi_schema_owner'::regrole AND relrowsecurity AND relforcerowsecurity
           FROM pg_class WHERE oid='gmi.review_zero_steps'::regclass) IS DISTINCT FROM true
       OR NOT has_table_privilege(current_user,'gmi.review_zero_steps','SELECT')
       OR NOT has_table_privilege(current_user,'gmi.review_zero_steps','INSERT')
       OR EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid='gmi.review_zero_steps'::regclass
                  AND attacl IS NOT NULL)
       OR (SELECT count(*)=2 AND bool_and((
              permissive='PERMISSIVE' AND roles=ARRAY['gmi_auth_function_owner']::name[]
              AND ((policyname='review_zero_read' AND cmd='SELECT'
                     AND qual='true' AND with_check IS NULL)
                 OR (policyname='review_zero_append' AND cmd='INSERT'
                     AND qual IS NULL AND with_check='true'))) IS TRUE)
           FROM pg_policies WHERE schemaname='gmi' AND tablename='review_zero_steps') IS DISTINCT FROM true
       OR NOT row_security_active('gmi.review_zero_steps'::regclass)
       OR EXISTS (SELECT FROM (VALUES ('gmi_operator_runtime'::name),
                                      ('gmi_authenticated_runtime'::name)) AS roles(r)
                   WHERE has_schema_privilege(r,'gmi','CREATE')
                      OR has_any_column_privilege(r,'gmi.review_zero_steps','SELECT,INSERT,UPDATE,REFERENCES')
                      OR has_table_privilege(r,'gmi.review_zero_steps','DELETE,TRUNCATE,TRIGGER'))
       OR EXISTS (SELECT FROM pg_class c,
                      LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a
                   WHERE c.oid='gmi.review_zero_steps'::regclass AND a.grantee<>c.relowner
                     AND (a.grantee<>current_user::regrole OR a.privilege_type NOT IN ('INSERT','SELECT')
                          OR a.is_grantable))
       OR (SELECT count(*) FROM pg_proc WHERE pronamespace='gmi'::regnamespace
           AND left(proname,12)='review_zero_')<>10
       OR EXISTS (SELECT FROM pg_proc p
                  WHERE p.pronamespace='gmi'::regnamespace AND left(p.proname,12)='review_zero_' AND
                     (p.proowner<>current_user::regrole
                      OR p.prosecdef IS DISTINCT FROM (p.proname NOT IN
                          ('review_zero_environment','review_zero_reduce','review_zero_validate'))
                      OR has_function_privilege('gmi_operator_runtime',p.oid,'EXECUTE')
                          IS DISTINCT FROM (p.proname IN
                            ('review_zero_issue','review_zero_withdraw','review_zero_receipt'))
                      OR has_function_privilege('gmi_authenticated_runtime',p.oid,'EXECUTE')
                          IS DISTINCT FROM (p.proname IN
                            ('review_zero_claim','review_zero_take','review_zero_finish','review_zero_project'))
                      OR EXISTS (SELECT FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a
                                  WHERE a.grantee<>p.proowner AND (a.is_grantable OR
                                      a.grantee NOT IN ('gmi_operator_runtime'::regrole,
                                                        'gmi_authenticated_runtime'::regrole)))))
    THEN RAISE EXCEPTION 'Zero installation refused' USING ERRCODE='Z3413'; END IF;
END
$verify$;
SET LOCAL ROLE NONE;
