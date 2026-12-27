"""SC171. Rebuild canonical absolute selections from PostgreSQL's R6 menus."""

# Each leaf ends on the last selected position. Every earlier block is full.
# Only schema-owner code can prepare the read-only shape helpers.
SHAPE = r"""
CREATE FUNCTION gmi.evaluation_block_mask(slots integer[], start_at integer)
RETURNS text LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
    n integer := cardinality(slots);
    pos integer := start_at;
    edge integer;
    split_at integer;
    letter text;
    count_run integer;
    prefix text := '';
BEGIN
    IF n=0 OR start_at<1 OR slots[1]<start_at THEN
        RAISE EXCEPTION 'Invalid selection domain.';
    END IF;
    IF slots[n]-slots[1]+1=n AND (slots[1]-1)/8=(slots[n]-1)/8 THEN
        edge := slots[1]-1;
    ELSE
        SELECT i INTO split_at FROM generate_series(1,n-1) AS s(i)
        WHERE (slots[i]-1)/8<>(slots[i+1]-1)/8
        ORDER BY abs(i-n/2),i LIMIT 1;
        split_at := coalesce(split_at,n/2);
        edge := slots[split_at];
    END IF;
    WHILE pos<=edge LOOP
        IF pos%8=1 THEN
            prefix := prefix||CASE WHEN pos=1 THEN '' ELSE ',' END||pos||':';
        END IF;
        letter := CASE WHEN pos=ANY(slots) THEN '[01]' ELSE '0' END;
        count_run := 1;
        WHILE pos+count_run<=edge AND (pos+count_run)%8<>1
          AND ((pos+count_run)=ANY(slots))=(letter='[01]') LOOP
            count_run := count_run+1;
        END LOOP;
        prefix := prefix||letter;
        IF count_run>1 THEN prefix := prefix||'{'||count_run||'}'; END IF;
        pos := pos+count_run;
    END LOOP;
    IF split_at IS NULL THEN
        IF pos%8=1 THEN
            prefix := prefix||CASE WHEN pos=1 THEN '' ELSE ',' END||pos||':';
        END IF;
        RETURN prefix||CASE WHEN n=1 THEN '1' ELSE '[01]{0,'||(n-1)||'}1' END;
    END IF;
    RETURN '(?:'||gmi.evaluation_block_mask(slots[1:split_at],start_at)
        ||'|'||prefix||gmi.evaluation_block_mask(slots[split_at+1:n],edge+1)||')';
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_block_mask(integer[],integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_block_mask(integer[],integer)
    TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_blocks_shape(doc jsonb, base jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
SET search_path=pg_catalog,pg_temp AS $fn$
DECLARE
    packet jsonb := gmi.evaluation_choice_shape(doc,base);
    root jsonb := packet#>'{text,format,schema}';
    old_defs jsonb := root->'$defs';
    defs jsonb[] := array[]::jsonb[];
    masks jsonb := '{}'::jsonb;
    arm text; code text; field text; peer text; ref text; route text[];
    branches jsonb; branch jsonb; options jsonb; opt jsonb;
    node jsonb; item jsonb; idx integer; rebuilt jsonb;
    matches text[]; head text; positions integer[]; alignment text;
    pattern text; variants text[]; fragment text;
BEGIN
    IF packet IS NULL THEN RETURN NULL; END IF;
    root := jsonb_set(root-'$defs','{properties,reason}',
        old_defs->substr(root#>>'{properties,reason,$ref}',9));
    FOREACH arm IN ARRAY array['left','right'] LOOP
        IF root#>>array['properties',arm,'type']='array' THEN CONTINUE; END IF;
        FOR code IN SELECT jsonb_array_elements_text(
            root#>array['properties',arm,'required'])
        LOOP
            route := array['properties',arm,'properties',code];
            item := root#>route;
            IF item ? '$ref' THEN item := old_defs->substr(item->>'$ref',9); END IF;
            branches := coalesce(item->'anyOf',jsonb_build_array(item));
            rebuilt := '[]'::jsonb;
            FOR branch IN SELECT jsonb_array_elements(branches) LOOP
                FOR field IN SELECT jsonb_array_elements_text(branch->'required') LOOP
                    node := old_defs->substr(
                        branch#>>array['properties',field,'$ref'],9);
                    IF field='siblings' THEN
                        variants := array[]::text[];
                        options := coalesce(node->'anyOf',jsonb_build_array(node));
                        FOR opt IN SELECT jsonb_array_elements(options) LOOP
                            fragment := '';
                            FOREACH peer IN ARRAY array['first','second'] LOOP
                                ref := opt#>>array['properties',peer,'$ref'];
                                IF peer='first' AND ref IS NULL THEN
                                    ref := opt#>>'{properties,both_first,$ref}';
                                END IF;
                                IF ref IS NOT NULL THEN
                                    IF NOT masks ? ref THEN
                                        pattern := old_defs#>>array[
                                            substr(ref,9),'pattern'];
                                        positions := array[]::integer[];
                                        head := NULL;
                                        FOR matches IN SELECT regexp_matches(
                                            pattern,
                                            '([LR][ECT][0-9a-f]{6})([1-9][0-9]*);','g')
                                        LOOP
                                            head := coalesce(head,matches[1]);
                                            IF head<>matches[1] THEN
                                                RETURN NULL;
                                            END IF;
                                            positions := array_append(
                                                positions,matches[2]::int);
                                        END LOOP;
                                        IF head IS NULL THEN RETURN NULL; END IF;
                                        masks := masks||jsonb_build_object(ref,
                                            head||gmi.evaluation_block_mask(
                                                positions,1));
                                    END IF;
                                    fragment := fragment||(masks->>ref);
                                END IF;
                                fragment := fragment||'/';
                            END LOOP;
                            alignment := opt#>>'{properties,alignment,pattern}';
                            variants := array_append(variants,
                                fragment||substr(alignment,2,length(alignment)-2));
                        END LOOP;
                        pattern := CASE WHEN cardinality(variants)=1 THEN variants[1]
                            ELSE '(?:'||array_to_string(variants,'|')||')' END;
                        node := jsonb_build_object(
                            'type','string','pattern','^'||pattern||'$');
                    END IF;
                    IF node IS NULL THEN RETURN NULL; END IF;
                    idx := array_position(defs,node);
                    IF idx IS NULL THEN
                        defs := array_append(defs,node);
                        idx := cardinality(defs);
                    END IF;
                    branch := jsonb_set(branch,array['properties',field],
                        jsonb_build_object('$ref','#/$defs/V'||idx));
                END LOOP;
                rebuilt := rebuilt||jsonb_build_array(branch);
            END LOOP;
            node := CASE WHEN jsonb_array_length(rebuilt)=1 THEN rebuilt->0
                         ELSE jsonb_build_object('anyOf',rebuilt) END;
            idx := array_position(defs,node);
            IF idx IS NULL THEN
                defs := array_append(defs,node);
                idx := cardinality(defs);
            END IF;
            root := jsonb_set(root,route,jsonb_build_object('$ref','#/$defs/V'||idx));
        END LOOP;
    END LOOP;
    SELECT jsonb_object_agg('V'||ord,val) INTO rebuilt
    FROM unnest(defs) WITH ORDINALITY AS elements(val,ord);
    RETURN jsonb_set(packet,'{text,format,schema}',
        root||jsonb_build_object('$defs',coalesce(rebuilt,'{}'::jsonb)));
END
$fn$;
REVOKE ALL ON FUNCTION gmi.evaluation_blocks_shape(jsonb,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_blocks_shape(jsonb,jsonb)
    TO gmi_auth_function_owner;
"""
