"""Bounded SC46 play-envelope guard inserted inside existing identity custody.

No new function, role or grant. Python retains full provider-row semantics;
SQL independently rejects changed envelope, subject, time, positions and types.
"""

# Fixed SQL only, inserted by the language successor at an exact predecessor.
# ruff: noqa: E501
GUARD = """
        IF p_plan->>'version'='strategic-competition-plan-v9' THEN
            play:=language_row->'multiplayer';
            IF jsonb_typeof(play) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Collection play coverage unavailable.'; END IF;
            IF (SELECT count(*) FROM jsonb_object_keys(play))<>12
               OR play-ARRAY['version','igdb_id','retrieved_at','scope','completeness',
                    'absence','zero_ceiling','state','rows','omissions','returned_count','reason']<>'{}'::jsonb
               OR play->>'version' IS DISTINCT FROM 'igdb-multiplayer-modes-v1'
               OR play->'igdb_id' IS DISTINCT FROM identity_row#>'{content,igdb_id}'
               OR play->>'retrieved_at' IS DISTINCT FROM identity_row#>>'{profile,content,retrieved_at}'
               OR play->>'scope' IS DISTINCT FROM 'exact_igdb_game_record'
               OR play->>'completeness' IS DISTINCT FROM 'bounded_supplier_list'
               OR play->>'absence' IS DISTINCT FROM 'unknown_not_unsupported'
               OR play->>'zero_ceiling' IS DISTINCT FROM 'retained_not_a_known_player_limit'
               OR COALESCE(play->>'state','') NOT IN ('available','partial','unavailable')
               OR jsonb_typeof(play->'rows') IS DISTINCT FROM 'array'
               OR jsonb_typeof(play->'omissions') IS DISTINCT FROM 'array'
               OR octet_length(gmi.news_binding_canonical(play,0))>65536
            THEN RAISE EXCEPTION 'Collection play coverage envelope differs.'; END IF;
            IF jsonb_array_length(play->'rows')+jsonb_array_length(play->'omissions')>64
               OR (play->'returned_count'<>'null'::jsonb AND (
                    jsonb_typeof(play->'returned_count') IS DISTINCT FROM 'number'
                    OR COALESCE(play->>'returned_count','') !~ '^(0|[1-9][0-9]?)$'
                    OR (play->>'returned_count')::integer>64))
               OR (play->>'state'<>'unavailable' AND (
                    jsonb_array_length(play->'rows')=0 OR play->'reason'<>'null'::jsonb
                    OR play->'returned_count' IS DISTINCT FROM to_jsonb(
                        jsonb_array_length(play->'rows')+jsonb_array_length(play->'omissions'))
                    OR (play->>'state'='partial') IS DISTINCT FROM
                        (jsonb_array_length(play->'omissions')>0)))
               OR (play->>'state'='unavailable' AND (
                    play->'rows'<>'[]'::jsonb OR COALESCE(play->>'reason','') NOT IN(
                        'not_returned','null','empty','invalid_shape','too_many_relations','no_valid_rows')
                    OR (play->>'reason'='no_valid_rows' AND (
                        jsonb_array_length(play->'omissions')=0
                        OR play->'returned_count' IS DISTINCT FROM to_jsonb(jsonb_array_length(play->'omissions'))))
                    OR (play->>'reason'<>'no_valid_rows' AND play->'omissions'<>'[]'::jsonb)
                    OR (play->>'reason'='empty' AND play->'returned_count' IS DISTINCT FROM '0'::jsonb)
                    OR (play->>'reason' NOT IN ('empty','no_valid_rows') AND play->'returned_count'<>'null'::jsonb)))
            THEN RAISE EXCEPTION 'Collection play coverage outcome differs.'; END IF;
            FOR play_row IN SELECT value FROM jsonb_array_elements(play->'rows') LOOP
                IF jsonb_typeof(play_row) IS DISTINCT FROM 'object'
                THEN RAISE EXCEPTION 'Collection play row unavailable.'; END IF;
                IF (SELECT count(*) FROM jsonb_object_keys(play_row))<>5
                   OR play_row-ARRAY['source_index','id','game','platform','features']<>'{}'::jsonb
                   OR play_row->'game' IS DISTINCT FROM play->'igdb_id'
                   OR jsonb_typeof(play_row->'id') IS DISTINCT FROM 'number'
                   OR COALESCE(play_row->>'id','') !~ '^[1-9][0-9]{0,9}$'
                   OR (play_row->>'id')::bigint>2147483647
                   OR jsonb_typeof(play_row->'features') IS DISTINCT FROM 'object'
                THEN RAISE EXCEPTION 'Collection play row identity differs.'; END IF;
                IF (SELECT count(*) FROM jsonb_object_keys(play_row->'features'))<>11
                   OR (play_row->'features')-ARRAY['campaigncoop','dropin','lancoop',
                        'offlinecoop','onlinecoop','splitscreen','splitscreenonline',
                        'offlinecoopmax','offlinemax','onlinecoopmax','onlinemax']<>'{}'::jsonb
                   OR EXISTS(SELECT 1 FROM jsonb_each(play_row->'features') f
                        WHERE f.value<>'null'::jsonb AND CASE WHEN f.key IN (
                            'offlinecoopmax','offlinemax','onlinecoopmax','onlinemax')
                        THEN CASE WHEN jsonb_typeof(f.value)<>'number'
                            OR f.value::text !~ '^(0|[1-9][0-9]{0,9})$' THEN true
                            ELSE (f.value::text)::numeric>2147483647 END
                        ELSE jsonb_typeof(f.value)<>'boolean' END)
                THEN RAISE EXCEPTION 'Collection play feature types differ.'; END IF;
                IF play_row->'platform'<>'null'::jsonb THEN
                    IF jsonb_typeof(play_row->'platform') IS DISTINCT FROM 'object'
                    THEN RAISE EXCEPTION 'Collection play platform unavailable.'; END IF;
                    IF (SELECT count(*) FROM jsonb_object_keys(play_row->'platform'))<>2
                       OR (play_row->'platform')-ARRAY['id','name']<>'{}'::jsonb
                       OR jsonb_typeof(play_row#>'{platform,id}') IS DISTINCT FROM 'number'
                       OR COALESCE(play_row#>>'{platform,id}','') !~ '^[1-9][0-9]{0,9}$'
                       OR (play_row#>>'{platform,id}')::bigint>2147483647
                       OR (play_row#>'{platform,name}'<>'null'::jsonb AND (
                           jsonb_typeof(play_row#>'{platform,name}')<>'string'
                           OR length(play_row#>>'{platform,name}') NOT BETWEEN 1 AND 96
                           OR octet_length(play_row#>>'{platform,name}')>384))
                    THEN RAISE EXCEPTION 'Collection play platform differs.'; END IF;
                END IF;
            END LOOP;
            FOR play_row IN SELECT value FROM jsonb_array_elements(play->'omissions') LOOP
                IF jsonb_typeof(play_row) IS DISTINCT FROM 'object'
                THEN RAISE EXCEPTION 'Collection play omission unavailable.'; END IF;
                IF (SELECT count(*) FROM jsonb_object_keys(play_row))<>2
                   OR play_row-ARRAY['source_index','reason']<>'{}'::jsonb
                   OR COALESCE(play_row->>'reason','') NOT IN (
                        'invalid_row','foreign_game','duplicate_id','conflicting_platform')
                THEN RAISE EXCEPTION 'Collection play omission differs.'; END IF;
            END LOOP;
            IF EXISTS(SELECT 1 FROM jsonb_array_elements((play->'rows')||(play->'omissions')) r
                    WHERE jsonb_typeof(r->'source_index') IS DISTINCT FROM 'number'
                        OR COALESCE(r->>'source_index','') !~ '^(0|[1-9][0-9]?)$'
                        OR (r->>'source_index')::integer>63)
               OR EXISTS(SELECT 1 FROM jsonb_array_elements(play->'rows')
                    GROUP BY value->'id' HAVING count(*)>1)
            THEN RAISE EXCEPTION 'Collection play positions or identifiers differ.'; END IF;
            IF (play->'rows')||(play->'omissions')<>'[]'::jsonb AND
                ARRAY(SELECT (value->>'source_index')::integer
                    FROM jsonb_array_elements((play->'rows')||(play->'omissions'))
                    ORDER BY (value->>'source_index')::integer)
                IS DISTINCT FROM ARRAY(SELECT generate_series(0,(play->>'returned_count')::integer-1))
            THEN RAISE EXCEPTION 'Collection play positions are incomplete.'; END IF;
            -- The new bounded optional envelope participates in the saved hash.
            -- Legacy v1 canonical bytes and validation work remain unchanged.
            coverage_content:=gmi.news_binding_canonical(jsonb_build_object(
                'request_sha256',request_hash,
                'identity_sha256',language_row->>'identity_sha256',
                'coverage',coverage,'multiplayer',play),0);
        END IF;
"""
