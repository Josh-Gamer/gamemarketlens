"""Derive R5 ordered choices independently of the caller's proposed schema."""

SHAPE = """
CREATE FUNCTION gmi.evaluation_citation_shape(doc jsonb, base jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
    -- This first pass verifies every ASCII token, ordinal and language.
    packet jsonb := gmi.evaluation_ordered_shape(doc,base);
    arm text; path text[]; block jsonb; props jsonb; rx text; fields jsonb;
BEGIN
    IF packet IS NULL THEN RETURN NULL; END IF;
    FOREACH arm IN ARRAY array['left','right'] LOOP
        path := array['text','format','schema','$defs',arm||'Entry'];
        block := packet#>path;
        props := (block->'properties')-array[
            'code','en','zh_cn','zh_tw','support','alignment'];
        SELECT jsonb_build_array('relation')||jsonb_agg(k ORDER BY ord)
        INTO fields FROM jsonb_array_elements_text(block->'required')
            WITH ORDINALITY AS f(k,ord) WHERE props ? k;
        WITH langs AS (
            SELECT lang,idx,row_number() OVER (
                ORDER BY (lang=doc->>'language') DESC,idx) AS seq
            FROM unnest(array['en','zh-CN','zh-TW']) WITH ORDINALITY AS l(lang,idx)
        ), paragraphs AS (
            SELECT d.idx,s.n,x.j,x.p FROM jsonb_array_elements(doc->arm)
                WITH ORDINALITY AS d(ed,idx)
            CROSS JOIN LATERAL jsonb_array_elements(d.ed->'sections')
                WITH ORDINALITY AS s(sec,n)
            CROSS JOIN LATERAL jsonb_array_elements(s.sec->'paragraphs')
                WITH ORDINALITY AS x(p,j)
        ), units AS (
            SELECT u->>'id' AS code,ord,
                ARRAY(SELECT jsonb_array_elements_text(u->'supporting')) AS refs
            FROM jsonb_array_elements(doc->'rubric') WITH ORDINALITY AS t(u,ord)
            UNION ALL SELECT NULL,0,NULL
        ), choices AS (
            SELECT u.code,u.ord,l.seq,coalesce(string_agg(
                '(?:'||(p->>'id')||';)?','' ORDER BY n,j)
                FILTER(WHERE u.ord=0 OR (p->'supporting') ?| u.refs),'') AS menu
            FROM units u CROSS JOIN langs l LEFT JOIN paragraphs USING(idx)
            GROUP BY u.code,u.ord,l.seq
        ), rubric AS (
            SELECT code,ord,array_agg(menu ORDER BY seq) AS menus
            FROM choices GROUP BY code,ord
        )
        SELECT '^(?:(?:'||string_agg(r.code,'|' ORDER BY r.ord)||'):'
            ||array_to_string(all_opts.menus,'/')
            ||'/(?:partial|unsupported|absent|uncertain)/(?:stable|shift|gap|uncertain)'
            ||'|(?:'||string_agg(r.code||':'||r.menus[1],'|' ORDER BY r.ord)
            ||')/'||all_opts.menus[2]||'/'||all_opts.menus[3]
            ||'/complete/(?:shift|gap|uncertain)|(?:'
            ||string_agg(r.code||':'||array_to_string(r.menus,'/'),'|' ORDER BY r.ord)
            ||')/complete/stable)$'
        INTO rx FROM rubric r CROSS JOIN rubric all_opts
        WHERE r.ord>0 AND all_opts.ord=0 GROUP BY all_opts.menus;
        IF rx IS NULL THEN RETURN NULL; END IF;
        props := props||jsonb_build_object('relation',
            jsonb_build_object('type','string','pattern',rx));
        packet := jsonb_set(packet,path,block||
            jsonb_build_object('properties',props,'required',fields));
    END LOOP;
    RETURN packet;
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_citation_shape(jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_citation_shape(jsonb,jsonb)
    TO gmi_auth_function_owner;
"""
