"""Only the isolated operator may bind post-dispatch observations and seal results."""

# ruff: noqa: E501
STAGE = """
            n:=jsonb_array_length(r.history); item:=r.plan->n;
            IF streaming AND a IN ('prepare','seal') THEN
                IF r.pending IS NOT NULL OR b->>'head' IS DISTINCT FROM r.head
                    OR r.history->-1->>'decision'='invalid'
                THEN RAISE EXCEPTION 'Stale prefix'; END IF;
                IF a='prepare' THEN
                    IF n>=16 OR b-ARRAY['permit','fence','head'] IS DISTINCT FROM jsonb_build_object('input',b->'input')
                        OR (b->'input'<>'null'::jsonb AND (jsonb_typeof(b->'input')<>'string'
                            OR b->>'input' !~ '^[a-f0-9]{64}$'))
                        OR (item ? 'input' AND item->'input' IS DISTINCT FROM b->'input')
                        OR (b->>'input' IS NOT NULL) IS DISTINCT FROM (CASE
                            WHEN n IN (1,2) THEN r.history->0->>'decision'='returned'
                            WHEN n=9 THEN 'disputed' IN (r.history->4->>'decision',r.history->6->>'decision',r.history->8->>'decision')
                            WHEN n>=10 THEN CASE
                                WHEN r.history->9->>'decision' ~ '^repair-[0-7]$' THEN
                                    (right(r.history->9->>'decision',1)::int & (1<<((n-10)/2)))<>0
                                WHEN r.history->(4+2*((n-10)/2))->>'decision'='disputed'
                                    THEN r.history->9->>'decision'='usable'
                                ELSE r.history->(4+2*((n-10)/2))->>'decision'='returned' END
                            ELSE true END)
                    THEN RAISE EXCEPTION 'Unbound request'; END IF;
                    IF item ? 'input' THEN RETURN to_jsonb(r.head); END IF;
                    UPDATE gmi.lab_runs SET plan=jsonb_set(r.plan,ARRAY[n::text,'input'],b->'input') WHERE id=r.id;
                    event_data:=jsonb_build_object('input',b->'input','slot',n+1);
                ELSE
                    IF n<>16 OR b-ARRAY['permit','fence','head'] IS DISTINCT FROM
                        jsonb_build_object('sealed',b->'sealed','pdf',b->'pdf')
                        OR jsonb_typeof(b->'sealed') IS DISTINCT FROM 'string'
                        OR jsonb_array_length(b->'pdf') IS DISTINCT FROM 6
                    THEN RAISE EXCEPTION 'Missing publication'; END IF;
                    item:=(b->>'sealed')::jsonb;
                    IF item#>'{result,spec}' IS DISTINCT FROM r.spec
                        OR jsonb_array_length(item#>'{result,editions}') IS DISTINCT FROM 6
                        OR jsonb_array_length(item#>'{result,steps}') IS DISTINCT FROM 16
                        OR coalesce(item#>>'{result,delivery,first_visible,state}','') NOT IN ('complete','partial')
                        OR jsonb_typeof(item#>'{result,audit}') IS DISTINCT FROM 'object'
                        OR EXISTS(SELECT 1 FROM jsonb_array_elements(r.history) WITH ORDINALITY t(x,i)
                            WHERE CASE WHEN x->>'decision'='skipped' THEN item#>ARRAY['result','steps',(i-1)::text]<>'null'::jsonb
                            ELSE item#>ARRAY['result','steps',(i-1)::text] IS DISTINCT FROM jsonb_build_object(
                                'input_sha256',x#>>'{operation,input_sha256}','output_sha256',x->>'output_sha256',
                                'decision',x->>'decision') END)
                        OR b->'pdf' IS DISTINCT FROM (SELECT jsonb_agg(x->'edition_sha256' ORDER BY i)
                            FROM jsonb_array_elements((item->'baseline')||(item#>'{result,delivery,first_visible,readings}'))
                                WITH ORDINALITY t(x,i))
                    THEN RAISE EXCEPTION 'Different sealed execution'; END IF;
                    IF r.sealed IS NOT NULL THEN
                        IF r.sealed<>convert_to(b->>'sealed','UTF8') THEN RAISE EXCEPTION 'Already sealed'; END IF;
                        RETURN to_jsonb(r.head);
                    END IF;
                    event_data:=jsonb_build_object('sealed_sha256',encode(sha256(convert_to(b->>'sealed','UTF8')),'hex'),
                        'readings',item#>'{result,editions}','pdf',b->'pdf','status',
                        CASE item#>>'{result,delivery,first_visible,state}' WHEN 'complete' THEN 'completed' ELSE 'partial' END);
                    UPDATE gmi.lab_runs SET sealed=convert_to(b->>'sealed','UTF8'),publication=publication||event_data WHERE id=r.id;
                END IF;
                IF clock_timestamp()>=r.until_at THEN RAISE EXCEPTION 'Expired operator binding'; END IF;
                INSERT INTO gmi.lab_events(id,action,fence,head,event) VALUES(r.id,a,r.fence,r.head,event_data);
                RETURN to_jsonb(r.head);
            END IF;
            IF streaming AND (r.history->-1->>'decision'='invalid' OR
                (a='publish' AND r.sealed IS NULL) OR (a<>'publish' AND NOT coalesce(item ? 'input',false)))
            THEN RAISE EXCEPTION 'No authorized next step'; END IF;
"""

OBSERVE = """
                IF streaming AND a='observe' THEN
                    IF r.pending->>'state' IS DISTINCT FROM 'unknown' OR item ? 'output'
                        OR b->'operation' IS DISTINCT FROM op
                        OR coalesce(b->>'output','') !~ '^[a-f0-9]{64}$'
                        OR coalesce(b->>'decision','') NOT IN ('usable','invalid','returned','disputed',
                            'repair-0','repair-1','repair-2','repair-3','repair-4','repair-5','repair-6','repair-7')
                        OR (b->>'decision' LIKE 'repair-%' AND n<>9)
                        OR (b->>'decision'='disputed' AND n NOT IN (4,6,8))
                        OR (b->>'decision'='returned' AND n NOT IN (0,2,4,6,8,9,11,13,15))
                        OR jsonb_typeof(b->'body') IS DISTINCT FROM 'string'
                    THEN RAISE EXCEPTION 'Premature or invalid observation'; END IF;
                    item:=item||jsonb_build_object('output',b->'output','decision',b->'decision');
                    UPDATE gmi.lab_runs SET plan=jsonb_set(r.plan,ARRAY[n::text],item),
                        replies=r.replies||jsonb_build_array(jsonb_build_object(
                            'ordinal',n+1,'pin',pin,'body',b->'body')) WHERE id=r.id;
                    b:=b-ARRAY['body','decision'];
                END IF;
"""
