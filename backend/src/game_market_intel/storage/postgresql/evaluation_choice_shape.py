"""SC167. Rebuild the R6 closed choices from one projected packet in PostgreSQL."""

from game_market_intel.research_reports.quality_pair import experiment_panel_choice
from game_market_intel.research_reports.quality_pair.core import encoded

# Only the six fixed assessment patterns come from the reviewed vocabulary.
# PostgreSQL derives every location menu, branch, order and reference itself.
_GRADES = encoded(
    {
        mode: [
            "^" + experiment_panel_choice._grade(mode, opposed) + "$"
            for opposed in (False, True)
        ]
        for mode in ("empty", "some", "full")
    }
).replace("'", "''")

# Inline the same first-use numbering operation without another database grant.
_INTERN = """ref_no := array_position(defs,node);
            IF ref_no IS NULL THEN
                defs := array_append(defs,node);
                ref_no := cardinality(defs);
            END IF;
            link := jsonb_build_object('$ref','#/$defs/M'||ref_no);"""

SHAPE = r"""
CREATE FUNCTION gmi.evaluation_choice_shape(doc jsonb, base jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
    -- A local skeleton for label validation only. Never read an offered schema.
    skeleton constant jsonb := '{"text":{"format":{"schema":{
        "$defs":{"Assessment":{"properties":{}}},"properties":{"left":{},"right":{}}
    }}}}';
    grades constant jsonb := '@grades@';
    closed constant jsonb := '{"type":"object","additionalProperties":false}';
    reason constant jsonb := '{"$ref":"#/$defs/M1"}';
    defs jsonb[] := array[jsonb_build_object('type','string','minLength',1,
        'maxLength',2000,'pattern',$rx$[^\s\u001c-\u001f]$rx$)];
    node jsonb; ref_no int; link jsonb; catalog jsonb;
    arm text; unit record; mode text; grade_mode text;
    general jsonb[]; allowed jsonb[]; peers jsonb[];
    options jsonb; target jsonb; variants jsonb; siblings jsonb;
    present int; alignment text; names text[]; fields jsonb; label text;
    items jsonb; codes text[]; root jsonb;
BEGIN
    IF jsonb_typeof(base#>'{text,format}') IS DISTINCT FROM 'object'
       OR gmi.evaluation_ordered_shape(doc,skeleton) IS NULL
       OR EXISTS (SELECT FROM jsonb_array_elements(doc->'rubric') AS t(u)
           WHERE jsonb_typeof(u->'supporting') IS DISTINCT FROM 'array'
              OR jsonb_typeof(u->'contrary') IS DISTINCT FROM 'array')
    THEN RETURN NULL; END IF;
    root := jsonb_build_object('packet',
        jsonb_build_object('type','string','enum',jsonb_build_array(doc->'packet')));
    FOREACH arm IN ARRAY array['left','right'] LOOP
        IF jsonb_array_length(doc->arm)=0 THEN
            root := root||jsonb_build_object(arm,
                '{"type":"array","items":{"type":"string"},
                  "minItems":0,"maxItems":0}'::jsonb);
            CONTINUE;
        END IF;
        items := '{}'::jsonb;
        codes := array[]::text[];
        general := NULL;
        -- Row zero contains every location. The remaining rows require a
        -- supporting reference in each selected paragraph, in reading order.
        FOR unit IN
            WITH langs AS (
                SELECT idx,row_number() OVER (
                    ORDER BY (lang=doc->>'language') DESC,idx) AS seq
                FROM unnest(array['en','zh-CN','zh-TW'])
                    WITH ORDINALITY AS l(lang,idx)
            ), paragraphs AS (
                SELECT d.idx,s.n,x.j,x.p FROM jsonb_array_elements(doc->arm)
                    WITH ORDINALITY AS d(ed,idx)
                CROSS JOIN LATERAL jsonb_array_elements(d.ed->'sections')
                    WITH ORDINALITY AS s(sec,n)
                CROSS JOIN LATERAL jsonb_array_elements(s.sec->'paragraphs')
                    WITH ORDINALITY AS x(p,j)
            ), units AS (
                SELECT u->>'id' AS code,ord,
                    jsonb_array_length(u->'contrary')>0 AS opposed,
                    ARRAY(SELECT jsonb_array_elements_text(u->'supporting')) AS refs
                FROM jsonb_array_elements(doc->'rubric') WITH ORDINALITY AS t(u,ord)
                UNION ALL SELECT NULL,0,false,NULL
            ), choices AS (
                SELECT u.code,u.ord,u.opposed,l.seq,
                    string_agg('(?:'||(p->>'id')||';)?','' ORDER BY n,j)
                    FILTER (WHERE u.ord=0 OR (p->'supporting') ?| u.refs) AS menu
                FROM units u CROSS JOIN langs l LEFT JOIN paragraphs USING(idx)
                GROUP BY u.code,u.ord,u.opposed,l.seq
            )
            SELECT code,ord,opposed,array_agg(menu ORDER BY seq) AS menus
            FROM choices GROUP BY code,ord,opposed ORDER BY ord
        LOOP
            -- Target, then the two other languages in original packet order.
            allowed := array[NULL,NULL,NULL]::jsonb[];
            IF unit.ord=0 OR general[1] IS NOT NULL THEN
                FOR i IN 1..3 LOOP
                    IF unit.menus[i] IS NULL THEN CONTINUE; END IF;
                    node := jsonb_build_object('type','string','minLength',1,
                        'pattern','^'||unit.menus[i]||'$');
                    @intern@
                    allowed[i] := link;
                END LOOP;
            END IF;
            IF unit.ord=0 THEN general := allowed; CONTINUE; END IF;
            options := '[]'::jsonb;
            FOREACH mode IN ARRAY array['empty','some','full','uniform'] LOOP
                IF mode='empty' THEN
                    node := '{"type":"string","pattern":"^$"}'::jsonb;
                    @intern@
                    target := link;
                ELSIF mode='some' THEN
                    target := general[1];
                ELSE
                    target := allowed[1];
                END IF;
                IF target IS NULL OR (mode='uniform'
                   AND (allowed[2] IS NULL OR allowed[3] IS NULL))
                THEN CONTINUE; END IF;

                -- Enumerate neither, second, first, both. Only complete and
                -- stable requires supporting citations in both siblings.
                peers := CASE WHEN mode='uniform' THEN allowed ELSE general END;
                variants := '[]'::jsonb;
                FOR mask IN 0..3 LOOP
                    IF (mask>=2 AND peers[2] IS NULL)
                       OR (mask%2=1 AND peers[3] IS NULL)
                       OR (mode='uniform' AND mask<>3)
                    THEN CONTINUE; END IF;
                    present := (mode<>'empty')::int+(mask>=2)::int+mask%2;
                    alignment := CASE
                        WHEN mode='uniform' THEN 'stable'
                        WHEN present<2 THEN 'gap'
                        WHEN present=2 THEN '(?:gap|shift|uncertain)'
                        WHEN mode='some' THEN '(?:shift|uncertain|stable)'
                        ELSE '(?:shift|uncertain)' END;
                    names := array['alignment'];
                    fields := jsonb_build_object('alignment',
                        jsonb_build_object('type','string',
                            'pattern','^'||alignment||'$'));
                    IF mask%2=1 THEN
                        names := array_prepend('second',names);
                        fields := fields||jsonb_build_object('second',peers[3]);
                    END IF;
                    IF mask>=2 THEN
                        label := CASE WHEN mask=2 THEN 'first' ELSE 'both_first' END;
                        names := array_prepend(label,names);
                        fields := fields||jsonb_build_object(label,peers[2]);
                    END IF;
                    variants := variants||jsonb_build_array(closed||jsonb_build_object(
                        'properties',fields,'required',names));
                END LOOP;
                IF jsonb_array_length(variants)=1 THEN node := variants->0;
                ELSE node := jsonb_build_object('anyOf',variants); END IF;
                @intern@
                siblings := link;
                grade_mode := CASE WHEN mode='uniform' THEN 'full' ELSE mode END;
                node := jsonb_build_object('type','string','pattern',
                    grades->grade_mode->>(unit.opposed::int));
                @intern@
                options := options||jsonb_build_array(closed||jsonb_build_object(
                    'required',array[mode,'siblings','assessment','reason'],
                    'properties',jsonb_build_object(mode,target,'siblings',siblings,
                        'assessment',link,'reason',reason)));
            END LOOP;
            IF jsonb_array_length(options)=1 THEN link := options->0;
            ELSE
                node := jsonb_build_object('anyOf',options);
                @intern@
            END IF;
            items := items||jsonb_build_object(unit.code,link);
            codes := array_append(codes,unit.code);
        END LOOP;
        root := root||jsonb_build_object(arm,closed||jsonb_build_object(
            'properties',items,'required',codes));
    END LOOP;
    root := root||jsonb_build_object('reason',reason,'preference',
        jsonb_build_object('type','string','enum',CASE
            WHEN jsonb_array_length(doc->'left')>0
                 AND jsonb_array_length(doc->'right')>0
            THEN array['left','right','tie'] ELSE array['tie'] END));
    SELECT jsonb_object_agg('M'||ord,val) INTO catalog
    FROM unnest(defs) WITH ORDINALITY AS t(val,ord);
    RETURN jsonb_set(base,'{text,format,schema}',closed||jsonb_build_object(
        'properties',root,
        'required',array['packet','left','right','preference','reason'],
        '$defs',catalog));
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_choice_shape(jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_choice_shape(jsonb,jsonb)
    TO gmi_auth_function_owner;
""".replace("@grades@", _GRADES).replace("@intern@", _INTERN)
