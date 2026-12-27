"""SC170. Fold a database-rebuilt R6 schema without changing its choices."""

SHAPE = """
CREATE FUNCTION gmi.evaluation_inline_shape(doc jsonb, base jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
    packet jsonb := gmi.evaluation_choice_shape(doc,base);
    root jsonb := packet#>'{text,format,schema}';
    catalog jsonb := root->'$defs';
    keep text[] := array[]::text[];
    arm text; fields jsonb; edge record;
BEGIN
    IF packet IS NULL THEN RETURN NULL; END IF;
    root := root-'$defs';
    -- A repeated rubric choice still contributes its own outgoing references.
    -- Expand these outer alternatives before counting uses. Empty arms stay arrays.
    FOREACH arm IN ARRAY array['left','right'] LOOP
        fields := root#>array['properties',arm,'properties'];
        IF fields IS NULL THEN CONTINUE; END IF;
        SELECT jsonb_object_agg(code,CASE WHEN item ? '$ref'
            THEN catalog->substr(item->>'$ref',9) ELSE item END)
        INTO fields FROM jsonb_each(fields) AS entries(code,item);
        root := jsonb_set(root,array['properties',arm,'properties'],fields);
    END LOOP;

    -- The frozen builder links only object properties and anyOf alternatives.
    -- Record one edge per occurrence, but visit each reachable definition once.
    -- An empty owner identifies the root. Unreachable definitions contribute no uses.
    FOR edge IN
        WITH RECURSIVE nodes(owner,path,node) AS (
            SELECT key,array[]::text[],value
            FROM jsonb_each(catalog||jsonb_build_object('',root))
            UNION ALL
            SELECT n.owner,n.path||step.suffix,step.child
            FROM nodes n CROSS JOIN LATERAL (
                SELECT array['properties',key],value
                FROM jsonb_each(n.node->'properties')
                UNION ALL
                SELECT array['anyOf',(ord-1)::text],value
                FROM jsonb_array_elements(n.node->'anyOf')
                    WITH ORDINALITY AS a(value,ord)
            ) AS step(suffix,child)
        ), links AS MATERIALIZED (
            SELECT owner,path,substr(node->>'$ref',9) AS target
            FROM nodes WHERE node ? '$ref'
        ), reachable(name) AS (
            VALUES (''::text)
            UNION
            SELECT l.target FROM reachable r JOIN links l ON l.owner=r.name
        )
        SELECT l.*,count(*) OVER (PARTITION BY l.target) AS uses
        FROM links l JOIN reachable r ON r.name=l.owner
        -- R6 interns children before parents. Resolve single-use chains bottom up.
        ORDER BY nullif(substr(l.owner,2),'')::int NULLS LAST
    LOOP
        IF edge.uses>1 THEN
            keep := array_append(keep,edge.target);
        ELSIF edge.owner='' THEN
            root := jsonb_set(root,edge.path,catalog->edge.target);
        ELSE
            catalog := jsonb_set(catalog,array[edge.owner]||edge.path,
                catalog->edge.target);
        END IF;
    END LOOP;

    SELECT coalesce(jsonb_object_agg(key,value),'{}'::jsonb)
    INTO catalog FROM jsonb_each(catalog) WHERE key=ANY(keep);
    RETURN jsonb_set(packet,'{text,format,schema}',
        root||jsonb_build_object('$defs',catalog));
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_inline_shape(jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_inline_shape(jsonb,jsonb)
    TO gmi_auth_function_owner;
"""
